# Offline reproduction and guarded inference

Run from the repository root with Python 3.10+. Preserve source transcripts, frozen splits, human sheets and historical output directories.

## Verify published evidence without API calls

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 tools/verify_published_experiments.py --version all
```

The versioned publication bundle includes compressed saved predictions, design/selection, checksums and audits. The verifier reads these bundles and the existing source data, checks ID coverage and hashes, and recalculates published point scores. It never invokes a live transport or reads an API key. Raw provider responses and complete checkpoint histories remain local, so reproducing billing/provenance from raw HTTP evidence requires that private archive. Their saved audits are published for review.

Historical base predictions are already committed as `.json.gz` under `runs/agent/refined_v2_20261126/`. New tests can read those compressed fixtures directly; decompression is unnecessary for the public verifier.

## Regenerate charts from committed summaries

Install Matplotlib and NumPy in an isolated environment if needed. These plotting commands make no network requests:

```bash
python3 tools/plot_mas_development.py
python3 tools/plot_mas_results.py
python3 tools/plot_luna_effort_dev30.py
```

## Original local experiment archive

GPT-4.1 local checkpoints live at `runs/agent/mas_20261130_v2/`. Its frozen source/input hashes are authoritative; do not edit manifests to force resume. `tools/run_mas_study.py` has separate initialization, run, evaluate and selection commands. It expects the original local checkpoint/base-prediction layout; the compact publication bundle is not a substitute for the full raw archive.

With that existing archive, scoring and accounting can be refreshed offline in this order:

```bash
python3 tools/run_mas_study.py evaluate --partition test
python3 tools/audit_mas_usage.py
python3 tools/summarize_mas_study.py
python3 tools/audit_mas_provenance.py
```

The usage audit removes replayed provider envelopes after a fresh aggregation, without changing scores. These commands are not needed to verify the committed point results. Do not use `run` when the intent is offline reproduction.

## Luna development evidence

`deliverables/luna_dev30_v2/` publishes the frozen 30-call sample, design, completion manifest and six compressed prediction files. Use `--version luna` with the public verifier to check these outputs, reference denominators and point scores, without API access. The public sample only changes the original absolute parent-pool path to a repository-relative path; IDs/input hashes are unchanged and the original sample hash is retained.

The original Luna checkpoint archive is `runs/agent/luna_effort_dev30_20261201/`. `tools/run_luna_effort_dev30.py` is the frozen study runner and `tools/summarize_luna_effort_dev30.py` reads that original archive to reconstruct raw usage, paired comparisons and audits. It expects the original local preflight/bootstrapping layout; do not initialize on top of completed outputs or edit hashes to force a rerun. For a new paid protocol, create a distinct experiment version first.

The Responses guard rereads `create-ai_api-key_mas.text` on each transmission, reserves conservative input plus full output limits, reconciles native ASU telemetry and adapts concurrency from observed usage. A missing/changed quota, native failure, budget constraint or returned reasoning mismatch opens a stop. It uses current available project funds, without arbitrary reserves for unrelated work. The original pilot code remains frozen; publication-only plotting/test/verifier changes do not rewrite its checkpoints.

## Credentials and paid requests

The original pipeline uses ignored `create-ai_api-key.text`; guarded MAS recovery uses ignored `create-ai_api-key_mas.text`. Each authenticated transmission rereads its designated file. Never hardcode, print, export, copy into artifacts or commit a credential. HTTPS hosts are restricted and redirects blocked. Public bundles intentionally exclude raw requests/responses.

A new paid inference run requires a distinct output directory, recorded model/settings, current project limits and shared token/cost admission. The current user has authorized exploratory test comparisons when needed, but the complete published GPT-4.1 result does not require another inference run. The guarded recovery command exits if the saved run is already complete. Prior recovery limits and project changes remain historical provenance, not new model-quality retries.

## Submission materials

Result publication does not publish local report drafts, private handoff notes, signatures or presentation revisions. Update final course materials from the current English findings and keep version/sample/metric distinctions explicit. Each member confirms their own contribution and signs their own integrity attachment.

## Medium-only test publication

The complete medium test is `runs/agent/medium_test_20261201/`; all raw transport checkpoints stay local. Its publication bundle is `deliverables/medium_test_v4/`. Offline publication verification does not require this private archive or a key:

```bash
python3 tools/verify_medium_test.py
python3 tools/plot_medium_test.py
```

With the original completed local archive, the following commands regenerate analysis and publication artifacts without model calls:

```bash
python3 tools/summarize_medium_test.py
python3 tools/export_medium_test.py
```

The frozen runner is `tools/run_medium_test.py`; a completed run exits without additional requests. Do not edit design/source hashes to force a new run. The shared `coding/asu_medium_test_guard.py` uses medium only and reserves model-specific prices against one TPM/monthly ledger. Unknown transmissions require receipt/ledger review before recovery. Report drafts and private handoff notes remain outside the result publication.

## Fixed few-shot evidence

Versions 5-6 use the exact same eight full fitting transcripts. Public bundles are `deliverables/luna_fewshot_dev80_v5/` and `deliverables/luna_fewshot_test_v6/`. Offline verification and chart regeneration do not read keys or call a model:

```bash
python3 tools/verify_luna_fewshot_dev80.py
python3 tools/verify_luna_fewshot_test.py
python3 tools/plot_luna_fewshot_dev80.py
python3 tools/plot_luna_fewshot_test.py
```

Local raw checkpoints are in `runs/agent/luna_fewshot_dev80_20261201/` and `runs/agent/luna_fewshot_test_20261201/`. Their distinct frozen runners exit on completed manifests, preserving source hashes and checkpoints. Do not edit source/design hashes to force a rerun. The development study has a fresh matched empty-example control; the test extension reuses historical Version 4 no-example controls and reports that design limitation. Reconstruct English result bundles offline with the corresponding `summarize_luna_fewshot_*` and `export_luna_fewshot_*` tools. The original local archive is required for raw transport/usage audits, but not public point verification. `tools/update_luna_fewshot_docs.py` updates English experiment documentation from completed audited summaries only; it does not touch report drafts or handoff files.

## Version 7: verify development240 only

Run from a clean checkout without credentials or private checkpoints:

```bash
python3 tools/verify_luna_dev240.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

This verifier uses only committed development outputs, frozen inputs and the source snapshot. It checks six prediction archives, 960 point values and540 paired rows, without test scoring or API calls. The completed analysis script hash is retained. Regenerate only its English figure from saved summary JSON with `python3 tools/plot_luna_dev240.py` (Matplotlib/NumPy required).

`tools/run_luna_dev240.py` is the paid inference runner and must not be invoked merely to reproduce the published metrics. `tools/export_luna_dev240.py` is a publication-only helper requiring the original local completed manifest/checkpoints; it adds frozen source provenance without rewriting predictions or metrics. Raw HTTP envelopes, credentials, report drafts and private handoffs are excluded from publication.
