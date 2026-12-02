# Codebook-guided scam-call transcript coding

CSE 598/494 Forensics Computing project, Tech Girls. Updated December 2, 2026.

This project converts CallTrap transcripts into codebook-defined, evidence-linked annotations for researchers and human reviewers. The adopted single-agent pipeline uses reviewed conventions and qualification gap filling. The multi-agent extension tests whether source-grounded specialists and a judge improve the same bounded task.

## Data and completed human study

- Frozen release: 2,429 distinct calls, including 1,941 coded calls; existing development/test split 1,358/583. Splits and source labels are preserved.
- Independent A/B qualification study: 37/50 agreements (74%), Cohen's kappa 0.490, 95% interval [0.254, 0.698]. C adjudicated all 13 disagreements; 50 final labels are complete.
- The 32 development policy cases are resolved. Keypad continuation is `interaction_bot` under the selected reviewer convention.
- The adopted qualification gap-filling version scores 42/50 (84%) against the finalized human outcomes. The earlier reviewed-only version scored 74%; these are different pipeline versions.
- The existing test set was inspected in earlier iterations. All later comparisons on it are exploratory, not a fresh confirmatory holdout.

## Version 1: GPT-4.1 single agent, MAS and voting

**Completed:** architecture selection on 80 reused development calls, followed by the frozen comparison on all 583 existing test calls. All roles use `gpt4_1`, temperature 0.3; no reasoning-effort setting is sent. The three-agent MAS uses a context specialist, dialogue-sequence specialist and evidence judge. A fresh single pass and three-proposal vote control separate architecture effects from simply making more model calls.

| Measure | Adopted gap filling | Fresh single | Vote 3 | MAS judge |
|---|---:|---:|---:|---:|
| Category kappa | 0.527 | 0.577 | 0.591 | 0.584 |
| Topic kappa | 0.750 | 0.772 | 0.762 | 0.772 |
| Consent kappa | 0.396 | 0.388 | 0.335 | 0.388 |
| Transfer-intent kappa | 0.837 | 0.880 | 0.880 | 0.883 |
| Transfer-success kappa | 0.061 | 0.267 | 0.275 | 0.255 |
| Name-disclosure kappa | 0.472 | 0.528 | 0.532 | 0.546 |
| Qualification-question set F1 | 0.633 | 0.613 | 0.620 | 0.628 |
| Human qualification accuracy (50 calls) | 84% | 82% | 82% | 82% |

MAS improves selected fields over the historical adopted output, but most gains are already present in the fresh single control. The new arms score 82% on human qualification versus adopted 84%, with uncertainty compatible with no difference. No wholesale pipeline replacement is adopted. Turn labels and several call-level fields are locked by design; this is a targeted MAS adaptation.

![GPT-4.1 architecture comparison on 80 reused development calls](deliverables/MAS_DEVELOPMENT_COMPARISON_2026-11-30.png)

![GPT-4.1 comparison on the existing exploratory test split](deliverables/MAS_TEST_COMPARISON_2026-12-01.png)

Actual unique study costs: development **USD 11.148802**, test **USD 36.504598**, total extension including probes **USD 47.987828**. Shared-stage logical arm costs must not be summed. Technical stage failures and merge fallbacks remain visible and in the requested denominators.

Read the [complete English findings](deliverables/MAS_RESULTS_2026-12-01.md), [exact results/paired intervals](deliverables/MAS_COMPARISON_2026-12-01.json), [field CSV](deliverables/MAS_FIELD_RESULTS_2026-12-01.csv), [subgroups](deliverables/MAS_SUBGROUP_RESULTS_2026-12-01.csv), [cost CSV](deliverables/MAS_USAGE_2026-12-01.csv), and [frozen design/prediction bundle](deliverables/mas_gpt41_v1/).

## Version 2: GPT-6 Luna medium versus high

**Completed:** the same frozen 30 development calls under `openai/gpt6_luna` medium and high reasoning, each with single, MAS and three-vote arms. The model, role prompts, schema, merge/repair contract and maximum output bound are matched; only `reasoning.effort` changes. ASU returned the requested effort in both conditions. Temperature is omitted because it is unsupported for this ASU model. MAS still has three agents, all using the same effort within a condition.

