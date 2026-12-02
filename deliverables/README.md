# English result deliverables

Updated December 1, 2026. Source transcripts, human inputs and frozen splits remain unchanged.

## Version 1: GPT-4.1 architecture comparison

- [English findings and interpretation](MAS_RESULTS_2026-12-01.md).
- [Exact comparison JSON](MAS_COMPARISON_2026-12-01.json), [field results](MAS_FIELD_RESULTS_2026-12-01.csv), [subgroups](MAS_SUBGROUP_RESULTS_2026-12-01.csv), [logical arm usage](MAS_USAGE_2026-12-01.csv).
- [Development chart](MAS_DEVELOPMENT_COMPARISON_2026-11-30.png) and [exploratory test chart](MAS_TEST_COMPARISON_2026-12-01.png).
- [Frozen design, selection, compressed predictions and audits](mas_gpt41_v1/).

All 80 reused development calls and 583 selected test calls are complete. Test remains exploratory. Shared logical arm costs cannot be summed as actual spend. Technical failures are retained.

## Version 2: GPT-6 Luna medium/high development pilot

- [English findings](LUNA_DEV30_FINDINGS_2026-12-01.txt), [exact results/usage/audit](LUNA_DEV30_MEDIUM_HIGH_2026-12-01.json).
- [Field scores and paired intervals](LUNA_DEV30_FIELD_RESULTS_2026-12-01.csv), [logical-arm cost and latency](LUNA_DEV30_COST_LATENCY_2026-12-01.csv).
- [Development comparison chart](LUNA_DEV30_MEDIUM_HIGH_2026-12-01.png) and [frozen 30-call sample/design/compressed predictions](luna_dev30_v2/).

The same 30 development calls were used for both efforts and all three arms. High has mixed effects; paired intervals include zero. Actual total new recorded charge including probes is USD 0.5916976; interleaved study time is 9 minutes 22 seconds. No Luna test inference or human-outcome test scoring was performed. Do not compare these point estimates directly with Version 1's 583-call test scores as a model benchmark. Older Luna budget forecasts remain local historical estimates and are superseded by the observed pilot for this scope.

## Version 3: matched GPT-6 Sol development pilot

- [English Sol findings](SOL_DEV30_FINDINGS_2026-12-01.txt), [full Sol JSON](SOL_DEV30_MEDIUM_HIGH_2026-12-01.json), [field results](SOL_DEV30_FIELD_RESULTS_2026-12-01.csv) and [usage](SOL_DEV30_COST_LATENCY_2026-12-01.csv).
- [Matched Sol-versus-Luna CSV](SOL_VS_LUNA_DEV30_2026-12-01.csv), [JSON](SOL_VS_LUNA_DEV30_2026-12-01.json), [comparison figure](SOL_VS_LUNA_DEV30_2026-12-01.png), and [Sol-only figure](SOL_DEV30_MEDIUM_HIGH_2026-12-01.png).
- [Frozen sample/design and compressed predictions](sol_dev30_v3/).

The same 30 development calls support all matched efforts/arms. Existing Luna outputs are reused without rerunning; no Sol test inference or human-outcome test scoring is included. See paired intervals and field reference counts before interpreting differences. Shared logical-arm cost rows must not be summed as actual spend.

## Version 4: full medium-only exploratory test comparison

- [English findings](MEDIUM_TEST_FINDINGS_2026-12-01.txt), [complete result JSON](MEDIUM_TEST_RESULTS_2026-12-01.json).
- [Field scores and intervals](MEDIUM_TEST_FIELD_RESULTS_2026-12-01.csv), [all paired contrasts](MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv), [human outcomes](MEDIUM_TEST_HUMAN_QUALIFICATION_2026-12-01.csv), [class confusion counts](MEDIUM_TEST_HUMAN_CONFUSION_2026-12-01.csv), [subgroups](MEDIUM_TEST_SUBGROUP_RESULTS_2026-12-01.csv), [logical costs/latencies](MEDIUM_TEST_COST_LATENCY_2026-12-01.csv).
- [Comparison chart](MEDIUM_TEST_COMPARISON_2026-12-01.png), [compute chart](MEDIUM_TEST_COST_LATENCY_2026-12-01.png), [frozen design, analysis plan and compressed predictions](medium_test_v4/).

Both Luna and Sol use medium on the same 583 existing test calls, with single/MAS/vote arms. Earlier test inspection makes these results exploratory. The same 50 finalized human outcomes score every arm; they were not examples. Shared logical costs overlap; use actual unique study totals. Earlier development-only findings remain historical versioned records. Run `python3 tools/verify_medium_test.py` without API credentials to verify the published evidence.

## Submission drafts

Older report and slide drafts are historical and have not been silently replaced with the new experiment findings. Report drafts, presentation revisions, private handoff notes and API credentials are outside this result publication. Reconcile findings into the final submission and have members confirm contributions and personally complete integrity details/signatures.
