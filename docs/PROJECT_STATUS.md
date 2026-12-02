# Project status: December 1, 2026

The adopted reviewed/gap-filling pipeline, independent A/B qualification coding, C adjudication and all 32 development policy decisions are complete. The finalized human outcome sample has 50 calls; pre-adjudication A/B kappa remains 0.490.

Completed experiment versions:

1. GPT-4.1 bounded architecture selection on 80 reused development calls, followed by all 583 existing test calls. Historical single/MAS/vote comparisons remain exploratory; the adopted pipeline was not replaced wholesale.
2. GPT-6 Luna medium/high on the same frozen 30 development calls with single/MAS/vote controls.
3. Matched GPT-6 Sol medium/high and Sol-minus-Luna comparisons on those same development calls. High did not establish a clear overall benefit.
4. The user fixed medium. Both Luna and Sol completed all 583 existing test calls with the same frozen single/MAS/vote controls. Exact results, human outcome comparisons, paired intervals, technical failures, costs and shared wall time are linked in the root README. No test-stage prompt tuning or high rerun was performed.

The earlier full-codebook coder used eight retrieved fitting examples per request; the newer bounded passes do not attach those demonstrations and inherit locked base fields. No target/test labels or finalized human answers entered prompts. The README/methods distinguish this scope from an end-to-end zero-shot or few-shot ablation claim.

The test split had already been inspected, so every later test comparison is exploratory. New codebooks, campaigns, languages, collection settings and future periods require separate labeled validation. Review routing and machine runtime do not establish net measured human savings.

English result publications preserve source transcripts, frozen IDs, original human labels and prior prediction artifacts. The API key files remain local/ignored and are read per authenticated transmission. Publication goes only to the personal feature branch and PR, not directly to main. Report drafts and private handoff notes are excluded.

Remaining submission work is to reconcile these results into final course materials as needed. Members confirm their own contribution statements and personally supply integrity details/signatures. A future confirmatory claim requires independently locked new data.