| Measure | Reference calls | Single medium/high | MAS medium/high | Vote 3 medium/high |
|---|---:|---:|---:|---:|
| Category kappa | 30 | 0.634 / 0.634 | 0.634 / 0.634 | 0.634 / 0.634 |
| Topic kappa | 30 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| Consent kappa | 30 | 0.129 / 0.112 | 0.129 / 0.112 | 0.112 / 0.112 |
| Transfer-intent kappa | 30 | 0.933 / 0.933 | 0.933 / 0.933 | 0.933 / 0.933 |
| Transfer-success kappa | 13 | 0.435 / 0.683 | 0.683 / 0.552 | 0.435 / 0.683 |
| Name-disclosure kappa | 30 | 0.714 / 0.714 | 0.714 / 0.839 | 0.714 / 0.714 |
| Qualification-question set F1 | 30 | 0.701 / 0.707 | 0.672 / 0.701 | 0.738 / 0.719 |

**High is not consistently better.** Single and vote transfer-success agreement rises, while MAS transfer-success agreement falls and MAS name disclosure improves. All reported high-minus-medium 95% paired whole-call intervals include zero; this small pilot does not establish general superiority. Only 13 calls have annotated transfer-success references. Duration coverage modestly oversamples longer calls. No Luna test run or human qualification-outcome accuracy is reported.

![GPT-6 Luna medium/high comparison on 30 development calls](deliverables/LUNA_DEV30_MEDIUM_HIGH_2026-12-01.png)

| Actual shared study usage | Medium | High |
|---|---:|---:|
| Unique model responses | 121 | 120 |
| Input tokens | 676,363 | 669,105 |
| Output tokens, including thinking | 126,214 | 196,309 |
| Native reported thinking tokens | 101,728 | 171,789 |
| Recorded USD | 0.2614866 | 0.3301300 |
| Mean provider seconds per response | 7.81 | 11.71 |

The two interleaved conditions together took **9 minutes 22 seconds**, including admission/queue time and excluding implementation, configuration probes and offline analysis. Study requests cost **USD 0.5916166**; two small effort-verification probes add USD 0.000081, for **USD 0.5916976 total new recorded cost**. High costs 26.25% more and has about 50% longer mean provider response time. Separate end-to-end medium/high wall times were not measured because conditions and shared stages are interleaved.

Concurrency adapted from 2 to a cap of 8 (observed peak 7 in flight). Recorded provider TPM peaked at **307,380 / 750,000 (40.98%)**, with no HTTP/rate-limit errors. Conservative admission reservations stayed below the 85% target; the margin accounts for estimation/windows, not other tasks. One medium contract repair and no high repairs were needed; all 240 logical stages completed. Shared logical arm costs must not be summed as the actual study charge.

The efficient reference remains medium; these results do not justify replacing all roles with high. This is a matched reasoning-effort comparison within Luna, not an apples-to-apples GPT-4.1 versus Luna benchmark: Version 1 uses a different sample size and model-specific transport/settings.

Read the [English findings](deliverables/LUNA_DEV30_FINDINGS_2026-12-01.txt), [complete result JSON](deliverables/LUNA_DEV30_MEDIUM_HIGH_2026-12-01.json), [all field results and intervals](deliverables/LUNA_DEV30_FIELD_RESULTS_2026-12-01.csv), [logical arm cost/latency CSV](deliverables/LUNA_DEV30_COST_LATENCY_2026-12-01.csv), and [frozen sample/design/prediction bundle](deliverables/luna_dev30_v2/).

## Version 3: GPT-6 Sol on the matched development sample

Completed `openai/gpt6_sol` at medium/high reasoning on the **same frozen 30 development calls** as Luna, with identical single, MAS and three-vote controls. The model identifier is the only intended model-setting difference at a fixed effort; judge inputs and repair feedback can differ because they derive from proposals produced by each model. This development pilot did not run Sol test; the later medium-only test is reported in Version 4.

| Measure | Reference calls | Single medium/high | MAS medium/high | Vote3 medium/high |
|---|---:|---:|---:|---:|
| Category kappa | 30 | 0.634 / 0.366 | 0.634 / 0.366 | 1.000 / 0.839 |
| Topic kappa | 30 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| Consent kappa | 30 | 0.149 / 0.098 | 0.112 / 0.098 | 0.149 / 0.098 |
| Transfer intent kappa | 30 | 0.933 / 0.933 | 0.933 / 0.933 | 0.933 / 0.933 |
| Transfer success kappa | 13 | 0.683 / 0.683 | 0.683 / 0.683 | 0.683 / 0.683 |
| Name disclosure kappa | 30 | 0.714 / 0.839 | 0.714 / 0.839 | 0.714 / 0.714 |
| Qualification-question set F1 | 30 | 0.703 / 0.672 | 0.696 / 0.667 | 0.712 / 0.661 |

