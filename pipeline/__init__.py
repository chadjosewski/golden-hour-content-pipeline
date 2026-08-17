"""Golden Hour casualty-voice GER content pipeline (ELVTR Assignments #4, #6).

A retrieval-augmented generation pipeline that authors game-specific
casualty-voice content for Golden Hour (VR mass-casualty triage trainer) by
retrieving relevant chunks from the game's own GDDs (BM25 over knowledge_base/)
and generating grounded content with a critic agent that catches lore, tone,
and clinical-consistency breaks.

Assignment #4 built retrieve -> generate -> critique, where the critic's
correction shipped WITHOUT being re-judged. Assignment #6 closed that hole:
the flow is now a Generator -> Evaluator -> Refiner loop that re-evaluates
every correction, bounded by a fail-closed Circuit Breaker (attempt cap and
oscillation detection). An item the Evaluator never approves carries no
approved text and is quarantined to output/escalated.json rather than shipped
— deliberate, because this is clinical training dialogue.

Public entry points:
    pipeline.pipeline.run_dry_run()             # offline: retrieval + prompts
    pipeline.pipeline.run_live()                # live: the GER loop
    pipeline.selftest.run_selftest()            # offline retrieval self-test
    pipeline.loop_selftest.run_loop_selftest()  # offline GER loop self-test
"""

__version__ = "0.1.0"
