"""The live-LLM half: Generator call, Evaluator call, and the GER refine loop.

Uses the native `anthropic` SDK (same provider family as Assignment #3's
crewai[anthropic]). Importing this module needs no API key — the key is
required only when a call is actually made, via config.require_api_key(). The
LLM calls themselves cannot be verified offline (there is no API key in the
build environment), but the LOOP around them can and is: `loop_selftest.py`
drives run_ger_loop() with a scripted stub client, so the convergence and
circuit-breaker behaviour is proven deterministically with no network.

Terminology, since the assignment's vocabulary and this repo's history differ:
the "critic" from Assignment #4 is the GER **Evaluator**, and the corrected
item it emits is the **Refiner** output. What A#4 lacked was the loop back:
a correction shipped without ever being evaluated. That is what run_ger_loop
fixes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Literal

import anthropic
from pydantic import BaseModel, ValidationError

from . import prompts
from .config import get_model, require_api_key
from .retrieval import RetrievedChunk
from .schema import CONTENT_MODELS, CriticVerdict

# Completions are a single small JSON object each; no streaming needed and a
# modest token ceiling is plenty. A bounded timeout keeps a wedged connection
# from hanging forever (the fail-fast-but-generous stance from A#3).
_MAX_TOKENS = 2048
_TIMEOUT_S = 120.0

# ---------------------------------------------------------------------------
# Circuit breaker — budget.
#
# MAX_REFINE_ROUNDS is the number of times a REFINER CORRECTION may be sent
# back through the evaluator. Round 1 evaluates the generator's raw draft and
# is not a refine round, so the total evaluator passes for one item is at most
# 1 + MAX_REFINE_ROUNDS (see MAX_EVALUATIONS).
#
# Three is chosen, not arbitrary: each round is a full evaluator completion, so
# the budget is a real cost and latency ceiling on a ~15-item run. Empirically
# (A#4's single-pass run) the evaluator's first correction resolves the great
# majority of catches; an item still arguing with the rule list after three
# corrections is not a wording problem the loop can fix — it is a genuine
# conflict between the request and the GDD rules, and that needs a human, not a
# fourth API call.
# ---------------------------------------------------------------------------
MAX_REFINE_ROUNDS = 3
MAX_EVALUATIONS = 1 + MAX_REFINE_ROUNDS

# How an item left the loop.
#   "clean"      passed on the first evaluation; the refiner never ran.
#   "converged"  failed at least once, then passed a LATER evaluation — the
#                correction was re-checked before it was allowed to ship.
#   "escalated"  never passed; a circuit-breaker condition fired.
Outcome = Literal["clean", "converged", "escalated"]

# Which breaker fired. None unless the outcome is "escalated".
#   "attempt-cap"  the refine budget above was exhausted.
#   "oscillation"  the violation count stopped falling — see the check in
#                  run_ger_loop() for why that is worth breaking on early.
BreakerReason = Literal["attempt-cap", "oscillation"]

_BREAKER_DETAIL: dict[str, str] = {
    "attempt-cap": (
        f"Still failing after {MAX_REFINE_ROUNDS} refiner corrections "
        f"({MAX_EVALUATIONS} evaluator passes). The loop cannot self-correct "
        "this item."
    ),
    "oscillation": (
        "The violation count stopped falling between two consecutive rounds — "
        "the refiner is trading the same objection back and forth (or its fix "
        "introduced a new break). Broke early rather than spending the rest of "
        "the budget to reach the same escalation."
    ),
}


@dataclass(frozen=True)
class RefinementRound:
    """One evaluator pass over one candidate.

    `candidate` is what was JUDGED this round, and `verdict.corrected_item` is
    what the refiner proposed in response. Keeping both in the same record is
    what makes the convergence path readable end to end: round N's
    `corrected_item` is round N+1's `candidate`, so the log shows exactly which
    text each verdict was about — the thing the old single-pass design could
    never show, because the correction was shipped unjudged.
    """

    round_index: int  # 1-based; round 1 judged the generator's raw draft
    candidate: dict
    verdict: CriticVerdict

    @property
    def violation_count(self) -> int:
        return len(self.verdict.violations)

    @property
    def candidate_source(self) -> str:
        """Where this round's candidate came from, for the human-readable logs."""
        if self.round_index == 1:
            return "generator draft"
        return f"refiner correction from round {self.round_index - 1}"