**Interpretation:** Sol does not establish an overall improvement over Luna. All 42 Sol-minus-Luna paired intervals include zero. Sol medium voting correctly labels category on 30/30 calls, but the sample has only 26 telemarketing and four vishing_gov calls; its question F1 is 0.712 versus Luna medium voting 0.738. Sol high reduces question F1 and category agreement relative to Sol medium in every arm. Total Sol cost is about **7.22 times** the Luna pilot. Keep Luna medium as the efficient reference; Sol medium voting remains a field-specific candidate, not a validated replacement.

![GPT-6 Sol versus Luna on the same development calls](deliverables/SOL_VS_LUNA_DEV30_2026-12-01.png)

Actual new Sol cost including configuration probes: **USD 4.273146**; shared medium/high inference/admission wall time **373.6 seconds**. Peak recorded provider TPM: **340,234 / 750,000**; HTTP errors: **0**. Shared arm costs must not be summed. Models ran in separate service windows; latency is descriptive.

Read the [English findings](deliverables/SOL_DEV30_FINDINGS_2026-12-01.txt), [Sol field scores/intervals](deliverables/SOL_DEV30_FIELD_RESULTS_2026-12-01.csv), [Sol cost/latency](deliverables/SOL_DEV30_COST_LATENCY_2026-12-01.csv), [matched Sol-minus-Luna contrasts](deliverables/SOL_VS_LUNA_DEV30_2026-12-01.csv), [full Sol JSON](deliverables/SOL_DEV30_MEDIUM_HIGH_2026-12-01.json), [Sol-only chart](deliverables/SOL_DEV30_MEDIUM_HIGH_2026-12-01.png), and [sample/design/predictions](deliverables/sol_dev30_v3/). Results remain exploratory: 30 reused development calls, only 13 annotated transfer-success references, and unadjusted paired whole-call intervals. No qualification-outcome human accuracy is available on this sample.

Verify Sol predictions and matched point results offline with `python3 tools/verify_sol_dev30.py`. Regenerate the English figures with `python3 tools/plot_sol_effort_dev30.py` and `python3 tools/plot_sol_luna_dev30.py` (Matplotlib/NumPy required).

## Version 4: medium-only comparison on all 583 existing test calls

**Completed:** Luna and Sol at medium reasoning, each with single, three-agent MAS and three-vote controls. Both models use the same frozen 583 test calls and the same bounded development prompt/schema/merge/repair contract. High is not rerun. The test was inspected in earlier project work; all comparisons are **exploratory**, not a fresh confirmatory holdout.

| System | Category kappa | Topic kappa | Consent kappa | Transfer-intent kappa | Transfer-success kappa | Name-disclosure kappa | Question-set F1 | Human outcome accuracy (50) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Adopted gap filling | 0.527 | 0.750 | 0.396 | 0.837 | 0.061 | 0.472 | 0.633 | 84% |
| GPT-4.1 single | 0.577 | 0.772 | 0.388 | 0.880 | 0.267 | 0.528 | 0.613 | 82% |
| GPT-4.1 MAS | 0.584 | 0.772 | 0.388 | 0.883 | 0.255 | 0.546 | 0.628 | 82% |
| GPT-4.1 vote 3 | 0.591 | 0.762 | 0.335 | 0.880 | 0.275 | 0.532 | 0.620 | 82% |
| Luna medium single | 0.426 | 0.788 | 0.174 | 0.887 | 0.411 | 0.769 | 0.685 | 98% |
| Luna medium MAS | 0.467 | 0.798 | 0.158 | 0.891 | 0.432 | 0.763 | 0.684 | 96% |
| Luna medium vote 3 | 0.530 | 0.796 | 0.177 | 0.894 | 0.401 | 0.781 | 0.678 | 98% |
| Sol medium single | 0.338 | 0.824 | 0.155 | 0.868 | 0.471 | 0.787 | 0.676 | 92% |
| Sol medium MAS | 0.390 | 0.819 | 0.158 | 0.868 | 0.402 | 0.769 | 0.673 | 92% |
| Sol medium vote 3 | 0.557 | 0.822 | 0.161 | 0.872 | 0.471 | 0.787 | 0.676 | 92% |

