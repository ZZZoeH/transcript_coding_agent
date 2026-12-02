# English result deliverables

Updated December 2, 2026. Source transcripts, human inputs and frozen splits remain unchanged.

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

## Versions 5-6: fixed Luna medium few-shot bank

- Development: [English findings](LUNA_FEWSHOT_DEV80_FINDINGS_2026-12-01.txt), [complete JSON](LUNA_FEWSHOT_DEV80_2026-12-01.json), [primary scores](LUNA_FEWSHOT_DEV80_PRIMARY_2026-12-01.csv), [paired intervals](LUNA_FEWSHOT_DEV80_PAIRED_2026-12-01.csv), [class metrics](LUNA_FEWSHOT_DEV80_CLASS_METRICS_2026-12-01.csv), [confusion](LUNA_FEWSHOT_DEV80_CONFUSION_2026-12-01.csv), [costs](LUNA_FEWSHOT_DEV80_COST_2026-12-01.csv), [figure](LUNA_FEWSHOT_DEV80_2026-12-01.png), [examples/design/predictions](luna_fewshot_dev80_v5/).
- Existing test: [English findings](LUNA_FEWSHOT_TEST_2026-12-01_FINDINGS.txt), [complete JSON](LUNA_FEWSHOT_TEST_2026-12-01.json), [primary scores](LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.csv), [all field scores](LUNA_FEWSHOT_TEST_2026-12-01_FIELD_RESULTS.csv), [paired contrasts](LUNA_FEWSHOT_TEST_2026-12-01_PAIRED.csv), [class metrics](LUNA_FEWSHOT_TEST_2026-12-01_CLASS_METRICS.csv), [confusion](LUNA_FEWSHOT_TEST_2026-12-01_CONFUSION.csv), [human outcomes](LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_QUALIFICATION.csv), [human confusion](LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_CONFUSION.csv), [costs](LUNA_FEWSHOT_TEST_2026-12-01_COST.csv), [primary chart](LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.png), [all-field chart](LUNA_FEWSHOT_TEST_2026-12-01_FIELDS.png), [frozen design/source/examples/predictions](luna_fewshot_test_v6/).

The exact eight fitting examples are shared by all roles/targets. Development uses fresh matched empty/eight-example conditions on 80 calls. Test uses the same fixed bank on all 583 existing calls and saved Version 4 historical controls; it is an exploratory version contrast with a service-window/common-wording difference. No new human labels or post-test prompt tuning. Offline verification: `python3 tools/verify_luna_fewshot_dev80.py` and `python3 tools/verify_luna_fewshot_test.py`.

## Version 7: development-only prompt ablation on 240 calls

- [English findings](luna_dev240_2026-12-02/findings.txt), [exact results](luna_dev240_2026-12-02/results.json), [field scores](luna_dev240_2026-12-02/field_metrics.csv), [class metrics](luna_dev240_2026-12-02/class_metrics.csv), [confusion](luna_dev240_2026-12-02/confusion.csv), [paired contrasts](luna_dev240_2026-12-02/paired_comparisons.csv), [uncertainty](luna_dev240_2026-12-02/uncertainty.csv) and [cost](luna_dev240_2026-12-02/cost.csv).
- [English comparison figure](luna_dev240_2026-12-02/comparison.png) and [frozen design, split, fitting examples, selection, compressed predictions and inference source](luna_dev240_2026-12-02/evidence/).

Luna medium single, six conditions, selection120/validation120; prior development exposure remains explicit. Neither new package passed the selection guard; original eight examples retain the strongest primary point estimates. All 11 consent positives are detected, so no false-negative improvement is demonstrated. Nine evidence-first failures remain errors. No test inference/scoring or new human labels. Offline verification: `python3 tools/verify_luna_dev240.py`. The original completed analysis source is preserved byte-for-byte.

## Submission drafts

Older report and slide drafts are historical and have not been silently replaced with the new experiment findings. Report drafts, presentation revisions, private handoff notes and API credentials are outside this result publication. Reconcile findings into the final submission and have members confirm contributions and personally complete integrity details/signatures.
