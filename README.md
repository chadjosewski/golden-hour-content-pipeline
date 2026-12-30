# Golden Hour — GER Content Pipeline (Generator → Evaluator → Refiner)

**Assignment #6 (Build a GER Pipeline)** for ELVTR's *Multi-Agent AI for Game
Development* course.

The game is **Golden Hour**, my capstone: a single-player VR serious game
(Unreal Engine 5.8, PC VR/OpenXR, Quest 3 via wireless streaming) that trains
EMS/paramedic trainees to triage, treat, and extract casualties from a
mass-casualty incident. Every casualty is driven by the open-source **Pulse
Physiology Engine**, so a casualty's face, breathing, and *voice* are a live
clinical readout rather than scripted animation. Trainees run **SALT** triage
and **MARCH**-ordered interventions in a re-escalating warm zone.

The content type is **casualty voice**. The pipeline retrieves from the game's
own design documents (RAG), generates a line, has an **Evaluator** check it
against a hard rule the design docs state — **an unconscious casualty produces
no words** — sends failures back through a **Refiner**, and **re-evaluates
every correction**. A **Circuit Breaker**
quarantines anything the loop cannot get past the Evaluator instead of shipping
it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/content-dark.svg">
  <img alt="Bar chart of the 15 voice-line requests by content type: pain barks 4 clean and 1 fixed; command responses 3 clean and 2 escalated; ambient decline 2 clean and 3 fixed." src="docs/charts/content-light.svg" width="800">
</picture>

*From the live run in [`output/critic_log.md`](output/critic_log.md): 9 clean on the first evaluation, 4 converged after refinement, 2 escalated and withheld. One run, so these are observations, not rates.*

## Pre-Build Declaration

**Content type:** Golden Hour's casualty *voice*: pain barks, command
responses, ambient decline lines. The GDDs specify them; none are authored.
Honestly: this extends my Assignment #4 RAG pipeline, not a from-scratch build.
A#4 generated these lines but had no loop — the critic's correction shipped
without ever being re-checked.

**The rule:** the hard-override rule in `casualty-facial-animation.md` >
*Core Rules*: when level of consciousness falls below the unconsciousness
threshold, vocalization is suppressed. An unconscious casualty produces no
intelligible words — only a described non-verbal sound, or silence.

**A failure, concretely:** a trainee kneels over a casualty who does not respond
to pain and hears *"please, don't leave me."* The trainee is being taught that
unconscious patients talk, and the voice — which this game sells as a live
clinical readout — has just lied about the vital sign it exists to report.

> *(Under the 150-word limit.)*

## What the Evaluator enforces

The Evaluator checks each item against an explicit **8-rule consistency list**
(`pipeline/prompts.py`), and every rule cites the GDD section it comes from.
The sharpest — the one declared above — is **R2, UNCONSCIOUS = NO WORDS**:

> An unconscious casualty (`consciousness = unconscious`) produces no
> intelligible speech at all — only a described non-verbal vocalization (moan)
> or silence. `is_intelligible_speech` MUST be false and `vocalization` MUST NOT
> contain quoted words.
> (`casualty-facial-animation` Unconscious hard-override: vocalization cue
> suppressed.)

It is identifiable in the GDD, verbatim, in
`knowledge_base/casualty-facial-animation.md` > *Core Rules*:

> **Hard-override rule**: two Stage 1 ground-truth conditions bypass the Stage
> 4–6 appraisal/coping path entirely and drive Stage 7 directly — (a) the arrest
> flag forces the Arrest output state (vocalization stops, fixed pose), and (b)
> level of consciousness below the unconsciousness threshold forces the
> Unconscious output state (gaze and vocalization suppressed). Ground truth
> outranks appraisal; a casualty can never "cope" its way out of arrest or
> unconsciousness.

This is not a generic validity check. It is a clinical claim my design
documents make about how this specific game's casualties behave, and it is
falsifiable per item: either the line has quoted words at that level of
consciousness or it does not.

The other seven rules are the same species — respiratory-distress speech
fragmentation, airway obstruction, the Pillar-5 compliance gate (consciousness
AND hearing AND mobility, never legs alone), physiology traceability, POC
scope, non-heroic tone, and decline-stage consistency — each with its GDD
citation in the rule text.

Roughly half the fifteen requests in `pipeline/requests.py` are deliberately
built to sit on one of these hard rules — an unconscious casualty asked for a
pain bark (R2), a tension-pneumothorax casualty in respiratory distress (R1),
an obstructed-airway casualty (R3), an unconscious casualty told to wave and a
conscious-but-deaf casualty told to walk (R4), and both late-stage unconscious
ambient items — so the Evaluator has real breaks to catch rather than
hypothetical ones.

## The GER loop and the Circuit Breaker

**The defect this fixes.** Assignment #4's version was single-pass: the critic
corrected an item and that correction shipped **without ever being
re-evaluated**. A correction that introduced a new violation went out silently.
There was no retry, no attempt cap, and no escalation path.

**The loop** (`run_ger_loop` in `pipeline/generation.py`):

1. **Generator** drafts a candidate from the retrieved GDD chunks.
2. **Evaluator** judges it against the 8-rule list, returning `passed`, the
   violations, and a corrected item.
3. Passed → that exact candidate is the final. Done.
4. Failed → the corrected item becomes the next candidate and goes **back
   through the Evaluator**. This is the edge A#4 did not have.
5. Repeat until it passes or a breaker fires.

Only a candidate an Evaluator pass actually approved is written to a content
file. That is enforced in the writer, not by convention.

**Circuit Breaker — two conditions, fail closed:**