Kappa, question-set F1 and human outcome accuracy have different meanings/references. Missing release labels follow the original scorer; transfer-success reference counts are in the field CSV. Human accuracy uses the same 50 finalized A/B/C labels and counts abstentions as errors. Locked turn labels and excluded call fields inherit the adopted base and are not new model improvements. Historical GPT-4.1 differs in endpoint/temperature and technical failure rates.

**Key findings:** Luna single and vote reach **49/50 (98%)** human outcome accuracy versus adopted **42/50 (84%)**; Luna MAS reaches 48/50, and every Sol arm reaches 46/50. Luna single minus adopted is +14 percentage points, paired 95% interval [+6, +24]. The sole mismatch-class reference is missed by every system, so 98% does not establish minority-class reliability. Luna single improves question F1, transfer-success and name-disclosure agreement, while category and consent regress. MAS does not provide a consistent gain over its single/vote controls; Sol costs about **7.65 times** Luna for the unique shared study. No wholesale pipeline replacement or post-test per-field combination is adopted.

![Medium test model and architecture comparison](deliverables/MEDIUM_TEST_COMPARISON_2026-12-01.png)

| Actual new shared study usage | Luna medium | Sol medium |
|---|---:|---:|
| Unique returned responses | 2356 | 2335 |
| Input tokens | 12428695 | 12307901 |
| Output tokens, including thinking | 2219185 | 1139147 |
| Native thinking tokens | 1751760 | 667072 |
| Failed logical stages | 0 | 0 |
| Contract repairs | 24 | 3 |
| Recorded study USD | 4.704924 | 36.007272 |
| Mean provider seconds/response | 6.21 | 4.55 |

Total new recorded expense including the quota probe: **USD 40.712401**. Shared interleaved inference/admission wall time: **6094.4 seconds**; this excludes setup/probe/offline analysis and is not independent-arm or human time. Peak recorded provider usage: **348,282 / 750,000 TPM**. HTTP errors: **0**. Logical arm charges overlap and must not be summed.

![Medium test compute costs and processing time](deliverables/MEDIUM_TEST_COST_LATENCY_2026-12-01.png)

Read the [English findings](deliverables/MEDIUM_TEST_FINDINGS_2026-12-01.txt), [complete result JSON](deliverables/MEDIUM_TEST_RESULTS_2026-12-01.json), [all field scores](deliverables/MEDIUM_TEST_FIELD_RESULTS_2026-12-01.csv), [all paired contrasts](deliverables/MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv), [human qualification results](deliverables/MEDIUM_TEST_HUMAN_QUALIFICATION_2026-12-01.csv), [class confusion counts](deliverables/MEDIUM_TEST_HUMAN_CONFUSION_2026-12-01.csv), [subgroups](deliverables/MEDIUM_TEST_SUBGROUP_RESULTS_2026-12-01.csv), [logical costs/latencies](deliverables/MEDIUM_TEST_COST_LATENCY_2026-12-01.csv), and [frozen design/prediction bundle](deliverables/medium_test_v4/). The analysis reports all prespecified outcomes with paired whole-call bootstrap intervals; unadjusted field comparisons do not establish universal superiority or support post-test prompt tuning.

## Version 5: matched few-shot development comparison

Luna medium was compared on the same **80 existing development calls**, with a fresh no-example control and **one fixed bank of eight full fitting transcripts**. The same category/consent labels and example order were attached to every single, specialist, independent voter and judge request. Labels come from existing released fitting annotations; no human labels or synthetic teacher answers were added. Fitting, evaluation and test IDs are disjoint. Only the demonstration list differs between the two conditions; model/effort, common explanation, schema and merge/repair policy are matched.

| Architecture | Category kappa, 0 / 8 examples | Consent kappa, 0 / 8 examples | Consent false positives, 0 / 8 examples |
|---|---:|---:|---:|
| single | 0.531 / 0.863 | 0.222 / 0.310 | 16 / 11 |
| MAS | 0.637 / 0.906 | 0.197 / 0.252 | 18 / 14 |
| vote3 | 0.739 / 0.906 | 0.186 / 0.310 | 19 / 11 |

