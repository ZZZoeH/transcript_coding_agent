# Codebook-guided scam-call transcript coding

CSE 598/494 Forensics Computing project, Tech Girls. Updated December 1, 2026.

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

## Motivation and scope of generalization

Primary stakeholders are qualitative/security researchers, human coders and adjudicators who need consistent annotations with source-turn evidence. Verified aggregates may assist campaign analysts and telephone-abuse teams. This is a transcript research workflow, not a validated real-time fraud detector or call-blocking service.

The workflow can be adapted to another codebook, but accuracy in a new domain requires separate labeled evaluation. The current honeypot data and call-disjoint split do not establish transfer to human victims, new campaigns, future periods, other languages or audio-only properties. See [methods](docs/METHODS.md) for observability, reference-label and sampling limits.

## Offline verification and figures

The coding/scoring pipeline uses Python standard-library modules. Run from the repository root:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 tools/verify_published_experiments.py --version gpt41
```

Figure generation additionally requires `matplotlib` and `numpy`; it reads committed summaries and makes no API requests:

```bash
python3 tools/plot_mas_development.py
python3 tools/plot_mas_results.py
```

The [runbook](docs/RUNBOOK.md) explains local checkpoint reconstruction and separates offline scoring from paid inference. The original telephony implementation is not this coding runner.

## Credentials and publication

`create-ai_api-key.text` and `create-ai_api-key_mas.text` are local, ignored credential files. The designated reader opens the required file immediately before every authenticated transmission, including any allowed retry. Never embed a key in code, export it to an environment variable, print it, copy it into an artifact or commit it. Guarded MAS recovery uses the MAS credential file, shared token/cost admission and circuit stops. Raw HTTP request/response archives remain local.

## Deliverables and remaining human inputs

See the [English deliverable index](deliverables/README.md), [current status](docs/PROJECT_STATUS.md), and [methods](docs/METHODS.md). Earlier report and slide drafts in the repository predate these results and must be reconciled before submission. Member contribution statements and each member's own integrity information/signature still require human confirmation. No measured human-labor savings claim is made from model processing time alone.
