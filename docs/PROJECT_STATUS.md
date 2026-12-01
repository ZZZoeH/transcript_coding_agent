# Project status: December 1, 2026

## Completed

The adopted reviewed single-agent pipeline, qualification gap filling, independent A/B coding, C adjudication and all 32 policy decisions are complete. The finalized qualification sample has 50 human labels; adopted accuracy is 42/50 (84%). A/B pre-adjudication kappa remains 0.490; it is not a post-adjudication statistic.

Version 1 adds bounded GPT-4.1 architecture comparisons: five new development architectures plus the saved adopted baseline on 80 reused calls, frozen selection, and fresh single/vote/judge-MAS test outputs for all 583 requested calls. Existing test was inspected previously and remains exploratory. MAS does not replace the adopted pipeline: human outcome accuracy is 41/50 for all three new arms, and most field gains over adopted also occur in the fresh single control.

The public findings, charts, compressed predictions and exact paired contrasts are indexed in [the README](../README.md). Raw requests, provider envelopes and checkpoint histories remain local. The historical interruption note is superseded by completed-run summaries and audits. Recovery retained prior checkpoints and deduplicated replayed response costs.

Version 2 completes a matched GPT-6 Luna medium/high pilot on the same 30 development calls, with single, MAS and vote controls. All stages completed, with one medium repair and no rate-limit errors. Total new recorded cost is USD 0.5916976 including two probes; shared inference/admission wall time is 561.95 seconds. High is more expensive/slower with mixed field changes, and paired high-minus-medium intervals include zero. Medium remains the efficient reference. No Luna test run has occurred; no direct cross-model superiority claim is supported by these different sample scopes.

Both versions are published as separate commits and pushes on the personal feature branch; main is not directly updated. English READMEs link findings, charts, exact CSV/JSON scores and portable prediction bundles. The final publication passes 106 offline tests in a clean checkout, and the offline verifier recalculates committed point estimates without invoking the API.

## Remaining work

Reconcile the new findings into the final report, poster and presentation as needed. Members must verify contribution statements and personally complete their integrity information/signatures. Claims about human effort require a defined review process and measured human work; model wall time alone does not establish net saved labor.

Future model comparisons need separate output paths, paired development inputs and explicit architecture/settings records. Do not overwrite source gold, frozen splits, original human labels or historical predictions. Previously inspected test comparisons cannot become confirmatory merely by renaming a run.