Category improves in all three arms. Its paired kappa interval excludes zero for single and MAS, but not voting. Consent false alarms decrease in all arms, while all three consent-positive calls are retained. Consent remains weak (few-shot yes precision 17.6% to 21.4%); three positives cannot establish stable rare-positive recall. The sample has only 68 telemarketing and 12 government-vishing reference calls. Intervals are exploratory and unadjusted.

New total including the quota probe: **USD 1.517673**; shared inference/admission wall time **1054.9 seconds**. No test inference/scoring was part of Version 5.

![Matched Luna few-shot development comparison](deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.png)

Read the [English findings](deliverables/LUNA_FEWSHOT_DEV80_FINDINGS_2026-12-01.txt), [complete JSON](deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.json), [primary metrics](deliverables/LUNA_FEWSHOT_DEV80_PRIMARY_2026-12-01.csv), [paired comparisons](deliverables/LUNA_FEWSHOT_DEV80_PAIRED_2026-12-01.csv), [class metrics](deliverables/LUNA_FEWSHOT_DEV80_CLASS_METRICS_2026-12-01.csv), [confusion counts](deliverables/LUNA_FEWSHOT_DEV80_CONFUSION_2026-12-01.csv), [logical costs](deliverables/LUNA_FEWSHOT_DEV80_COST_2026-12-01.csv), and [fixed examples/design/predictions](deliverables/luna_fewshot_dev80_v5/).

## Version 6: fixed few-shot test comparison

**Completed:** all **583 existing test calls** with the exact Version 5 eight-example bank, Luna medium and all three architectures. The bank and prompts were frozen before inference, with no test-guided modifications or selective reruns. Historical Version 4 Luna no-example predictions provide the same-call control without repeated inference. Their service window and common example-contract wording differ; this is an **exploratory version comparison**, not a contemporaneous isolated few-shot causal estimate. The test had already been inspected in earlier work.

| Architecture | Category kappa, historical / few-shot | Category accuracy, historical / few-shot | Consent kappa, historical / few-shot | Consent FP, historical / few-shot | Consent FN, historical / few-shot |
|---|---:|---:|---:|---:|---:|
| single | 0.426 / 0.538 | 81.8% / 82.0% | 0.174 / 0.212 | 130 / 102 | 5 / 6 |
| MAS | 0.467 / 0.541 | 82.8% / 82.0% | 0.158 / 0.206 | 141 / 105 | 5 / 6 |
| vote3 | 0.530 / 0.540 | 84.7% / 82.2% | 0.177 / 0.212 | 128 / 102 | 5 / 6 |

**Interpretation:** test gains are smaller and mixed. Category correct counts change from 477 to 478 for single, 483 to 478 for MAS, and 494 to 479 for voting. Balanced accuracy improves (0.524 to 0.678; 0.552 to 0.681; 0.592 to 0.669) as government/company-vishing recall rises, while telemarketing recall declines. Category-kappa paired intervals exclude zero for single/MAS, but not voting. The test has 463 telemarketing, 95 government-vishing and 25 company-vishing references, with no nuisance/others references.

Consent uses **580 annotated references (26 yes, 554 no)**; three missing references are excluded. Every few-shot arm gains one false negative (5 to 6), reducing positive recall from 80.8% to 76.9%, despite fewer false positives. Positive precision remains only 16.0% to 16.4%. All few-shot arms score **48/50 (96%)** on existing human outcomes, versus historical single/MAS/vote 49/50, 48/50, 49/50; all still miss the sole mismatch case. These tradeoffs preclude a blanket improvement claim.

Within few-shot, architecture differences in category kappa are tiny and their paired intervals include zero; human accuracy is identical. Logical charges are single **USD 1.560620**, MAS **USD 4.641909**, vote3 **USD 4.681109**. MAS does not establish an overall advantage over the cheaper single pass. Preserve these fixed-bank results as an exploratory comparison; do not adopt a post-test per-field hybrid or replace the whole pipeline from these results.

| Few-shot architecture | Topic kappa | Transfer-intent kappa | Transfer-success kappa | Name-disclosure kappa | Question-set F1 | Human outcome accuracy (50) |
|---|---:|---:|---:|---:|---:|---:|
| single | 0.808 | 0.883 | 0.426 | 0.740 | 0.670 | 96% |
| MAS | 0.810 | 0.883 | 0.437 | 0.763 | 0.681 | 96% |
| vote3 | 0.808 | 0.891 | 0.449 | 0.752 | 0.683 | 96% |

