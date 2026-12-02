# Version 1: GPT-4.1 bounded multi-agent comparison

Completed December 1, 2026. This version evaluates architecture; it does not replace the adopted gap-filling pipeline.

## Design and roles

All agents use ASU `gpt4_1`, temperature 0.3. No reasoning-effort parameter is sent. A context specialist and a dialogue-sequence specialist generate proposals; an evidence judge verifies them against the original transcript and codebook and may reject both. The deterministic validator is software, not another agent. A third independent evidence specialist supplies the matched three-vote control. A fresh context-specialist pass is the single-agent control. Identical A/B stages are reused across arms.

The frozen development comparison used 80 reused calls and compared specialist/judge MAS, one-round debate, three-proposal voting, self-refinement, fresh single, and the historical adopted output. Six prespecified categorical kappas selected the judge MAS (mean 0.718) and vote control (0.658) before new test inference. This selection mean is not accuracy. Development alternatives and the selected test architecture are preserved in [the design bundle](mas_gpt41_v1/selection.json).

The selected arms completed all 583 predefined test calls. These calls had already been inspected during earlier project work; every test comparison is exploratory. No new human labels were collected.

## Complete test comparison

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

The categorical rows use unweighted Cohen's kappa; question summaries use pooled set F1. Human accuracy uses the same finalized 50-call qualification subset of test, with abstentions counted as errors. Original release labels are used for the other rows. Missing reference values are excluded under the original scoring contract; 583 is the requested-call denominator, not the annotated denominator for every field.

MAS owns eight bounded call-level fields. All four turn-label sets, execution, greeting, hook existence and organization disclosure remain anchored to the adopted predictions. Transfer failure reason can be cleared only by the declared consistency rule. Preserved fields are not new MAS gains.

![GPT-4.1 architecture selection on reused development calls](MAS_DEVELOPMENT_COMPARISON_2026-11-30.png)

![GPT-4.1 selected architectures on the existing exploratory test split](MAS_TEST_COMPARISON_2026-12-01.png)

## Interpretation and uncertainty

MAS versus adopted improves category kappa by 0.057 (95% paired whole-call bootstrap interval [0.003, 0.111]), transfer intent by 0.047 [0.021, 0.076], and transfer success by 0.194 [0.130, 0.267]. Transfer success still trails the rule baseline's 0.323. Most of the gains are already present in the fresh single-agent control. MAS versus single improves question-set F1 by 0.015 [0.002, 0.031], while transfer-success kappa changes by -0.012 [-0.072, 0.056]. These are exploratory field comparisons without multiplicity adjustment.

All three new arms obtain 41/50 (82%) human qualification accuracy versus adopted 42/50 (84%); MAS-minus-adopted is -2 percentage points, interval [-8, +4]. MAS coverage is 45/50 (90%), with answered-only accuracy 41/45 (91.1%). Conditional accuracy does not replace the full-denominator result or establish superiority to human coders. The mismatch class has only one human reference example.

At least one review flag remains on 577/583 MAS and fresh-single outputs versus adopted 579/583. This measures routing, not actual human time or proof that unflagged outputs are correct.

## Actual recorded compute cost and failures

| Bounded test arm | Logical requests per call | Recorded USD |
|---|---:|---:|
| Fresh single | 1 | 8.922850 |
| Three-vote control | 3 | 27.471072 |
| Specialists plus judge | 3 | 27.137608 |

These are incremental bounded-pass costs on saved adopted predictions, including returned validation attempts. They exclude historical base-pipeline generation. Shared stages must not be double counted: actual unique test-study cost is **USD 36.504598**, final development USD 11.148802, initial engineering probe USD 0.334362, and one quota probe USD 0.000066. Total recorded extension cost is **USD 47.987828** across projects. Returned usage is not a provider invoice; failed requests with no usage envelope may be unaccounted for. Three duplicate transport-cache envelopes (USD 0.063432) were excluded without changing scores.

The completed test retains 326 failed logical stages after the fixed validation/repair policy. MAS has 54 whole-record merge fallbacks; single has 77. Voting has zero whole-record failures because it can retain baseline fields, despite 272 failed logical stages. These are technical/contract counts, not semantic error counts or proof of three valid votes per call. No failed calls were dropped from the requested denominator.

The service interruption and recovery make a clean independent wall-time comparison unavailable. Summed stage seconds are not end-to-end runtime. Recovery preserved prior checkpoints, changed only project routing, and stopped on upstream/limit failures. The protected 2,837 files and source/ownership checks passed; recovery peak returned TPM was 154,432 of 750,000.

## Motivation, stakeholders and generalizability

The system assists researchers and human coders who need inspectable, codebook-consistent first-pass annotations. Campaign analysts and telephone-abuse teams could use verified aggregate findings downstream; this is not an evaluated real-time blocking system. The reusable workflow is source preservation, evidence-linked output, validation and review. Predictive transfer to new campaigns, time periods, languages, human victims or collection platforms is not established. CallTrap is an LLM telephone honeypot; text omits audio and some handoff evidence. Call-disjoint splits may still share scripts and collection dates.

The research rationale compares debate, voting, layered aggregation and self-correction using primary conference papers: [Du et al., ICML 2024](https://proceedings.mlr.press/v235/du24e.html), [Smit et al., ICML 2024](https://proceedings.mlr.press/v235/smit24a.html), [layered proposals and aggregation, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/5434be94e82c54327bb9dcaf7fca52b6-Abstract-Conference.html), and [self-correction limitations, ICLR 2024](https://openreview.net/forum?id=IkmD3fKBPQ). The implemented bounded architecture is an adaptation, not an exact replication of every paper.

## Published evidence and reproduction

- [Full results and paired contrasts](MAS_COMPARISON_2026-12-01.json), [field CSV](MAS_FIELD_RESULTS_2026-12-01.csv), [subgroups](MAS_SUBGROUP_RESULTS_2026-12-01.csv), and [logical-arm usage](MAS_USAGE_2026-12-01.csv).
- [Frozen design, selection, compressed predictions and audits](mas_gpt41_v1/). Raw model HTTP envelopes remain local.
- [Runbook](../docs/RUNBOOK.md) and [methods](../docs/METHODS.md).

Verify published predictions and scores without API access:

```bash
python3 tools/verify_published_experiments.py --version gpt41
```

The earlier execution-status and budget-planning files are historical local notes, not the completion authority. The files linked here describe the completed version.
