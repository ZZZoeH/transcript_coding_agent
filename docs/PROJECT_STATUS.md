# Project status: December 2, 2026

The adopted reviewed/gap-filling pipeline, independent A/B qualification coding, C adjudication and all 32 development policy decisions are complete. The finalized human outcome sample has 50 calls; pre-adjudication A/B kappa remains 0.490.

Completed experiment versions:

1. GPT-4.1 bounded architecture selection on 80 reused development calls, followed by all 583 existing test calls. Historical single/MAS/vote comparisons remain exploratory; the adopted pipeline was not replaced wholesale.
2. GPT-6 Luna medium/high on the same frozen 30 development calls with single/MAS/vote controls.
3. Matched GPT-6 Sol medium/high and Sol-minus-Luna comparisons on those same development calls. High did not establish a clear overall benefit.
4. The user fixed medium. Both Luna and Sol completed all 583 existing test calls with the same frozen single/MAS/vote controls. Exact results, human outcome comparisons, paired intervals, technical failures, costs and shared wall time are linked in the root README. No test-stage prompt tuning or high rerun was performed.

5. Matched fixed eight-example versus empty-example Luna medium on all 80 existing development calls, across single/MAS/vote. Category improves; consent false positives fall but only three positives limit interpretation.
6. Exact development bank retained on all 583 existing test calls, with historical Version 4 Luna controls, all three architectures and the same finalized 50 human outcomes. Complete English results, paired intervals, errors, costs and source/prediction audits are linked in the README. Historical control differences and prior test exposure remain explicit.

7. Luna medium single on all 240 existing calibration development calls, with frozen selection120/validation120 and six prompt packages/sensitivity conditions. Neither new contrastive/evidence-first package passed selection eligibility. Original fixed-eight examples remain the development reference, with secondary-field tradeoffs. Nine evidence-first failures are retained. No new test inference/scoring or human labels; total recorded cost USD3.9526834, shared study time47.66 minutes. English README/figure and verifiable compressed evidence are published separately from submission drafts.

The earlier full-codebook coder used eight retrieved fitting examples per request; Versions 1-4 bounded passes omit those demonstrations. Versions 5-6 attach the exact same fixed eight full fitting transcripts with category/consent labels, while retaining locked base fields. No target/test labels or finalized human answers entered prompts. The README/methods distinguish this scope from an end-to-end zero-shot or few-shot ablation claim.

The test split had already been inspected, so every later test comparison is exploratory. New codebooks, campaigns, languages, collection settings and future periods require separate labeled validation. Review routing and machine runtime do not establish net measured human savings.

English result publications preserve source transcripts, frozen IDs, original human labels and prior prediction artifacts. The API key files remain local/ignored and are read per authenticated transmission. Publication goes only to the personal feature branch and PR, not directly to main. Report drafts and private handoff notes are excluded.

Remaining submission work is to reconcile these results into final course materials as needed. Members confirm their own contribution statements and personally supply integrity details/signatures. A future confirmatory claim requires independently locked new data.