@dataclass
class ItemResult:
    """The full Generate -> Evaluate -> Refine record for one request.

    `final` is deliberately Optional and deliberately the *judged* candidate:

    * It is None when the item escalated. There is no approved text, so there
      is no final — a consumer that ships `final` blindly gets nothing rather
      than silently shipping content the evaluator rejected. Fail closed.
    * When the item did converge, `final` is `rounds[-1].candidate`, i.e. the
      exact object the evaluator passed judgement on — not the verdict's
      `corrected_item`. When `passed` is true the two are contractually equal,
      but only the candidate is *provably* the thing that was evaluated, and
      "ship only what was evaluated" is the whole point of this loop.
    """

    content_type: str
    request_label: str
    request_keys: dict
    query: str
    retrieved: list[RetrievedChunk]
    draft: dict  # the generator's raw output == rounds[0].candidate
    rounds: list[RefinementRound] = field(default_factory=list)
    outcome: Outcome = "clean"
    breaker: BreakerReason | None = None
    final: dict | None = None

    @property
    def escalated(self) -> bool:
        return self.outcome == "escalated"

    @property
    def shipped(self) -> bool:
        """True only for items an evaluator pass actually approved."""
        return self.final is not None

    @property
    def evaluations(self) -> int:
        return len(self.rounds)

    @property
    def refine_rounds_used(self) -> int:
        """Evaluator passes spent re-checking a refiner correction."""
        return max(len(self.rounds) - 1, 0)

    @property
    def unresolved_violations(self) -> list[str]:
        """The violations still standing when the loop stopped (escalations)."""
        return list(self.rounds[-1].verdict.violations) if self.rounds else []

    @property
    def last_candidate(self) -> dict:
        """The most-refined candidate, approved or not — for the quarantine file."""
        return self.rounds[-1].candidate if self.rounds else self.draft

    def breaker_detail(self) -> str:
        return _BREAKER_DETAIL.get(self.breaker or "", "")

    def status_line(self) -> str:
        """One-line human summary of how this item left the loop."""
        if self.outcome == "clean":
            return "clean on first evaluation"
        if self.outcome == "converged":
            rounds = self.refine_rounds_used
            return f"converged after {rounds} refine round{'s' if rounds != 1 else ''}"
        return (
            f"ESCALATED after {self.evaluations} evaluation(s) "
            f"[breaker: {self.breaker}] — NOT shipped"
        )


def extract_json(text: str) -> dict:
    """Pull the first balanced JSON object out of a model response.

    Tolerates markdown code fences and leading/trailing prose by scanning for
    the first '{' and matching braces (string-aware). Raises ValueError if no
    JSON object is found or it does not parse.
    """
    start = text.find("{")
    if start == -1:
        raise ValueError(f"No JSON object found in model response: {text[:200]!r}")
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start : i + 1])
    raise ValueError("Unbalanced JSON braces in model response.")


def make_client() -> anthropic.Anthropic:
    """Build an Anthropic client, exiting with a plain hint if the key is unset."""
    return anthropic.Anthropic(api_key=require_api_key())


def _complete(client: anthropic.Anthropic, system: str, user: str) -> str:
    """One non-streaming completion; returns the concatenated text blocks."""
    message = client.messages.create(
        model=get_model(),
        max_tokens=_MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user}],
        timeout=_TIMEOUT_S,
    )
    return "".join(block.text for block in message.content if block.type == "text")


def _validate(content_type: str, item: dict) -> dict:
    """Validate an item dict against its content-type schema; return normalized."""
    model: type[BaseModel] = CONTENT_MODELS[content_type]
    try:
        return model.model_validate(item).model_dump()
    except ValidationError as exc:
        raise ValueError(
            f"Generated {content_type} item failed schema validation: {exc}"
        ) from exc


def generate_item(
    client: anthropic.Anthropic,
    *,
    content_type: str,
    generator_brief: str,
    request_label: str,
    request_keys: dict,
    retrieved: list[RetrievedChunk],
) -> dict:
    """Generate one candidate item from the retrieved context + request keys."""
    model: type[BaseModel] = CONTENT_MODELS[content_type]
    prompt = prompts.build_generator_prompt(
        generator_brief=generator_brief,
        request_label=request_label,
        request_keys=request_keys,
        retrieved=retrieved,
        schema_json=model.model_json_schema(),
    )
    raw = _complete(client, prompts.GENERATOR_SYSTEM, prompt)
    return _validate(content_type, extract_json(raw))