| Condition | Trigger | Why |
|---|---|---|
| **Attempt cap** | `MAX_REFINE_ROUNDS = 3` corrections re-evaluated (≤ 4 Evaluator passes per item) | Each round is a real completion. An item still arguing with the rule list after three corrections is not a wording problem — it is a genuine conflict between the request and the GDD, and that needs a human, not a fourth API call. |
| **Oscillation** | The violation count fails to *decrease* between two consecutive rounds | The refiner is trading the same objection back and forth, or its fix introduced a new break. Burning the rest of the budget reaches the same escalation with a worse latency and cost bill, so break early. |

**Fail closed.** When either breaker fires, the item is **ESCALATED**: withheld
from the content files entirely and written to `output/escalated.json` with its
full round history — every verdict, every violation, every intermediate
candidate — so a human can adjudicate. This is clinical training dialogue for a
medical simulator; shipping a line the Evaluator never approved is exactly the
failure the Evaluator exists to prevent. Escalations are reported loudly in the
console summary and in `output/critic_log.md`, and are never silently dropped.

Escalations are kept **distinct from transient failures**. A dropped connection
or a rate limit still skips that item and continues the run, but it is reported
separately: a skipped item never got a verdict at all, while an escalated item
got up to four and was refused.

## What the Evaluator caught

**The live run: 15 requests, one GER loop each.** From `output/critic_log.md`:

> **15 item(s):** 9 clean on the first evaluation, 4 converged after refinement,
> **2 ESCALATED** (withheld from the content files — see the Escalations section).

**13 items shipped** — 5 in `pain_barks.json`, 3 in `command_responses.json`, 5
in `ambient_decline.json`. The two escalated items were withheld from the
content files and quarantined in `escalated.json` (`escalated_count: 2`). Both
were command-response items, which is why that one file holds 3 of its 5
requests. Every round of every item is in `critic_log.md`.

This is one run. I have not measured how much the split varies run to run, so
9 / 4 / 2 is an observation, not a rate.

### A correction that only survived because it was re-checked

`ambient_decline` — **tension pneumothorax / MID / altered / distress**. Round 1
judged the generator's draft **FAIL** with two violations. The decisive one is
**R1, RESPIRATORY-DISTRESS SPEECH**, quoted from `critic_log.md`:

> The vocalization 'I can't— can't get air— where am I? Help me, I can't— I
> can't—' is too long and contains too many distinct clauses for a casualty in
> severe respiratory distress. With respiratory_status = distress and declining
> SpO2 below 85%, speech must be clipped to a few words per breath maximum. The
> phrase 'where am I? Help me' represents a complete separate thought that
> requires breath control this casualty does not have.

**R8** (decline-stage consistency) was cited alongside it for the same length
problem, measured against mid-stage decline rather than against breath.

```json
// generator draft — vocalization
"I can't— can't get air— where am I? Help me, I can't— I can't—"

// shipped, after round 2 judged the correction PASS (clean)
"Can't— breathe— where—? Help— can't—"
```

The correction is clinically right because in this game speech length *is* a
vital sign. This item's own trigger says SpO2 *"has fallen below 85% and
continues to decline"*; at that point a casualty gets a few words per breath, so
a draft carrying two complete clauses and an intact question silently tells the
trainee there is more respiratory reserve here than there is. The shipped line
is five fragments and no complete thought — what that physiology actually sounds
like — and the confusion the item exists to convey survives in the stranded
"where—?".

The other three converged items were the same shape — a draft failed on a cited
rule, the correction was re-judged, and only the approved text was written —
including the declared rule **R2** firing on the late-stage unconscious
airway-obstruction item, whose draft described active stridor and gasping and
whose shipped line is silence broken by a faint involuntary airway sound.

In Assignment #4 that correction would have shipped unjudged, because A#4's
critic corrected an item once and wrote the correction out without re-checking
it. Here round 2 judged it, and only then was it written.

### The Circuit Breaker firing on real content

Two items escalated. Both are `command_responses`, both tripped the
**oscillation** breaker at 2 evaluations and 1 refine round.

**1. "wave your arm" / external hemorrhage / conscious / hearing / still.**
Violation counts by round: **1 → 3**. Round 1 flagged one R4 violation; the
refiner's fix came back with three (R4, R8, R5). The two rounds are arguing
opposite sides of the same taxonomy. Round 1's R4:

> With mobility='still', the physiology does not support purposeful movement AT
> ALL, so there should be NO visible attempt.

Round 2's unresolved R4, on the candidate that removed the attempt:

> 'still' is distinct from 'purposeful-movement' and 'ambulatory' in the SALT
> global sort taxonomy. The 'still' state means the casualty cannot perform
> purposeful movement at all (not just that they can't walk). Therefore, a
> conscious/hearing/still casualty responding to 'wave your arm' should attempt
> but fail to comply, or explain their inability…

Round 1 demanded no attempt; round 2, having got no attempt, asked for an
attempt or an explanation. That is not a wording defect the refiner can fix. It
is a real hole in my own design docs, and I can point at it:
`casualty-model.md` names the three mobility states the SALT global sort reads
(*"ambulatory, purposeful-movement, still"*) and then marks their derivation
**"[To be designed] — … how mobility/behavior state
(ambulatory/purposeful-movement/still) is derived from the physiology state for
the SALT global sort."** There is no authored answer to whether a conscious,
hearing casualty in the *still* queue may visibly try and fail, so both rounds
are defensible and neither is checkable. A fourth API call would have kept
trading the same objection.

**2. "squeeze my hand" / open chest wound / altered / hearing / purposeful.**
Violation counts by round: **2 → 2** — the same two rules (R1, R8) both times.
The unresolved R1 fails a candidate it has just called compliant:

> The current response states '[no speech attempted]' which is compliant, but
> the physiology_trace needs to be clearer that the absence of speech is BECAUSE
> of respiratory distress, not merely that speech would be fragmented IF
> attempted.

R1 as written constrains *speech*; this objection is about the wording of the
`physiology_trace` field, which R1 never mentions. R8's unresolved objection is
the same species — it wants the decline stage named explicitly in the trace.
Both are demands the rule list does not actually state, so there is no wording
that provably satisfies them. Round 2's proposed correction does add
`decline_stage = mid` and the causal phrasing; whether a third round would have
passed it is unknown, because the breaker fired first, deliberately. That is the
trade the oscillation rule makes: a bounded cost, and a human gets the complete
round history instead of a line nobody approved.

**What a human should do**, per item, before re-running:

- *"wave your arm"* — decide what "still" means in this game (no motor output at
  all, or no *purposeful* movement with failed attempts permitted), write that
  into the SALT taxonomy in `casualty-model.md`, then either restate R4 to match
  or drop the request as unanswerable.
- *"squeeze my hand"* — decide whether R1 and R8 constrain the
  `physiology_trace` field or only the response text, and say so in the rule
  text. As written, the Evaluator can always ask for one more clarifying clause.

Neither is fixable by the loop, which is the case the breaker exists for. What
the loop is entitled to claim here is narrower than "the Evaluator was right":
it caught a genuine conflict between the request, the rule list, and the GDD,
refused to ship into it, and left a complete record.

## The content gap this fills

Golden Hour's design is deep on *systems* (physiology LOD, SALT derivation,
the seven-stage facial-affect pipeline) but **thin on authored casualty
voice**. Three kinds of line are specified as requirements but not written:

1. **Pain / plea barks** — the short vocalizations a wounded casualty emits,
   keyed by injury × severity × consciousness × respiratory status × affect.
2. **Command-response lines** — what a casualty says or does when the trainee
   issues a voice command ("if you can hear me, wave"; "move to the flag if
   you can walk") — the SALT global-sort behavior (Pillar 5, *the scene
   listens*).
3. **Ambient decline vocalizations** — non-command idle lines that track
   physiology decay over time (Pillar 2, *the face/voice is a vital sign*).

All three are **casualty voice**, and all three must obey hard clinical rules
the GDDs state (a casualty in respiratory distress cannot deliver calm
sentences; an unconscious casualty produces no words; compliance gates on
hearing, not leg function). That is exactly the kind of content where an
Evaluator earns its place — and where shipping an unchecked "fix" does real
harm, since the line teaches a clinician something.

## What this pipeline produces

One live run writes to `output/`:

| File | Contents |
|---|---|
| `pain_barks.json` | Pain/plea barks across the POC injury space — **approved items only** |
| `command_responses.json` | Command-response lines across the SALT compliance gate — **approved items only** |
| `ambient_decline.json` | Ambient decline lines across early/mid/late decay — **approved items only** |
| `escalated.json` | **The Circuit Breaker's quarantine.** Items that never converged, with every round, every violation, and every intermediate candidate. Written on every run, including runs with zero escalations, so an absent file can never be misread as "nothing escalated". |
| `retrieval_trace.md` | Per item: the exact query, the top retrieved chunk(s) with source doc + heading, and the resulting output — side by side. Escalated items appear marked and **without** an output block. |
| `critic_log.md` | Per item: the generator's draft, then **every** Evaluator round — what was judged, the violations, the correction the next round re-checked — plus an Escalations section |

`output/` now holds the **A#6** run's artifacts, including `escalated.json` and
the per-round `critic_log.md` format. The five A#4 files that used to sit at
these paths were produced by the A#4 live run at commit `0d72036`, before the
loop existed; `run_live` writes to the same paths, so the A#6 run overwrote them
in place and A#4's remain recoverable from that commit
(`git show 0d72036:output/critic_log.md`). Any quotation of A#4 output in the
appendix below is a quotation of that commit, not of the working tree.

Each generated item is **pydantic-validated structured JSON**: the line text
(or a described non-verbal vocalization), the trigger/gating condition, the
injury/consciousness/hearing/mobility/affect keys, and a `physiology_trace`
field that names the physiology variable the line derives from.

## The full flow

The same diagram source is committed standalone as
[`architecture.mmd`](architecture.mmd).

```mermaid
flowchart TD
    KB[("knowledge_base/*.md<br/>(8 Golden Hour GDD docs,<br/>copied in — self-contained)")]
    REQ["requests.py<br/>(POC injury x state<br/>request specs)"]

    subgraph RET["Retrieval — BM25, offline (retrieval.py)"]
        CHUNK["chunk_markdown<br/>(split on headings,<br/>keep source_doc + heading)"]
        INDEX["BM25Okapi index<br/>(181 section chunks)"]
        QUERY["build_query<br/>(content-type terms +<br/>injury/state keys)"]
        TOPK["retrieve top-k chunks<br/>(with provenance + score)"]
        CHUNK --> INDEX
        QUERY --> TOPK
        INDEX --> TOPK
    end

    subgraph GER["GER loop — run_ger_loop (generation.py)"]
        G["GENERATOR<br/>(anthropic SDK)<br/>draft from retrieved chunks<br/>+ request keys only"]
        E{"EVALUATOR<br/>(anthropic SDK)<br/>checks 8 GDD consistency rules<br/>-> passed? + violations + fix"}
        R["REFINER<br/>(the evaluator's corrected item<br/>becomes the next candidate)"]
        B{"CIRCUIT BREAKER<br/>refine rounds = 3?<br/>violations stopped falling?"}
        G -->|"candidate item"| E
        E -->|"FAIL"| B
        B -->|"budget left AND<br/>violations still falling"| R
        R -->|"re-evaluate the correction"| E
    end

    KB --> CHUNK
    REQ --> QUERY
    REQ --> G
    TOPK -->|"grounded context"| G
    TOPK -->|"ground truth to check against"| E

    E -->|"PASS — the judged candidate"| OUT[("output/*.json<br/>(pain_barks,<br/>command_responses,<br/>ambient_decline)")]
    B -->|"BREAKER TRIPPED — fail closed:<br/>quarantine, never ship"| ESC[("output/escalated.json<br/>(full round history<br/>for human adjudication)")]
    E -->|"every round: candidate +<br/>violations + correction"| CLOG[("output/critic_log.md")]
    TOPK -->|"query + chunks + output"| RTRACE[("output/retrieval_trace.md")]

    ESC --> HUMAN["Human adjudication<br/>(fix the request, the rule,<br/>or the item — then re-run)"]
    OUT --> GAME["Golden Hour (UE 5.8)<br/>casualty-voice content:<br/>barks, command responses,<br/>ambient decline lines"]
```

