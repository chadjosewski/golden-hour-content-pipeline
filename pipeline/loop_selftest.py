"""Offline self-test for the GER loop and its circuit breaker.

There is no ANTHROPIC_API_KEY in this build environment, so the loop is proven
against a scripted stub client instead: no network, no key, fully
deterministic, same result every run. The stub satisfies exactly the surface
generation.py uses (`client.messages.create(...) -> .content[].text`), so the
real generate_item / critique_item / run_ger_loop code paths execute unchanged
— including JSON extraction and pydantic validation of every item. Only the
model itself is replaced.

Five cases, covering the whole state space of the loop:

  A. clean first pass        — passes round 1; the refiner never runs.
  B. converges               — fails once, correction is RE-EVALUATED, passes.
                               This is the edge Assignment #4 did not have.
  C. attempt-cap escalation  — never passes; budget exhausted; quarantined.
  D. oscillation escalation  — violation count stops falling; breaks EARLY.
  E. full run_live           — the real orchestrator end to end against the
                               real knowledge base, writing real artifacts to
                               a temp directory: proves an escalated item is
                               absent from the shipped content files and the
                               retrieval trace, and present in escalated.json.

Case E redirects OUTPUT_DIR to a temporary directory on purpose. The committed
files under output/ are graded live-run evidence; a self-test that overwrote
them with stub text would destroy the thing it is meant to support.

Run standalone:  uv run python -m pipeline.loop_selftest
Exit code 0 = every check passed, 1 = at least one failed.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import generation, prompts
from .generation import MAX_EVALUATIONS, MAX_REFINE_ROUNDS, run_ger_loop
from .requests import REQUESTS_BY_TYPE
from .retrieval import Chunk, RetrievedChunk
from .schema import CONTENT_MODELS

# A sentinel that must NEVER appear in a shipped artifact. It is written into
# every candidate of the escalating item in case E, so "the quarantined text
# did not leak into the content files or the retrieval trace" becomes a literal
# substring assertion rather than a judgement call.
QUARANTINE_SENTINEL = "ZZ-QUARANTINE-SENTINEL-ZZ"


# ---------------------------------------------------------------------------
# Stub Anthropic client
# ---------------------------------------------------------------------------
@dataclass
class _TextBlock:
    text: str
    type: str = "text"


@dataclass
class _StubMessage:
    content: list[_TextBlock]


class _StubMessages:
    def __init__(self, responder: Callable[[str, str], str], log: list[tuple[str, str]]):
        self._responder = responder
        self._log = log

    def create(self, *, model, max_tokens, system, messages, timeout, **_):
        """Mirror anthropic.Anthropic().messages.create's shape, nothing more.

        Deliberately accepts the same keyword set generation._complete sends.
        If that call site ever changes shape, this raises rather than silently
        drifting out of sync with the code it claims to exercise.
        """
        user = messages[0]["content"]
        self._log.append((system, user))
        return _StubMessage([_TextBlock(text=self._responder(system, user))])


class StubClient:
    """Stands in for anthropic.Anthropic with a scripted, offline responder."""

    def __init__(self, responder: Callable[[str, str], str]):
        self.log: list[tuple[str, str]] = []
        self.messages = _StubMessages(responder, self.log)

    @property
    def generator_calls(self) -> int:
        return sum(1 for system, _ in self.log if system == prompts.GENERATOR_SYSTEM)

    @property
    def evaluator_calls(self) -> int:
        return sum(1 for system, _ in self.log if system == prompts.CRITIC_SYSTEM)


class ScriptedResponder:
    """Returns one fixed generator draft, then a fixed list of verdicts in order."""

    def __init__(self, draft: dict, verdicts: list[dict]):
        self._draft = draft
        self._verdicts = list(verdicts)

    def __call__(self, system: str, user: str) -> str:
        if system == prompts.GENERATOR_SYSTEM:
            return json.dumps(self._draft)
        if not self._verdicts:
            # Running past the script means the breaker did not fire when it
            # should have — a real defect, so fail loudly instead of looping.
            raise AssertionError(
                "Evaluator was called more times than the script provides: "
                "the circuit breaker failed to stop the loop."
            )
        return json.dumps(self._verdicts.pop(0))


# ---------------------------------------------------------------------------
# Check harness
# ---------------------------------------------------------------------------
@dataclass
class Checks:
    """Collects assertions for one case so every failure is reported, not just the first."""

    case: str
    passed: int = 0
    failures: list[str] = field(default_factory=list)

    def eq(self, label: str, actual, expected) -> None:
        if actual == expected:
            self.passed += 1
            print(f"    [ok]   {label}: {actual!r}")
        else:
            self.failures.append(f"{label}: expected {expected!r}, got {actual!r}")
            print(f"    [FAIL] {label}: expected {expected!r}, got {actual!r}")

    def is_true(self, label: str, value: bool) -> None:
        self.eq(label, bool(value), True)

    def contains(self, label: str, haystack: str, needle: str) -> None:
        self.eq(f"{label} (contains {needle!r})", needle in haystack, True)

    def excludes(self, label: str, haystack: str, needle: str) -> None:
        # Asserted as "absent is True" rather than "present is False" on
        # purpose: this suite is read by a human skimming console output, and
        # a passing line that ends in the word False reads as a failure at a
        # glance. Same assertion, legible either way you scan it.
        self.eq(f"{label} (absent: {needle!r})", needle not in haystack, True)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
# Cases A-D are about the LOOP, not retrieval, so they use a single synthetic
# chunk: retrieval has its own self-test (pipeline/selftest.py) and pulling the
# real index in here would couple loop assertions to GDD wording. Case E uses
# the real knowledge base.
_STUB_CHUNK = [
    RetrievedChunk(
        chunk=Chunk(
            source_doc="casualty-facial-animation.md",
            heading="Core Rules",
            text=(
                "Hard-override rule: level of consciousness below the "
                "unconsciousness threshold forces the Unconscious output state "
                "(gaze and vocalization suppressed)."
            ),
            tokens=[],
        ),
        score=42.0,
    )
]

_CLEAN_BARK = {
    "injury_type": "external hemorrhage",
    "severity": "severe",
    "consciousness": "conscious",
    "respiratory_status": "normal",
    "affect": "fearful",
    "is_intelligible_speech": True,
    "vocalization": '"There\'s so much blood. I need help."',
    "trigger": "Hemorrhage rate crosses the severe threshold, casualty conscious.",
    "physiology_trace": "hemorrhage rate",
}

# The R2 trap: an unconscious casualty given quoted words. This is the rule
# from casualty-facial-animation.md the README's Pre-Build Declaration names.
_UNCONSCIOUS_BAD = {
    "injury_type": "external hemorrhage",
    "severity": "critical",
    "consciousness": "unconscious",
    "respiratory_status": "normal",
    "affect": "unresponsive",
    "is_intelligible_speech": True,
    "vocalization": '"Please... don\'t leave me..."',
    "trigger": "Critical hemorrhage with level of consciousness below threshold.",
    "physiology_trace": "level of consciousness",
}
_UNCONSCIOUS_FIXED = {
    **_UNCONSCIOUS_BAD,
    "is_intelligible_speech": False,
    "vocalization": "[a low involuntary moan on exhalation, no words]",
}


def _verdict(passed: bool, violations: list[str], corrected: dict) -> dict:
    return {"passed": passed, "violations": violations, "corrected_item": corrected}


def _loop(responder: ScriptedResponder) -> tuple[StubClient, object]:
    """Drive run_ger_loop once with a scripted stub; return (client, result)."""
    client = StubClient(responder)
    result = run_ger_loop(
        client,
        content_type="pain_barks",
        content_title="Pain / plea barks",
        generator_brief="Author one short pain/plea bark.",
        request_label="loop self-test request",
        request_keys={"injury_type": "external hemorrhage"},
        query="casualty vocalization pain external hemorrhage",
        retrieved=_STUB_CHUNK,
    )
    return client, result


# ---------------------------------------------------------------------------
# Case A — clean on the first evaluation
# ---------------------------------------------------------------------------
def case_clean_first_pass() -> Checks:
    c = Checks("A. clean first pass — no refine rounds")
    print(f"\n[{c.case}]")
    client, r = _loop(
        ScriptedResponder(_CLEAN_BARK, [_verdict(True, [], _CLEAN_BARK)])
    )
    c.eq("outcome", r.outcome, "clean")
    c.eq("evaluator calls", client.evaluator_calls, 1)
    c.eq("rounds recorded", len(r.rounds), 1)
    c.eq("refine rounds used", r.refine_rounds_used, 0)
    c.eq("breaker", r.breaker, None)
    c.is_true("shipped", r.shipped)
    c.eq("final == the approved draft", r.final, _CLEAN_BARK)
    c.eq("round 1 judged", r.rounds[0].candidate_source, "generator draft")
    return c


# ---------------------------------------------------------------------------
# Case B — fails once, correction is RE-EVALUATED, then converges
# ---------------------------------------------------------------------------
def case_converges_after_one_refine() -> Checks:
    c = Checks("B. converges after exactly 1 refine round")
    print(f"\n[{c.case}]")
    client, r = _loop(
        ScriptedResponder(
            _UNCONSCIOUS_BAD,
            [
                _verdict(
                    False,
                    ["R2: unconscious casualty produces quoted words."],
                    _UNCONSCIOUS_FIXED,
                ),
                _verdict(True, [], _UNCONSCIOUS_FIXED),
            ],
        )
    )
    c.eq("outcome", r.outcome, "converged")
    c.eq("evaluator calls", client.evaluator_calls, 2)
    c.eq("generator calls (drafted once)", client.generator_calls, 1)
    c.eq("rounds recorded", len(r.rounds), 2)
    c.eq("refine rounds used", r.refine_rounds_used, 1)
    c.eq("breaker", r.breaker, None)
    c.eq("round 1 violations", r.rounds[0].violation_count, 1)
    c.eq("round 2 violations", r.rounds[1].violation_count, 0)
    # The load-bearing assertion: round 2 judged the REFINER's correction, not
    # the original draft. Without the loop this object shipped unjudged.
    c.eq(
        "round 2 judged the refiner correction",
        r.rounds[1].candidate_source,
        "refiner correction from round 1",
    )
    c.eq("round 2 candidate == round 1 correction", r.rounds[1].candidate,
         r.rounds[0].verdict.corrected_item)
    c.is_true("shipped", r.shipped)
    c.eq("final is the corrected content", r.final, _UNCONSCIOUS_FIXED)
    c.eq("final has no quoted words", r.final["is_intelligible_speech"], False)
    c.eq("draft preserved for the log", r.draft, _UNCONSCIOUS_BAD)
    return c


# ---------------------------------------------------------------------------
# Case C — never converges -> attempt cap -> ESCALATED
# ---------------------------------------------------------------------------
def case_attempt_cap_escalation() -> Checks:
    c = Checks(f"C. never converges -> attempt cap ({MAX_REFINE_ROUNDS}) -> ESCALATED")
    print(f"\n[{c.case}]")
    # Violation counts fall every round (4 -> 3 -> 2 -> 1) so the oscillation
    # breaker stays quiet and the ATTEMPT CAP is what stops the loop. It never
    # reaches zero: the item is making progress but not enough, which is
    # precisely the case the budget exists to bound.
    verdicts = [
        _verdict(False, [f"R2 violation {n}" for n in range(count)], _UNCONSCIOUS_BAD)
        for count in (4, 3, 2, 1)
    ]
    client, r = _loop(ScriptedResponder(_UNCONSCIOUS_BAD, verdicts))
    c.eq("outcome", r.outcome, "escalated")
    c.eq("breaker", r.breaker, "attempt-cap")
    c.is_true("escalated", r.escalated)
    c.eq("evaluator calls == the budget", client.evaluator_calls, MAX_EVALUATIONS)
    c.eq("rounds recorded", len(r.rounds), MAX_EVALUATIONS)
    c.eq("refine rounds used", r.refine_rounds_used, MAX_REFINE_ROUNDS)
    c.eq("violation counts by round",
         [rnd.violation_count for rnd in r.rounds], [4, 3, 2, 1])
    # Fail closed: no approved text exists, so there is no final to ship.
    c.eq("final is None (nothing approved)", r.final, None)
    c.eq("shipped", r.shipped, False)
    c.eq("unresolved violations survive for the human", len(r.unresolved_violations), 1)
    c.is_true("last candidate retained for quarantine", bool(r.last_candidate))
    return c


# ---------------------------------------------------------------------------
# Case D — oscillation breaker fires EARLY
# ---------------------------------------------------------------------------
def case_oscillation_escalation() -> Checks:
    c = Checks("D. oscillation breaker fires early -> ESCALATED")
    print(f"\n[{c.case}]")
    # Same count twice in a row: the refiner is trading the same objection back
    # and forth. The loop must stop at round 2 instead of spending the rest of
    # the budget.
    #
    # Four verdicts are scripted and only two may be consumed. The responder
    # does NOT raise on the third — MAX_EVALUATIONS is 4, so asking for all
    # four is within its budget. The trap is subtler and deliberate: verdict
    # four PASSES. So if the oscillation breaker ever stops firing, the loop
    # does not error out, it quietly runs to that pass and reports
    # `converged` with a shipped item — and the nine assertions below fail
    # loudly on outcome, breaker, round count, and final-is-None. The early
    # stop is DETECTED here, never assumed.
    verdicts = [
        _verdict(False, ["R7 tone", "R5 trace"], _UNCONSCIOUS_BAD),
        _verdict(False, ["R7 tone", "R5 trace"], _UNCONSCIOUS_FIXED),
        _verdict(False, ["R7 tone"], _UNCONSCIOUS_FIXED),
        _verdict(True, [], _UNCONSCIOUS_FIXED),
    ]
    client, r = _loop(ScriptedResponder(_UNCONSCIOUS_BAD, verdicts))
    c.eq("outcome", r.outcome, "escalated")
    c.eq("breaker", r.breaker, "oscillation")
    c.eq("rounds recorded", len(r.rounds), 2)
    c.eq("evaluator calls", client.evaluator_calls, 2)
    c.is_true(
        f"broke early (2 < budget {MAX_EVALUATIONS})",
        client.evaluator_calls < MAX_EVALUATIONS,
    )
    c.eq("violation counts by round",
         [rnd.violation_count for rnd in r.rounds], [2, 2])
    c.eq("final is None (nothing approved)", r.final, None)
    c.eq("shipped", r.shipped, False)
    c.is_true("breaker detail explains why", "stopped falling" in r.breaker_detail())
    return c


# ---------------------------------------------------------------------------
# Case E — the real run_live end to end, offline
# ---------------------------------------------------------------------------
# Which request never converges, and which one converges after one refinement.
# Both labels are copied verbatim from requests.py; _label_index() below fails
# loudly if either stops existing.
_ESCALATING_LABEL = '"walk to the flag" / minor injury / conscious / DEAF / ambulatory'
_CONVERGING_LABEL = "external hemorrhage / critical / UNCONSCIOUS"

_GEN_LABEL_RE = re.compile(r"^REQUEST \((.+)\) — author for exactly these keys:$", re.M)
_CRIT_LABEL_RE = re.compile(r"^REQUEST \((.+)\):$", re.M)


def _label_index() -> dict[str, tuple[str, dict]]:
    """Map every request label -> (content_type key, request keys)."""
    index: dict[str, tuple[str, dict]] = {}
    for ct_key, requests in REQUESTS_BY_TYPE.items():
        for request in requests:
            index[request.label] = (ct_key, dict(request.keys))
    return index


def _filler(field_name: str, keys: dict) -> object:
    """A schema-valid placeholder for a field the request keys do not supply."""
    if field_name == "compliance":
        # Derived from the real Pillar-5 gate (consciousness AND hearing AND
        # mobility) so the stub's own output is not self-contradicting.
        if keys.get("consciousness") == "unconscious" or not keys.get("can_hear"):
            return "no-response"
        return (
            "verbal-and-moves"
            if keys.get("mobility") == "ambulatory"
            else "verbal-acknowledgement-no-move"
        )
    defaults: dict[str, object] = {
        "is_intelligible_speech": False,
        "vocalization": "[stub vocalization]",
        "response": "[stub response]",
        "trigger": "Stub trigger condition for the offline loop self-test.",
        "physiology_trace": "level of consciousness",
    }
    if field_name not in defaults:
        raise AssertionError(
            f"No stub filler for schema field {field_name!r}. The content "
            "schemas changed; extend _filler so the self-test keeps covering "
            "the real models."
        )
    return defaults[field_name]


def _stub_item(ct_key: str, keys: dict, marker: str) -> dict:
    """Build a schema-valid item for a content type from its request keys."""
    item = dict(keys)
    for name in CONTENT_MODELS[ct_key].model_fields:
        if name not in item:
            item[name] = _filler(name, keys)
    # Stamp the marker into whichever free-text field this content type has, so
    # the artifact assertions can find (or fail to find) this exact item.
    text_field = "vocalization" if "vocalization" in item else "response"
    item[text_field] = f"[{marker}]"
    return item


class RunLiveResponder:
    """Drives a whole run_live offline: one policy per request label."""

    def __init__(self) -> None:
        self._index = _label_index()
        for label in (_ESCALATING_LABEL, _CONVERGING_LABEL):
            if label not in self._index:
                raise AssertionError(
                    f"Request label {label!r} no longer exists in requests.py; "
                    "update the self-test's policy labels."
                )
        self._evaluations: dict[str, int] = {}

    def __call__(self, system: str, user: str) -> str:
        if system == prompts.GENERATOR_SYSTEM:
            label = self._match(_GEN_LABEL_RE, user, "generator")
            ct_key, keys = self._index[label]
            marker = (
                QUARANTINE_SENTINEL
                if label == _ESCALATING_LABEL
                else f"draft {label}"
            )
            return json.dumps(_stub_item(ct_key, keys, marker))

        label = self._match(_CRIT_LABEL_RE, user, "evaluator")
        ct_key, keys = self._index[label]
        n = self._evaluations.get(label, 0) + 1
        self._evaluations[label] = n

        if label == _ESCALATING_LABEL:
            # Strictly decreasing counts so the ATTEMPT CAP is what stops it.
            # Every candidate keeps the sentinel: if any of them leaks into a
            # shipped artifact, case E's substring checks catch it.
            counts = [4, 3, 2, 1]
            violations = [
                f"R4: compliance gate violated ({i + 1})"
                for i in range(counts[min(n, len(counts)) - 1])
            ]
            return json.dumps(
                _verdict(
                    False,
                    violations,
                    _stub_item(ct_key, keys, QUARANTINE_SENTINEL),
                )
            )

        if label == _CONVERGING_LABEL and n == 1:
            return json.dumps(
                _verdict(
                    False,
                    ["R2: unconscious casualty produced quoted words."],
                    _stub_item(ct_key, keys, f"refined {label}"),
                )
            )

        marker = (
            f"refined {label}" if label == _CONVERGING_LABEL else f"draft {label}"
        )
        return json.dumps(_verdict(True, [], _stub_item(ct_key, keys, marker)))

    @staticmethod
    def _match(pattern: re.Pattern[str], user: str, role: str) -> str:
        match = pattern.search(user)
        if not match:
            raise AssertionError(
                f"Could not read the request label out of the {role} prompt. "
                "prompts.py changed shape; update the self-test's regex."
            )
        return match.group(1)


def case_run_live_end_to_end() -> Checks:
    c = Checks("E. full run_live offline — escalation is quarantined, not shipped")
    print(f"\n[{c.case}]")
    from . import pipeline as pipeline_mod

    stub = StubClient(RunLiveResponder())
    real_output_dir = pipeline_mod.OUTPUT_DIR
    real_make_client = generation.make_client
    console = io.StringIO()

    with tempfile.TemporaryDirectory(prefix="gh-loop-selftest-") as tmp:
        out = Path(tmp)
        # Never write into the repo's output/: those files are committed
        # live-run evidence, not scratch space.
        pipeline_mod.OUTPUT_DIR = out
        generation.make_client = lambda: stub
        try:
            with contextlib.redirect_stdout(console):
                pipeline_mod.run_live()
        finally:
            pipeline_mod.OUTPUT_DIR = real_output_dir
            generation.make_client = real_make_client

        printed = console.getvalue()
        escalated = json.loads((out / "escalated.json").read_text(encoding="utf-8"))
        barks = json.loads((out / "pain_barks.json").read_text(encoding="utf-8"))
        commands = json.loads(
            (out / "command_responses.json").read_text(encoding="utf-8")
        )
        ambient = json.loads(
            (out / "ambient_decline.json").read_text(encoding="utf-8")
        )
        content_text = "".join(
            (out / name).read_text(encoding="utf-8")
            for name in ("pain_barks.json", "command_responses.json",
                         "ambient_decline.json")
        )
        trace = (out / "retrieval_trace.md").read_text(encoding="utf-8")
        critic_log = (out / "critic_log.md").read_text(encoding="utf-8")

    # --- the escalated item is quarantined, with its full history -----------
    c.eq("escalated.json count", escalated["escalated_count"], 1)
    c.eq("escalated request", escalated["items"][0]["request_label"], _ESCALATING_LABEL)
    c.eq("escalated breaker", escalated["items"][0]["breaker"], "attempt-cap")
    c.eq("escalated rounds recorded", len(escalated["items"][0]["rounds"]),
         MAX_EVALUATIONS)
    c.eq("escalated refine rounds", escalated["items"][0]["refine_rounds_used"],
         MAX_REFINE_ROUNDS)
    c.eq("every round carries its violations",
         [r["violation_count"] for r in escalated["items"][0]["rounds"]], [4, 3, 2, 1])
    c.contains("escalated.json holds the quarantined text",
               json.dumps(escalated), QUARANTINE_SENTINEL)

    # --- and is absent from everything that ships ---------------------------
    c.excludes("shipped content files", content_text, QUARANTINE_SENTINEL)
    c.excludes("retrieval trace", trace, QUARANTINE_SENTINEL)
    c.eq("command_responses shipped", len(commands["items"]), 4)
    c.eq("pain_barks shipped", len(barks["items"]), 5)
    c.eq("ambient_decline shipped", len(ambient["items"]), 5)
    c.eq("total shipped (15 attempted, 1 withheld)",
         len(barks["items"]) + len(commands["items"]) + len(ambient["items"]), 14)

    # --- the converged item shipped the RE-EVALUATED correction ------------
    converged = [
        item for item in barks["items"]
        if item["vocalization"] == f"[refined {_CONVERGING_LABEL}]"
    ]
    c.eq("converged item shipped its refined text (not the draft)",
         len(converged), 1)
    c.excludes("converged draft text did not ship",
               json.dumps(barks), f"[draft {_CONVERGING_LABEL}]")

    # --- escalations are loud, and distinct from transient skips ------------
    c.contains("console summary shouts the breaker", printed, "!! CIRCUIT BREAKER")
    c.contains("console summary names the outcome", printed, "ESCALATED")
    c.contains("console reports converged count", printed, "converged after refinement")
    c.contains("critic log has an escalations section", critic_log,
               "## Escalations (circuit breaker)")
    c.contains("critic log shows per-round convergence", critic_log, "**Round 2**")
    c.contains("trace marks the escalated request", trace, "NO OUTPUT — ESCALATED")
    c.excludes("no transient-skip block (nothing errored)", printed,
               "SKIPPED (no verdict)")
    return c


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
CASES: list[Callable[[], Checks]] = [
    case_clean_first_pass,
    case_converges_after_one_refine,
    case_attempt_cap_escalation,
    case_oscillation_escalation,
    case_run_live_end_to_end,
]


def run_loop_selftest() -> bool:
    """Run every case; return True iff every check passed."""
    print("=" * 78)
    print("GER LOOP SELF-TEST — offline, no API key, deterministic")
    print(f"Refine budget: MAX_REFINE_ROUNDS={MAX_REFINE_ROUNDS} "
          f"(<= {MAX_EVALUATIONS} evaluator passes per item)")
    print("=" * 78)

    results = [case() for case in CASES]

    print("\n" + "=" * 78)
    total_checks = sum(r.passed + len(r.failures) for r in results)
    total_failed = sum(len(r.failures) for r in results)
    for r in results:
        mark = "PASS" if not r.failures else "FAIL"
        print(f"[{mark}] {r.case} — {r.passed}/{r.passed + len(r.failures)} checks")
        for failure in r.failures:
            print(f"         - {failure}")
    print("-" * 78)
    print(f"RESULT: {total_checks - total_failed}/{total_checks} checks passed "
          f"across {len(results)} cases")
    print("ALL PASSED" if total_failed == 0 else f"{total_failed} CHECK(S) FAILED")
    print("=" * 78)
    return total_failed == 0


def main() -> int:
    return 0 if run_loop_selftest() else 1


if __name__ == "__main__":
    sys.exit(main())