def critique_item(
    client: anthropic.Anthropic,
    *,
    content_type: str,
    content_title: str,
    request_label: str,
    request_keys: dict,
    retrieved: list[RetrievedChunk],
    draft: dict,
) -> CriticVerdict:
    """Run the critic over a draft; return its verdict (with corrected item)."""
    item_model: type[BaseModel] = CONTENT_MODELS[content_type]
    prompt = prompts.build_critic_prompt(
        content_title=content_title,
        request_label=request_label,
        request_keys=request_keys,
        retrieved=retrieved,
        draft_json=json.dumps(draft, indent=2),
        # The content type's own schema — the verdict schema alone leaves
        # `corrected_item` untyped, and _validate() below rejects (and thus
        # loses) any corrected item whose fields drifted.
        item_schema_json=item_model.model_json_schema(),
        verdict_schema_json=CriticVerdict.model_json_schema(),
    )
    raw = _complete(client, prompts.CRITIC_SYSTEM, prompt)
    verdict = CriticVerdict.model_validate(extract_json(raw))
    # The corrected item must itself be schema-valid for the content type.
    verdict.corrected_item = _validate(content_type, verdict.corrected_item)
    return verdict


# ---------------------------------------------------------------------------
# The GER loop
# ---------------------------------------------------------------------------
def run_ger_loop(
    client: anthropic.Anthropic,
    *,
    content_type: str,
    content_title: str,
    generator_brief: str,
    request_label: str,
    request_keys: dict,
    query: str,
    retrieved: list[RetrievedChunk],
) -> ItemResult:
    """Generate one item, then evaluate/refine it until it passes or breaks.

    The loop, and why each edge exists:

      1. Generator drafts a candidate from the retrieved GDD chunks.
      2. Evaluator judges the candidate against the rule list.
      3. Passed -> that candidate is the final; done.
      4. Failed -> the evaluator's corrected item becomes the next candidate
         and is sent BACK through the evaluator. This is the edge Assignment #4
         did not have: its correction shipped unjudged, so a fix that
         introduced a fresh violation went out silently.
      5. Two circuit-breaker conditions can stop the loop before it passes;
         either one quarantines the item instead of shipping it.

    Exceptions are NOT caught here. A transient API error is a different
    failure class from an escalation — the item was never evaluated at all, so
    it is neither approved nor rejected — and the caller's per-item handler
    still skips-and-continues on it. Conflating the two would let a network
    blip masquerade as a content problem in the quarantine file.
    """
    candidate = generate_item(
        client,
        content_type=content_type,
        generator_brief=generator_brief,
        request_label=request_label,
        request_keys=request_keys,
        retrieved=retrieved,
    )
    result = ItemResult(
        content_type=content_type,
        request_label=request_label,
        request_keys=request_keys,
        query=query,
        retrieved=retrieved,
        draft=candidate,
    )

    while True:
        verdict = critique_item(
            client,
            content_type=content_type,
            content_title=content_title,
            request_label=request_label,
            request_keys=request_keys,
            retrieved=retrieved,
            draft=candidate,
        )
        result.rounds.append(
            RefinementRound(
                round_index=len(result.rounds) + 1,
                candidate=candidate,
                verdict=verdict,
            )
        )

        if verdict.passed:
            # Ship the candidate that was judged, not the verdict's
            # corrected_item — see ItemResult.final's docstring.
            result.final = candidate
            result.outcome = "clean" if len(result.rounds) == 1 else "converged"
            return result

        # --- Breaker 1: oscillation -------------------------------------
        # From round 2 on, a refine round has to buy progress. If this round's
        # violation count did not DROP below the previous round's, the refiner
        # is not converging: it is either re-arguing the same objection or
        # trading one break for another. Continuing spends real completions to
        # arrive at the same escalation with a worse latency bill, so break
        # now. Strictly-less-than is the test on purpose — "same count" is the
        # classic ping-pong signature, not progress.
        if len(result.rounds) >= 2:
            previous = result.rounds[-2].violation_count
            if len(verdict.violations) >= previous:
                result.outcome = "escalated"
                result.breaker = "oscillation"
                return result

        # --- Breaker 2: attempt cap -------------------------------------
        if result.refine_rounds_used >= MAX_REFINE_ROUNDS:
            result.outcome = "escalated"
            result.breaker = "attempt-cap"
            return result

        # Refiner round: the correction becomes the next thing to judge.
        candidate = verdict.corrected_item
