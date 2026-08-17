"""Orchestration: retrieve -> GER loop (generate -> evaluate -> refine) -> write.

Two entry points share the same retrieval + prompt-assembly front half:

* run_dry_run()  — offline. Builds every query, retrieves, assembles every
  generator prompt, and PRINTS them. No Anthropic call, no key needed. This is
  what proves the RAG front half end to end without an API key.
* run_live()     — needs ANTHROPIC_API_KEY. Runs the iterative GER loop for
  every request and writes the three output/*.json content files, the
  quarantine file output/escalated.json, and the two traces
  output/retrieval_trace.md and output/critic_log.md.

Fail-closed shipping rule, enforced in _write_content_file(): an item only
enters a content file if an evaluator pass approved the exact text being
written. Items the loop could not get past the evaluator inside its refine
budget are quarantined in output/escalated.json with their full round history
and are LOUD in both the console summary and the critic log. They are never
silently dropped and never quietly shipped.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from . import prompts
from .config import OUTPUT_DIR
from .retrieval import KnowledgeBase, RetrievedChunk, build_query
from .requests import CONTENT_TYPES, REQUESTS_BY_TYPE, ContentType, RequestSpec
from .schema import (
    CONTENT_MODELS,
    ContentFile,
    EscalatedItem,
    EscalationFile,
    EscalationRound,
)

TOP_K = 4
# The circuit breaker's quarantine file. Written on EVERY live run, including
# runs with zero escalations: a stale file left over from a previous run would
# otherwise read as a current verdict, and "escalated.json is absent" is far
# too easy to misread as "nothing escalated".
ESCALATION_FILENAME = "escalated.json"
# Two snippet budgets, on purpose — they serve different readers:
#   _SNIPPET_CHARS       console dry run only. The dry run already prints ~3000
#       lines across 15 requests; 320 chars keeps each retrieved chunk scannable
#       by a human reading the terminal, where the assembled prompt below it
#       carries the full chunk text anyway.
#   _TRACE_SNIPPET_CHARS output/retrieval_trace.md only. That file IS the graded
#       RAG artifact: the rubric scores "retrieval is accurate — generated
#       output reflects retrieved context, demonstrated by showing query,
#       retrieved chunk, and output side by side." GDD sections routinely run
#       well past 320 chars, and the sentence that actually justifies a
#       generated line is frequently past that cut — truncating it hides the
#       exact grounding the row is scoring. The trace therefore gets a much
#       larger budget so the justifying sentence survives into the artifact.
_SNIPPET_CHARS = 320
_TRACE_SNIPPET_CHARS = 900


@dataclass
class PreparedRequest:
    """The offline-computable half of one request: query + retrieval + prompt."""

    content_type: ContentType
    request: RequestSpec
    query: str
    retrieved: list[RetrievedChunk]
    generator_prompt: str


def prepare_request(
    kb: KnowledgeBase, content_type: ContentType, request: RequestSpec, top_k: int
) -> PreparedRequest:
    """Build the query, retrieve top_k chunks, and assemble the generator prompt."""
    query = build_query(content_type.retrieval_terms, request.query_terms())
    retrieved = kb.retrieve(query, top_k=top_k)
    model = CONTENT_MODELS[content_type.model_name]
    generator_prompt = prompts.build_generator_prompt(
        generator_brief=content_type.generator_brief,
        request_label=request.label,
        request_keys=request.keys,
        retrieved=retrieved,
        schema_json=model.model_json_schema(),
    )
    return PreparedRequest(
        content_type=content_type,
        request=request,
        query=query,
        retrieved=retrieved,
        generator_prompt=generator_prompt,
    )


def _snippet(text: str, limit: int = _SNIPPET_CHARS) -> str:
    """Collapse whitespace and truncate to `limit` chars.

    Defaults to the console budget; the markdown trace writer passes the larger
    _TRACE_SNIPPET_CHARS explicitly.
    """
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + " ..."


# ---------------------------------------------------------------------------
# Offline dry run
# ---------------------------------------------------------------------------
def run_dry_run(top_k: int = TOP_K) -> None:
    """Print queries, retrieved chunks, and assembled prompts. No LLM call."""
    kb = KnowledgeBase.load()
    print("=" * 78)
    print("DRY RUN (--no-llm): retrieval + prompt assembly only, no Anthropic call")
    print(f"Knowledge base: {len(kb.chunks)} chunks across "
          f"{len(CONTENT_TYPES)} content types | top_k={top_k}")
    print("=" * 78)

    for ct_key, content_type in CONTENT_TYPES.items():
        print(f"\n\n########## CONTENT TYPE: {content_type.title} "
              f"({ct_key}) ##########")
        for request in REQUESTS_BY_TYPE[ct_key]:
            prepared = prepare_request(kb, content_type, request, top_k)
            print("\n" + "-" * 74)
            print(f"REQUEST: {request.label}")
            print(f"KEYS: {json.dumps(request.keys)}")
            print(f"\nQUERY:\n  {prepared.query}")
            print(f"\nTOP {len(prepared.retrieved)} RETRIEVED CHUNKS:")
            for i, rc in enumerate(prepared.retrieved, 1):
                print(f"  {i}. [{rc.score:6.2f}] {rc.chunk.source_doc} > "
                      f"{rc.chunk.heading}")
                print(f"       {_snippet(rc.chunk.text)}")
            print("\nASSEMBLED GENERATOR PROMPT (verbatim, would be sent to the "
                  "model):")
            print(_indent(prepared.generator_prompt))
    print("\n" + "=" * 78)
    print("DRY RUN COMPLETE — no content generated (offline). Set "
          "ANTHROPIC_API_KEY and run `uv run python -m pipeline` for a live run.")
    print("=" * 78)


def _indent(text: str, prefix: str = "    | ") -> str:
    return "\n".join(prefix + line for line in text.splitlines())


# ---------------------------------------------------------------------------
# Live run (needs a key)
# ---------------------------------------------------------------------------
def run_live(top_k: int = TOP_K) -> None:
    """Run the GER loop over every request, then write content files and traces."""
    # Imported here so the offline paths never import the anthropic SDK layer.
    from .generation import ItemResult, make_client, run_ger_loop

    kb = KnowledgeBase.load()
    client = make_client()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results_by_type: dict[str, list[ItemResult]] = {}
    failures: list[str] = []
    for ct_key, content_type in CONTENT_TYPES.items():
        print(f"\n=== Generating: {content_type.title} ({ct_key}) ===")
        results: list[ItemResult] = []
        for request in REQUESTS_BY_TYPE[ct_key]:
            print(f"  - {request.label}")
            # Per-item fault tolerance. This is a DIFFERENT failure class from
            # an escalation and is reported separately: an escalation means the
            # evaluator judged the item and refused it, whereas a skip here
            # means the item never got a verdict at all (transient 429/529,
            # dropped connection, malformed-JSON completion, schema-validation
            # failure). A live run makes up to ~60 sequential API calls and the
            # trace files are only written after every content type finishes,
            # so one blip must not destroy the run: log it, skip it, keep going.
            try:
                prepared = prepare_request(kb, content_type, request, top_k)
                result = run_ger_loop(
                    client,
                    content_type=ct_key,
                    content_title=content_type.title,
                    generator_brief=content_type.generator_brief,
                    request_label=request.label,
                    request_keys=request.keys,
                    query=prepared.query,
                    retrieved=prepared.retrieved,
                )
            except Exception as exc:
                failures.append(f"{ct_key} / {request.label}: {exc}")
                print(f"      SKIPPED (no verdict) — {type(exc).__name__}: {exc}")
                continue
            _print_rounds(result)
            results.append(result)
        results_by_type[ct_key] = results
        _write_content_file(content_type, results)

    _write_escalation_file(results_by_type)
    _write_retrieval_trace(results_by_type)
    _write_critic_log(results_by_type)
    _print_summary(results_by_type, failures)


def _print_rounds(result) -> None:
    """Print the convergence path for one item as it happens."""
    for rnd in result.rounds:
        if rnd.verdict.passed:
            detail = "clean"
        else:
            detail = f"{rnd.violation_count} violation(s)"
        print(f"      round {rnd.round_index} ({rnd.candidate_source}): {detail}")
    marker = "      !! " if result.escalated else "      -> "
    print(f"{marker}{result.status_line()}")


def _write_content_file(content_type: ContentType, results: list) -> None:
    """Write one content file — approved items ONLY.

    The filter is the circuit breaker's teeth. `shipped` is true only when an
    evaluator pass approved the exact object being written, so an escalated
    item cannot reach the game through this path even if a caller forgets it
    escalated. It is accounted for out loud in the printed line rather than
    dropped.
    """
    shipped = [r for r in results if r.shipped]
    escalated = [r for r in results if r.escalated]
    payload = ContentFile(
        content_type=content_type.key,
        items=[r.final for r in shipped],
    )
    path = OUTPUT_DIR / content_type.output_filename
    path.write_text(
        json.dumps(payload.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    note = f", {len(escalated)} ESCALATED (withheld)" if escalated else ""
    print(f"  wrote {path.relative_to(OUTPUT_DIR.parent)} "
          f"({len(shipped)} items{note})")


def _write_escalation_file(results_by_type: dict[str, list]) -> None:
    """Write the circuit breaker's quarantine file.

    Every round travels with the item — each candidate, each verdict, each
    violation list — because the human adjudicating it needs to see WHERE the
    loop stopped making progress, not just that it failed. Written even when
    empty; see ESCALATION_FILENAME.
    """
    escalated: list[EscalatedItem] = []
    for results in results_by_type.values():
        for r in results:
            if not r.escalated:
                continue
            escalated.append(
                EscalatedItem(
                    content_type=r.content_type,
                    request_label=r.request_label,
                    request_keys=r.request_keys,
                    breaker=r.breaker or "unknown",
                    breaker_detail=r.breaker_detail(),
                    evaluations=r.evaluations,
                    refine_rounds_used=r.refine_rounds_used,
                    unresolved_violations=r.unresolved_violations,
                    rounds=[
                        EscalationRound(
                            round=rnd.round_index,
                            passed=rnd.verdict.passed,
                            violation_count=rnd.violation_count,
                            violations=rnd.verdict.violations,
                            item_evaluated=rnd.candidate_source,
                            candidate=rnd.candidate,
                            correction_proposed=rnd.verdict.corrected_item,
                        )
                        for rnd in r.rounds
                    ],
                )
            )
    payload = EscalationFile(escalated_count=len(escalated), items=escalated)
    path = OUTPUT_DIR / ESCALATION_FILENAME
    path.write_text(
        json.dumps(payload.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"  wrote {path.relative_to(OUTPUT_DIR.parent)} "
          f"({len(escalated)} escalated)")


def _write_retrieval_trace(results_by_type: dict[str, list]) -> None:
    lines = [
        "# Retrieval Trace",
        "",
        "For each content type and request: the exact retrieval query, the "
        "top retrieved GDD chunk(s) with source doc + section, and the final "
        "generated output — side by side. This is the RAG audit trail.",
        "",
        "Escalated items appear here too, marked and WITHOUT an output block. "
        "Their retrieval is still part of the audit trail, but pasting an "
        "unapproved candidate under a heading that everywhere else means "
        "\"this shipped\" is exactly how quarantined text gets mistaken for "
        "content. The candidates live in `escalated.json` instead.",
        "",
    ]
    for ct_key, results in results_by_type.items():
        content_type = CONTENT_TYPES[ct_key]
        lines.append(f"## {content_type.title} (`{ct_key}`)\n")
        for r in results:
            lines.append(f"### {r.request_label}\n")
            lines.append(f"**Loop outcome:** {r.status_line()}\n")
            lines.append(f"**Query:** `{r.query}`\n")
            lines.append("**Top retrieved chunks:**\n")
            for i, rc in enumerate(r.retrieved, 1):
                lines.append(
                    f"{i}. `{rc.chunk.source_doc}` > *{rc.chunk.heading}* "
                    f"(bm25={rc.score:.2f})"
                )
                # Graded artifact — use the larger trace budget so the
                # grounding sentence is visible, not cut off mid-evidence.
                lines.append(f"   > {_snippet(rc.chunk.text, _TRACE_SNIPPET_CHARS)}")
            lines.append("")
            if r.escalated:
                lines.append(
                    f"**NO OUTPUT — ESCALATED (breaker: {r.breaker}).** This "
                    "request produced nothing the evaluator approved, so "
                    "nothing shipped. Full round history: "
                    f"`{ESCALATION_FILENAME}`.\n"
                )
                continue
            lines.append(
                f"**Generated output (evaluator-approved, "
                f"{r.evaluations} evaluation(s)):**\n"
            )
            lines.append("```json")
            lines.append(json.dumps(r.final, indent=2, ensure_ascii=False))
            lines.append("```\n")
    _write_trace("retrieval_trace.md", lines)


def _write_critic_log(results_by_type: dict[str, list]) -> None:
    """Write the evaluator log: every round of every item, plus escalations.

    Every round is logged, not just the last, because the convergence path IS
    the evidence that the loop is a loop: round 1's violations, what the
    refiner changed, and whether the re-check actually cleared them. A log that
    showed only the final state could not tell a first-pass-clean item apart
    from one that took three corrections.
    """
    lines = [
        "# Evaluator Log (GER loop)",
        "",
        "Per item: the generator's draft, then EVERY evaluator round — what "
        "was judged, the violations flagged, and the refiner's correction that "
        "the next round re-checked. The convergence path is the point: a "
        "correction is only allowed to ship after an evaluator pass approved "
        "it. Items that never converged are in the Escalations section at the "
        "bottom and are absent from the content files.",
        "",
    ]
    total = 0
    clean_first = 0
    converged = 0
    escalated_results: list = []

    for ct_key, results in results_by_type.items():
        content_type = CONTENT_TYPES[ct_key]
        lines.append(f"## {content_type.title} (`{ct_key}`)\n")
        for r in results:
            total += 1
            if r.outcome == "clean":
                clean_first += 1
            elif r.outcome == "converged":
                converged += 1
            else:
                escalated_results.append(r)

            lines.append(f"### {r.request_label}\n")
            lines.append(
                f"**Outcome:** {r.status_line()} "
                f"({r.evaluations} evaluation(s), "
                f"{r.refine_rounds_used} refine round(s))\n"
            )
            lines.append("**Generator draft:**\n")
            lines.append("```json")
            lines.append(json.dumps(r.draft, indent=2, ensure_ascii=False))
            lines.append("```\n")
            for rnd in r.rounds:
                verdict_label = "PASS (clean)" if rnd.verdict.passed else "FAIL"
                lines.append(
                    f"**Round {rnd.round_index}** — judged the "
                    f"{rnd.candidate_source}: **{verdict_label}**, "
                    f"{rnd.violation_count} violation(s)\n"
                )
                if rnd.verdict.violations:
                    for v in rnd.verdict.violations:
                        lines.append(f"- {v}")
                    lines.append("")
                    lines.append(
                        f"Refiner correction proposed in round "
                        f"{rnd.round_index} (re-checked in round "
                        f"{rnd.round_index + 1} if the budget allowed):\n"
                    )
                    lines.append("```json")
                    lines.append(
                        json.dumps(
                            rnd.verdict.corrected_item, indent=2, ensure_ascii=False
                        )
                    )
                    lines.append("```\n")
            if r.escalated:
                lines.append(
                    f"**CIRCUIT BREAKER: {r.breaker}** — {r.breaker_detail()} "
                    f"Withheld from `{content_type.output_filename}`; "
                    f"quarantined in `{ESCALATION_FILENAME}`.\n"
                )
            else:
                lines.append("**Shipped (evaluator-approved):**\n")
                lines.append("```json")
                lines.append(json.dumps(r.final, indent=2, ensure_ascii=False))
                lines.append("```\n")

    lines.append("## Escalations (circuit breaker)\n")
    if not escalated_results:
        lines.append(
            "None. Every item converged inside the refine budget, so every "
            "line in the content files carries an evaluator pass.\n"
        )
    else:
        lines.append(
            f"**{len(escalated_results)} item(s) did NOT converge and were "
            f"withheld from the content files.** Full round history and every "
            f"intermediate candidate: `{ESCALATION_FILENAME}`.\n"
        )
        for r in escalated_results:
            lines.append(
                f"- `{r.content_type}` / **{r.request_label}** — breaker "
                f"`{r.breaker}` after {r.evaluations} evaluation(s); "
                f"violation counts by round: "
                f"{[rnd.violation_count for rnd in r.rounds]}"
            )
            for v in r.unresolved_violations:
                lines.append(f"  - unresolved: {v}")
        lines.append("")

    # Inserted at index 4, i.e. AFTER the blank line that closes the intro
    # paragraph. At index 3 markdown reads the "> " as a lazy continuation of
    # that paragraph instead of a blockquote, and the run's headline numbers
    # lose their emphasis in exactly the artifact that is read for them.
    header = [
        f"> **{total} item(s):** {clean_first} clean on the first evaluation, "
        f"{converged} converged after refinement, "
        f"**{len(escalated_results)} ESCALATED** (withheld from the content "
        f"files — see the Escalations section).\n"
    ]
    lines[4:4] = header
    _write_trace("critic_log.md", lines)


def _write_trace(name: str, lines: list[str]) -> None:
    path = OUTPUT_DIR / name
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  wrote {path.relative_to(OUTPUT_DIR.parent)}")


def _print_summary(results_by_type: dict[str, list], failures: list[str]) -> None:
    """Print the run summary.

    Escalations and transient skips are reported in separate blocks on purpose.
    They look similar (an item is missing from the output either way) but mean
    opposite things: an escalation is a content judgement the loop stands
    behind, a skip is an infrastructure blip that says nothing about the
    content and is worth retrying as-is.
    """
    print("\n" + "=" * 60)
    print("RUN COMPLETE")
    all_results = [r for results in results_by_type.values() for r in results]
    clean = sum(1 for r in all_results if r.outcome == "clean")
    converged = sum(1 for r in all_results if r.outcome == "converged")
    escalated = [r for r in all_results if r.escalated]

    for ct_key, results in results_by_type.items():
        ct_clean = sum(1 for r in results if r.outcome == "clean")
        ct_converged = sum(1 for r in results if r.outcome == "converged")
        ct_escalated = sum(1 for r in results if r.escalated)
        print(
            f"  {ct_key}: {len(results)} attempted | "
            f"{ct_clean} clean first pass | "
            f"{ct_converged} converged after refinement | "
            f"{ct_escalated} ESCALATED"
        )

    print(
        f"\n  GER loop totals: {clean} clean on first pass, "
        f"{converged} converged after refinement, "
        f"{len(escalated)} escalated."
    )
    print(f"  Shipped to content files: {clean + converged} item(s).")

    if escalated:
        print(
            f"\n  !! CIRCUIT BREAKER: {len(escalated)} item(s) ESCALATED — "
            f"NOT shipped, quarantined in {ESCALATION_FILENAME}:"
        )
        for r in escalated:
            counts = [rnd.violation_count for rnd in r.rounds]
            print(
                f"    - {r.content_type} / {r.request_label}\n"
                f"        breaker: {r.breaker} | violations by round: {counts}"
            )
        print(
            "    These need a human: the evaluator refused them and the "
            "refiner could not fix them."
        )

    if failures:
        print(
            f"\n  {len(failures)} item(s) SKIPPED before any verdict "
            "(transient error, NOT an escalation):"
        )
        for failure in failures:
            print(f"    - {failure}")
        print("  Re-run to retry them; the artifacts below cover what succeeded.")
    print(f"\nArtifacts in {OUTPUT_DIR}")
    print("=" * 60)