1. **Retrieve.** Every one of the 8 GDD docs in `knowledge_base/` is chunked by
   markdown section (181 chunks — the two document-management section types are
   skipped at chunk time, see Voice Judgment tweak 3), each keeping its
   `(source_doc, heading)`
   provenance, and indexed with BM25 (`rank-bm25`, pure Python — no vector DB,
   no embedding service, no network). For each request the pipeline builds a
   targeted query from the content-type terms + the injury/state keys, and
   retrieves the top-k chunks (default 4).
2. **Generate.** The *Generator* role (Anthropic SDK, default
   `claude-sonnet-4-5`) authors one candidate item from **only** the retrieved
   chunks + the request keys.
3. **Evaluate → refine → re-evaluate.** The *Evaluator* role reviews the
   candidate against the same retrieved context and the 8-rule consistency
   list, returns the violations, and emits a corrected item. If the candidate
   failed, that correction becomes the next candidate and is judged again. The
   loop repeats until an Evaluator pass approves a candidate or a Circuit
   Breaker fires; every round is logged.
4. **Ship or quarantine.** Only the exact candidate an Evaluator approved is
   written to a content file. Anything the loop could not clear is quarantined
   in `escalated.json` for a human.

## How to run

Prerequisites: [uv](https://docs.astral.sh/uv/) and (for the live run only) an
Anthropic API key. The repo commits `.python-version` (3.13) and `uv.lock`, so
`uv sync` deterministically selects Python 3.13 (downloading it if needed — the
system default here is 3.14, which some wheels reject) and installs the exact
locked dependency set.

Windows PowerShell:

```powershell
git clone https://github.com/chadjosewski/golden-hour-content-pipeline.git
cd golden-hour-content-pipeline
uv sync

# Offline checks — no API key needed:
uv run python -m pipeline.loop_selftest   # GER loop + circuit breaker (5 cases)
uv run python -m pipeline.selftest        # retrieval self-test (3 known queries)
uv run python -m pipeline --no-llm        # dry run: queries + chunks + prompts

# The same three are also reachable as CLI flags: --loop-selftest, --selftest, --no-llm

# Live run — needs a key:
$env:ANTHROPIC_API_KEY = "sk-ant-your-key"
uv run python -m pipeline                 # run the GER loop, write output/
```

Notes:

- The API key is read from the environment only. It is never committed — `.env`
  is gitignored, and `.env.example` documents the two variables.
- The model defaults to `claude-sonnet-4-5`; override with
  `$env:MODEL = "<model-id>"`.
- `--top-k N` overrides how many chunks are retrieved per request.
- A live run **overwrites `output/`** in place. The artifacts reported in
  [What the Evaluator caught](#what-the-evaluator-caught) are that run's; re-run
  only if you mean to replace them. The three offline checks write nothing.
- **Offline vs live.** All three offline checks run with no key. Only
  `uv run python -m pipeline` calls Anthropic.

## Proof without an API key

The live run above needed a key. The loop is **also** proven with no key at all,
against a **scripted stub client** — no network, fully deterministic, same
result every run — so a grader can verify the loop and its breaker on a clean
clone without spending a cent. The stub replaces only the model; the real
`generate_item`, `critique_item`, and `run_ger_loop` code paths execute
unchanged, including JSON extraction and pydantic validation of every item.

`uv run python -m pipeline.loop_selftest` runs five cases and exits non-zero on
any failure:

| Case | Proves |
|---|---|
| **A** clean first pass | Passes round 1; the Refiner never runs; 1 Evaluator call. |
| **B** converges | Fails once, the correction is **re-evaluated**, then passes. Exactly 1 refine round; the shipped text is the corrected text, and round 2's candidate is asserted equal to round 1's correction. |
| **C** attempt cap | Never converges with violations falling 4 → 3 → 2 → 1, so the **cap** (not oscillation) stops it at 4 Evaluator passes. `final` is `None`; nothing ships. |
| **D** oscillation | Violation count stays flat (2, 2) and the breaker fires at round 2 — provably *early*: four verdicts are scripted but only two may be consumed, and the fourth is a **passing** one. Disable the breaker and the loop runs on to that pass and reports `converged`, so case D fails nine checks. The early stop is what the assertions detect, not something they assume. |
| **E** full `run_live` | The real orchestrator end to end against the real knowledge base, writing real artifacts to a temp directory. Asserts the quarantined text is **absent** from all three content files and from the retrieval trace, **present** in `escalated.json` with all four rounds, that 14 of 15 items ship (this scenario scripts exactly one escalation — not the live run's count), that the converged item shipped its refined text and not its draft, and that the console summary shouts the breaker. |

Case E redirects the output directory to a temporary folder on purpose: the
files under `output/` are the graded live-run evidence, and a self-test that
overwrote them with stub text would destroy the thing it exists to support.

### What is verified vs. not (Assignment #6)

- **Verified offline, no key:** the loop self-test (64 checks across the 5 cases
  above, all passing); the retrieval self-test (3/3 queries rank their expected
  doc first); the `--no-llm` dry run for all three content types; all three CLI
  flags. Case E additionally proves the fail-closed rule end to end through the
  real writers.
- **Verified negatively:** the loop self-test was re-run with the fail-closed
  filter deliberately regressed (escalated items shipped anyway, as A#4 would
  have). It failed with three specific check failures rather than passing
  quietly, so the assertions are real, not decorative.
- **Verified live:** the loop against the live Anthropic API
  (`claude-sonnet-4-5`) for all 15 requests — 9 clean, 4 converged, 2 escalated,
  13 items shipped, written to `output/`. The finding, with the quoted
  violations, is in
  [What the Evaluator caught](#what-the-evaluator-caught). The distinction
  between offline and live still matters: the offline cases script the model's replies,
  so what they prove is the loop's control flow, its accounting, and its
  shipping rule — only the live run shows how often the *real* Evaluator
  actually disagrees, converges, or escalates. And that is one run, not a
  measured rate.
- **Still not verified (unchanged from A#4):** that these lines survive contact
  with the UE 5.8 runtime, and clinical plausibility beyond my own judgement as
  the project's subject-matter expert of record.

## Repo layout

| Path | Purpose |
|---|---|
| `knowledge_base/` | The 8 Golden Hour GDD docs, copied in so the repo is self-contained and runnable after a clean clone |
| `pipeline/retrieval.py` | BM25 section-chunking + indexing + query building + provenance — the RAG core |
| `pipeline/requests.py` | The POC injury × state request specs for all three content types |
| `pipeline/schema.py` | Pydantic schemas for the three content types, the evaluator verdict, and the escalation file |
| `pipeline/prompts.py` | The 8-rule consistency list + generator/evaluator prompt builders |
| `pipeline/generation.py` | Anthropic SDK generator + evaluator calls, **the GER loop and its circuit breaker** (`run_ger_loop`, `MAX_REFINE_ROUNDS`), robust JSON extraction, schema validation |
| `pipeline/pipeline.py` | Orchestration: dry run, live run, the fail-closed content writer, and the trace/quarantine writers |
| `pipeline/selftest.py` | Offline retrieval self-test (3 known queries → expected source doc) |
| `pipeline/loop_selftest.py` | Offline GER loop + circuit-breaker self-test against a scripted stub client (5 cases, no key, deterministic) |
| `pipeline/__main__.py` | CLI (`--no-llm`, `--selftest`, `--loop-selftest`, `--top-k`) + top-level error guard |

## Rubric map — Assignment #6

| Criterion | Where it is satisfied |
|---|---|
| **Working Pipeline** | `run_ger_loop` in `pipeline/generation.py`: Generator drafts, Evaluator judges, Refiner's correction is fed back and **re-evaluated**, and two Circuit-Breaker conditions escalate what the loop cannot self-correct. `pipeline/loop_selftest.py` proves all four states offline (clean / converged / attempt-cap / oscillation) plus a full `run_live` end to end |
| **Evaluator Quality** | The 8-rule list in `pipeline/prompts.py`, each rule citing its GDD section. The declared rule, **R2 UNCONSCIOUS = NO WORDS**, is quoted from `knowledge_base/casualty-facial-animation.md` > *Core Rules* (the hard-override rule) in [What the Evaluator enforces](#what-the-evaluator-enforces). Seven of the fifteen requests are built to sit on a rule so the Evaluator has a real break to catch |
| **Game Connection** | The game is named throughout (**Golden Hour**, UE 5.8 VR triage trainer); the content type is casualty voice, keyed to the runtime's own injury/consciousness/hearing/mobility fields with a `physiology_trace` per line; [What the Evaluator caught](#what-the-evaluator-caught) reports the live-run finding — 13 of 15 items shipped, and the 2 quarantined ones failed on a real hole in this game's own SALT "still" taxonomy and its rule list, not on generic prose problems |
| **ReadMe** | [Pre-Build Declaration](#pre-build-declaration) (all three answers, under the 150-word limit), [What this pipeline produces](#what-this-pipeline-produces), [What the Evaluator enforces](#what-the-evaluator-enforces), [The GER loop and the Circuit Breaker](#the-ger-loop-and-the-circuit-breaker), and [What the Evaluator caught](#what-the-evaluator-caught) |

---

# Appendix — Assignment #4 (not part of the #6 submission; prior assignment's record)

> **Note:** `output/` now holds the **A#6** run's artifacts. Every line quoted
> below is from commit `0d72036`, recoverable with
> `git show 0d72036:output/pain_barks.json`.

Everything below documents the Assignment #4 submission, whose pipeline this
one extends. It describes the **single-pass** behaviour (one critique, no
re-evaluation, no breaker) as it stood at commit `0d72036`, where the five
artifacts under `output/` were that run's. It is preserved as A#4's
evidence, not as a description of the current loop.

> **Assignment #3 vs #4.** My A#3 repo (`golden-hour-agent-crew`) fed the crew
> a hand-distilled `design_facts.md` — a plain file read, *not* RAG. A#4 does
> real retrieval: it indexes the eight raw GDD documents at runtime with BM25
> and grounds every generation in the chunks it retrieves, so the content
> tracks the GDDs' actual vocabulary and rules instead of a summary I wrote by
> hand.

## Rubric map — Assignment #4

| Criterion | Where it is satisfied |
|---|---|
| **Game-Anchored Source** | `knowledge_base/` holds the game's own 8 GDDs (not a hand-written summary); every generation is grounded in chunks retrieved from them, with `(source_doc, heading)` provenance shown in `output/retrieval_trace.md` |
| **Content Fit** | Three casualty-voice content types the game specifies but hasn't authored (`pain_barks`, `command_responses`, `ambient_decline`); each item is game-ready structured JSON with the injury/state keys the runtime keys off, plus a `physiology_trace` field tying the line to a Pulse variable |
| **RAG Implementation** | `pipeline/retrieval.py` — real runtime retrieval: BM25 over 181 section chunks, targeted per-request queries, top-k grounded context passed into generation. `pipeline/selftest.py` proves retrieval hits the right doc; `--no-llm` prints the full retrieve→prompt path |
| **Consistency Checking** | `pipeline/prompts.py` 8-rule list + the critic role in `pipeline/generation.py`; the generate→critique→revise loop logs each draft, the violations flagged, and the correction in `output/critic_log.md`. Several request states (unconscious, respiratory distress, conscious-but-deaf) sit on a hard rule so the critic reliably has a real break to catch |
| **Voice Judgment** | The [Voice Judgment](#voice-judgment) section below — best bark, the Pillar-5 gate item, a before/after critic catch, two weakest lines, and an explicit register assessment, with every line attributed to the artifacts quoted verbatim from the committed live-run files (commit `0d72036`) — plus three concrete prompt/retrieval tweaks with observable before/after |

## Voice Judgment

**Live run — commit `0d72036`** (*"live run — commit the graded evidence"*).
That commit is the first full generate → critique pass, and all five artifacts
were committed and tracked there: `output/pain_barks.json`,
`output/command_responses.json`, `output/ambient_decline.json`,
`output/critic_log.md`, `output/retrieval_trace.md`. 15 items generated, 4
revised by the critic, 11 passed clean. Every line attributed to the artifacts
below was copied verbatim out of those files **as they stood at `0d72036`** —
the A#6 run has since overwritten those same paths in the working tree.

### Best bark

`output/pain_barks.json`, the *tension pneumothorax / critical / conscious /
respiratory distress* item:

> **"I can't—I can't breathe!"**
> `physiology_trace`: *"Respiration rate, SpO2, intrathoracic pressure (tension
> pneumothorax pathology modeled by Pulse)"*

The casualty gets two words out, runs out of air, and starts the sentence over.
That restart is the clinical readout: at critical tension pneumothorax a trainee
should be getting two or three words per breath, and this line cannot be
delivered any other way — the fragmentation is caused by the physiology rather
than decorating it. It never reaches for the movie version — no "I'm dying", no
"don't let me die".

I want to be precise about where that came from, because it is not all
retrieval. The critic passed it clean on the first pass, and the generator never
saw the rule list (tweak 1 below) — so the clipped delivery came from the
request keys (`respiratory_status: distress`, `affect: panicked`) and the
`gasping` term I authored into this request's query, plus the model's own
instincts. Not from a rule telling it to fragment the line, and not from the
retrieved context: none of the four chunks retrieved for this item says anything
about how a casualty in respiratory distress speaks. What retrieval supplied
here was the clinical *frame* rather than the register — the top four are
`treatment-interventions.md` > *Acceptance Criteria* / *Overview* / *Core Rules*
and `pulse-physiology-integration.md` > *Overview*, which is where needle
decompression as *the* tension-pneumothorax intervention comes from, and that is
what gives the line an off-ramp: treat it and the bark stops being true. One
more boundary worth naming — of the three variables in the trace, SpO2 and
respiration rate are GDD vocabulary, but *intrathoracic pressure* appears
nowhere in the eight documents. The generator reached outside the retrieved
context for it, correctly. That is the edge of what RAG is doing here, and the
Pillar-5 item below is where retrieval actually carries the result.

### The Pillar-5 gate, working

This is the item I most wanted the pipeline to get right, because it is the
Pillar 5 design test almost word for word. `retrieval_trace.md` shows the top
chunk retrieved for this request was `game-concept.md` > *Pillar 5: The scene
listens — communication is a mechanic* (bm25=58.16), containing: *"If a
casualty's response to the trainee's voice cannot be traced to that casualty's
physiological state (consciousness, hearing, mobility), it does not ship."*

From `output/command_responses.json` — casualty is `consciousness: conscious`,
`can_hear: false`, `mobility: ambulatory`, commanded *"Move to the flag if you
can walk"*:

> `compliance`: `no-response`
> `response`: *"[no response — remains still, eyes scanning the trainee's face
> and lips with visible confusion; head tilted slightly as if straining to parse
> meaning from visual cues alone]"*
> `physiology_trace`: *"hearing capability = false (gates compliance per Pillar 5
> design test; consciousness and mobility are present but insufficient without
> hearing to process spoken command)"*

This casualty is awake and their legs work. The naive generation is them
walking to the flag — mobility is the field that looks like it decides the
answer. It isn't, and the pipeline didn't take the bait: compliance gates on
hearing, so the correct output is no compliance at all. Retrieval is what
carried it. Chunk #4 for this same query was `casualty-model.md` > *Open
Questions*, which states the constraint outright: *"a deaf or unconscious
casualty must not auto-comply with a spoken global-sort command just because
their legs work"*. That rule lives in my GDDs, was retrieved at runtime, and
shows up in the generated `physiology_trace` — which is the entire claim RAG is
supposed to make.

The response is also not merely blank. The lip-scanning and the head tilt are
exactly the observable a trainee needs: *this person is watching me and not
hearing me*. That is the triage signal, and it was generated, not authored by
me. The critic passed this item clean.

### A real critic catch, before → after

`output/critic_log.md`, first item — *external hemorrhage / severe / conscious /
fearful*. Verdict **REVISED**, two violations from different rule classes. The
log shows the full JSON on both sides; the changed fields are:

```json
// pre-critic draft
"vocalization":     "Oh God—I'm bleeding out—please help me!",
"physiology_trace": "hemorrhage"

// post-critic corrected
"vocalization":     "Oh God—there's so much blood—please, I need help!",
"physiology_trace": "hemorrhage rate"
```

**R7 (grounded, non-heroic tone)** — the critic called "bleeding out" *"a
cinematic phrase rather than grounded reality"*, reasoning: *"A real person in
severe hemorrhage would more likely reference what they see/feel directly"*.
That is the right call and it is the distinction the whole tone rule exists for.
"Bleeding out" is a *diagnosis*; the casualty does not have one. What they have
is the sight of their own blood on their hands. The corrected line reports an
observation instead of a prognosis, which is both more real and more useful —
a casualty narrating their own mortality is a movie, and it also teaches the
trainee nothing.

**R5 (physiology-traceability)** — `"hemorrhage"` is the category, `"hemorrhage
rate"` is the named variable. This looks pedantic and isn't. The point of the
`physiology_trace` field is Pillar 2: every line must be traceable back to a
named Pulse variable at a specific time. "Hemorrhage" does not identify a signal
you can threshold or watch cross a boundary, so a line traced to it cannot be
verified, tuned, or invalidated by treatment. "Hemorrhage rate" can. A trace
that names a category is a trace that cannot be checked.

The other three revisions in the log are qualitatively different classes, which
is why I consider the critic load-bearing rather than decorative: R7 again on a
different casualty (the Green stoic's *"I'm fine. Help the others first."*
flagged as *"cinematic hero dialogue—a stoic sacrifice trope"*, corrected to
*"I can walk. It's not bad."*); R8 on a mid-decline line whose grammar was too
organized for altered consciousness; and R1+R8 together on a line that narrated
the physiology instead of rendering what a trainee would actually hear.

### Weakest lines

**The one that would actually break in-game.** The mid-decline tension
pneumothorax item in `output/ambient_decline.json` carries
`"is_intelligible_speech": false` — and its vocalization contains words:
*"Gasping breaths punctuated by fragmentary confused speech: "Can't... where...
I can't..." — words clipped short by air hunger, each phrase breaking into a
grunt or whimper mid-attempt"*. That boolean is the field I intend the runtime
to route on — false sending a line to the breathing/SFX layer instead of to
lip-sync. Nothing is wired yet, so this is a design contract rather than
observed behaviour; but on that contract those three fragments are silently
dropped, and the trainee hears gasping but never
hears the casualty *try* to speak, which is precisely the mid-decline signal
this item exists to deliver. The line reads well and is wired wrong.

Nothing in the pipeline catches it, and I checked all three places it could
have been caught. R2 forbids quoted words only when `consciousness =
unconscious`; this casualty is `altered`. R3 forbids them only when
`respiratory_status = obstructed`; this one is `distress`. R1 governs whether
speech is fragmented, not whether it should exist at all — the line *is*
fragmented, so R1 has nothing to say about the flag. The schema states the
intended contract in the field's own description — false when the casualty
produces *"only a described non-verbal vocalization (moan/gurgle/gasp/stridor)
rather than words"* — but states it as documentation, with no validator behind
it. The result is the sharpest thing in the log: the critic *did* revise this
exact item, citing two separate rules (R1 and R8), and shipped it
self-inconsistent anyway. Not a miss for lack of attention — a miss because no
rule in the set is looking at the flag and the text together.

The fix is a cross-field invariant rather than another rule for the critic to
police: if `is_intelligible_speech` is false, the vocalization must contain no
quoted speech — at *any* consciousness or respiratory state. That belongs in the
pydantic model, where it fails validation deterministically, not in the rule list
where it depends on the critic noticing. This is the single most useful thing
the live run taught me, and I would not have found it without generated data to
look at.

**The one that sounds wrong.** The hemorrhage bark, *after* correction. **"Oh
God—there's so much blood—please, I need help!"** is still the most theatrical
line in the set: the revision went after "bleeding out" and left the "Oh God"
opener and the exclamation point standing, and sitting next to *"I can walk.
It's not bad."* it sounds like it came from a different game.

Its trace is the thinnest in the file, too — `"hemorrhage rate"`, two words,
against the unconscious casualty's trace, which names the Stage-1 input, the
hard-override rule, and the Stage 4–6 bypass. The revealing part is that the
missing detail is not actually missing: the same item's `trigger` field already
reads *"Hemorrhage rate crosses severe threshold while casualty remains
conscious with normal respiratory function; fear appraisal active"*. The
threshold is sitting one field above the trace. So this is a schema problem, not
a generation problem — `physiology_trace` is the field the runtime traces from,
and R5 never requires it to carry what `trigger` already knows. Tightening R5 to
require the variable **and** the threshold or direction that fired it closes
that gap; I would pair it with one clause in R7 covering involuntary
interjections, since "Oh God" is credible as breath and not as a line opener
with an exclamation point behind it.

### Does this sound like Golden Hour?

Mostly, and the failures are informative. Golden Hour's register is
clinical-documentary — the anti-pillar is *not gratuitous*, and a casualty is a
readout, not a performer. The set spans that range unevenly:

- **Dead on.** *"I can walk. It's not bad."* — the Green stoic. Understated,
  volunteers something clinically useful (ambulatory, oriented, no distress),
  asks for nothing. This is the register the game wants, and note it only exists
  because the critic killed the hero-trope draft.
- **The strongest register signal is what the set refuses to write.** The
  critical *unconscious* hemorrhage casualty produces
  `"[no vocalization — silent except for shallow breathing]"` with
  `is_intelligible_speech: false`. A generator optimizing for drama writes a
  dying speech at exactly that slot. This one writes silence and then *justifies*
  it, tracing to *"level of consciousness (Stage 1 physiological input, read
  from Pulse Physiology Integration); bypasses Stage 4–6 appraisal/coping path
  per hard-override rule"*. Same discipline on the airway-obstruction bark:
  `is_intelligible_speech: false` and
  `"[harsh inspiratory stridor with panicked catch on each breath]"`. Stridor is
  the clinical finding — an obstructed airway physically cannot form words — and
  the generator produced the non-speech vocalization unaided; the critic passed
  it clean and never had to cite R3. Both are game-usable as authored under the
  routing contract described above, where that boolean decides
  whether a line goes to lip-sync or to the breathing/SFX layer — which is
  also why the one item where the flag and the text disagree (above) is the
  worst defect in the set.
- **Off-register.** The hemorrhage bark, as above.

The honest limitation across the set: the conscious, speaking casualties cluster
tightly on fear. Five of the six are keyed to some flavour of it — *fearful*,
*panicked*, *frightened but cooperative*, *weak, pleading*, *anxious but lucid*
— and the only one that is not is the stoic Green, who is stoic because my
request key says so. Dissociation, flat denial, and anger are all real
presentations under this kind of injury and none of them appear anywhere in the
15 items; `dissociated` is even listed as an example affect in the schema and
never once used. So the affect range here comes from the `affect` keys in my
request specs, not from the generator reaching for range on its own. Widening it
is a request-spec and R7 job, not a model job.

### Prompt / retrieval tweaks made to improve game-fit

Three, all with observable before/after in the repo:

1. **Prompt tweak — moved the 8-rule consistency list out of the generator
   prompt, leaving it only in the critic** (`pipeline/prompts.py`). Originally
   both roles got the rules; the generator self-censored, so the critic had
   nothing to catch and `critic_log.md` came back with every item marked clean —
   the consistency-checking evidence was empty. With the rules critic-only, the
   unconscious / respiratory-distress / conscious-but-deaf requests are genuine
   traps again, and the committed log shows 4 of 15 items revised with cited
   rule violations. The module carries a comment saying not to "helpfully" put
   the rules back.
2. **Retrieval tweak — trimmed the shared per-content-type anchor terms and
   doubled the weight of the per-request key terms** (`pipeline/requests.py`).
   The ~7-term anchor phrase prepended to every query dominated BM25, and two
   structurally different `ambient_decline` requests were retrieving a
   byte-identical top-4. After the change, no two requests within a content type
   retrieve an identical chunk set.
3. **Retrieval tweak — excluded document-management sections from the index**
   (commit `eea9e75`). A dry run at the original commit showed 10 of 60
   retrieved grounding slots (16.7%) were `Cross-References` sections — a
   doc-to-doc reference grid. It scores highly on BM25 precisely because it is
   dense with system nouns, and it is worthless as casualty-voice grounding, so
   it was crowding out the sections that describe how a casualty actually looks
   and sounds. `Build Agents` (a list of which agent builds which system) was
   excluded in the same commit as the same class of document-management
   content, but honesty requires the distinction: it never actually surfaced in
   a retrieved slot at any commit I measured, so it was excluded pre-emptively,
   not because it was measured crowding anything out. They are now skipped
   at chunk time rather than filtered from results, so BM25's corpus statistics
   stay honest. Metadata in retrieved slots went from 16.7% to 0%, and it is
   directly visible in `retrieval_trace.md`: the Pillar-5 item quoted above
   retrieves *Pillar 5*, *Unique Hook*, *Core Rules*, and *Open Questions* —
   four content sections, no metadata.

## What was verified vs. not (Assignment #4)

- **Verified offline (no API key):** `uv sync` on pinned Python 3.13; the
  retrieval self-test (3/3 queries rank their expected doc #1); the `--no-llm`
  dry run for all three content types, with no two requests in any content type
  retrieving an identical chunk set; every module imports cleanly; the JSON
  extractor and the fail-fast no-key guard.
- **Verified live (commit `0d72036`):** the full generate → critique → revise
  loop against Anthropic (`claude-sonnet-4-5`) for all 15 requests. It produced
  the three `output/*.json` content files (5 pydantic-validated items each) plus
  `retrieval_trace.md` and `critic_log.md`; the critic revised 4 of 15 items with
  cited rule violations and passed 11 clean. Those five files were committed as
  generated at `0d72036`, which is where they remain — the A#6 run has
  overwritten those paths in the working tree.
- **Not verified:** that these lines survive contact with the runtime — nothing
  has been imported into the UE 5.8 project yet, so "game-ready JSON" means
  correctly *shaped* for the runtime keys, not consumed by it. Clinical
  plausibility is my own judgment as the project's subject-matter expert of
  record; there has been no external clinical review.
  And this is a single run — I have not measured how much the output varies
  run to run, so the 4-of-15 critic catch rate is one observation, not a rate.

---

Chad Josewski — ELVTR Multi-Agent AI for Game Development.
Assignment #6 (GER pipeline) above the appendix divider; Assignment #4 (RAG
content pipeline) below it.