Every predefined outcome and all requested calls remain in the comparison. Primary class metrics, confusion matrices and balanced accuracy expose majority-class effects; human qualification uses the existing finalized 50-call A/B/C sheet and counts abstentions as errors. It is a different outcome/reference from category and consent. Turn labels and excluded call fields inherit the saved base. Do not infer universal architecture superiority or deploy a post-test per-field combination from this exploratory test.

New total including the quota probe: **USD 6.217608**; shared inference/admission wall time **4622.1 seconds**. Unique returned responses **2375**, contract repairs **43**, failed stages **0**, HTTP errors **0**. Peak provider TPM **424,628 / 750,000**. Logical arm costs share A/B requests and must not be summed as actual experiment expense. Historical control costs are excluded from new expense.

![Fixed few-shot test primary metrics and errors](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.png)

![Fixed few-shot test bounded fields and human outcomes](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_FIELDS.png)

Read the [English findings](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_FINDINGS.txt), [complete JSON](deliverables/LUNA_FEWSHOT_TEST_2026-12-01.json), [primary metrics](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.csv), [all field scores](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_FIELD_RESULTS.csv), [all paired contrasts](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_PAIRED.csv), [per-class metrics](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_CLASS_METRICS.csv), [confusion counts](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_CONFUSION.csv), [human outcomes](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_QUALIFICATION.csv), [human confusion](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_CONFUSION.csv), [logical costs](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_COST.csv), and [fixed design/examples/source snapshot/predictions](deliverables/luna_fewshot_test_v6/).

Offline verification: `python3 tools/verify_luna_fewshot_dev80.py` and `python3 tools/verify_luna_fewshot_test.py`. Regenerate the English figures with `python3 tools/plot_luna_fewshot_dev80.py` and `python3 tools/plot_luna_fewshot_test.py` (Matplotlib/NumPy required).

## Version 7: 240-call development prompt ablation

Completed **Luna medium single** on all 240 existing calibration calls, with no new human labels and **no new test inference or scoring**. A frozen heuristic-script-group split uses 120 calls for selection and 120 for internal validation. These development calls have historical exposure; validation is an internal check, not a pristine external holdout.

| Condition | Category correct / 240 | Category kappa | Category balanced accuracy | Consent FP | Consent FN | Failed stages |
|---|---:|---:|---:|---:|---:|---:|
| No added demonstrations | 206 (85.8%) | 0.538 | 0.603 | 63 | 0 | 0 |
| Original fixed eight calls | 212 (88.3%) | 0.691 | 0.759 | 51 | 0 | 0 |
| Contrastive examples + identity guidance | 202 (84.2%) | 0.432 | 0.616 | 57 | 0 | 0 |
| Evidence-first package | 186 (77.5%) | 0.273 | 0.489 | 68 | 0 | 9 |
| Contrastive, reversed example order | 195 (81.2%) | 0.372 | 0.531 | 57 | 0 | 0 |
| Contrastive, alternative fitting bank | 195 (81.2%) | 0.309 | 0.538 | 57 | 0 | 0 |

**Decision: neither new core package passed the selection-only improvement guard.** The contrastive parent was frozen only for diagnostic stability checks; it is not an adopted improvement. Validation category counts are 103/120 without examples, 105/120 with the original eight, 102/120 contrastive and 93/120 evidence-first. Full-240 results are descriptive after selection. The original-eight overall category-accuracy gain versus no examples is +2.5 percentage points, with an unadjusted paired interval [-1.67, +7.50]; validation balanced accuracy rises by 0.126 [0.055, 0.205].

The new contrastive package reduces government-vishing recall to 10/40 versus 35/40 for the original bank; saved rationales suggest overrestrictive affiliation guidance. Examples and instructions changed together, so this does not isolate an example-selection effect. Evidence-first has eight non-verbatim-quote failures and one missing ambiguity flag, retained as errors/abstentions. Its category result remains worse even if all nine failures were corrected. All conditions detect all **11 consent positives**; there is no demonstrated false-negative improvement, and original-eight positive precision remains only 17.7%. Secondary fields also have tradeoffs; no wholesale pipeline replacement is adopted. One stochastic draw per condition limits causal interpretation of order/bank sensitivity.

![Luna medium single development prompt comparison](deliverables/luna_dev240_2026-12-02/comparison.png)

The six conditions require **1,440 logical stages**, **1,489 responses**, 49 repairs and nine final contract failures. Total recorded cost including the quota probe is **USD 3.9526834**; shared inference/admission/selection time is **47.66 minutes**, excluding implementation, probe and final offline analysis. Peak provider TPM is **367,647 / 750,000**, with zero HTTP errors. These interleaved runs do not provide independent condition wall times or measured human savings.

Read the [English findings](deliverables/luna_dev240_2026-12-02/findings.txt), [complete results](deliverables/luna_dev240_2026-12-02/results.json), [primary and secondary field scores](deliverables/luna_dev240_2026-12-02/field_metrics.csv), [class metrics](deliverables/luna_dev240_2026-12-02/class_metrics.csv), [confusion counts](deliverables/luna_dev240_2026-12-02/confusion.csv), [540 paired metric contrasts](deliverables/luna_dev240_2026-12-02/paired_comparisons.csv), [uncertainty](deliverables/luna_dev240_2026-12-02/uncertainty.csv), [costs](deliverables/luna_dev240_2026-12-02/cost.csv), and [frozen design, split, examples, selection, predictions and inference source snapshot](deliverables/luna_dev240_2026-12-02/evidence/). Verify only this development bundle offline with `python3 tools/verify_luna_dev240.py`; regenerate its figure with `python3 tools/plot_luna_dev240.py` (Matplotlib/NumPy required). Prior test assets remain unchanged.

## Few-shot prompting scope

The earlier full-codebook reviewed coder uses **eight retrieved labeled examples per request**, drawn from **72 fitting snippets in 68 calls**. This is in-context learning, not model fine-tuning. Test cases and finalized human test answers are excluded from the demonstration pool.

Versions 1-4 bounded single/MAS/vote passes do not attach those retrieved turn snippets. Versions 5-6 explicitly attach a separate fixed bank of eight full fitting transcripts with category/consent labels only; Version 5 supplies the matched empty-list control. Locked fields retain the earlier base influence in every version. Judge hypotheses are generated proposals, not labeled demonstrations. This is in-context learning, not weight fine-tuning; neither control is an end-to-end zero-shot system. See [methods](docs/METHODS.md).

## Motivation and scope of generalization

Primary stakeholders are qualitative/security researchers, human coders and adjudicators who need consistent annotations with source-turn evidence. Verified aggregates may assist campaign analysts and telephone-abuse teams. This is a transcript research workflow, not a validated real-time fraud detector or call-blocking service.

The workflow can be adapted to another codebook, but accuracy in a new domain requires separate labeled evaluation. The current honeypot data and call-disjoint split do not establish transfer to human victims, new campaigns, future periods, other languages or audio-only properties. See [methods](docs/METHODS.md) for observability, reference-label and sampling limits.

## Offline verification and figures

The coding/scoring pipeline uses Python standard-library modules. Run from the repository root:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 tools/verify_published_experiments.py --version all
python3 tools/verify_sol_dev30.py
python3 tools/verify_medium_test.py
```

Figure generation additionally requires `matplotlib` and `numpy`; it reads committed summaries and makes no API requests:

```bash
python3 tools/plot_mas_development.py
python3 tools/plot_mas_results.py
python3 tools/plot_luna_effort_dev30.py
python3 tools/plot_sol_effort_dev30.py
python3 tools/plot_sol_luna_dev30.py
python3 tools/plot_medium_test.py
```

The [runbook](docs/RUNBOOK.md) explains local checkpoint reconstruction and separates offline scoring from paid inference. The original telephony implementation is not this coding runner.

## Credentials and publication

`create-ai_api-key.text` and `create-ai_api-key_mas.text` are local, ignored credential files. The designated reader opens the required file immediately before every authenticated transmission, including any allowed retry. Never embed a key in code, export it to an environment variable, print it, copy it into an artifact or commit it. Guarded MAS recovery, Luna and Sol inference use the MAS credential file, shared token/cost admission and circuit stops. Raw HTTP request/response archives remain local.

## Deliverables and remaining human inputs

See the [English deliverable index](deliverables/README.md), [current status](docs/PROJECT_STATUS.md), and [methods](docs/METHODS.md). Earlier report and slide drafts in the repository predate these results and must be reconciled before submission. Member contribution statements and each member's own integrity information/signature still require human confirmation. No measured human-labor savings claim is made from model processing time alone.
