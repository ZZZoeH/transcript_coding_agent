"""Update English repository summaries from the completed medium-only test."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.run_medium_test import ROOT,EXPERIMENT,read


def main():
    if read(EXPERIMENT/'manifest.json')['status']!='complete':raise ValueError('Do not publish partial test results')
    s=read(ROOT/'deliverables/MEDIUM_TEST_RESULTS_2026-12-01.json')
    fields=[('Category kappa','category'),('Topic kappa','subcategory'),('Consent kappa','hook_phase.consent'),('Transfer-intent kappa','hook_phase.transfer.intent'),('Transfer-success kappa','hook_phase.transfer.success'),('Name-disclosure kappa','hook_phase.caller_identification.name'),('Question-set F1','hook_phase.qualification.question')]
    keys=['adopted','gpt41_single','gpt41_MAS','gpt41_vote3','luna_single','luna_MAS','luna_vote3','sol_single','sol_MAS','sol_vote3']
    labels=['Adopted gap filling','GPT-4.1 single','GPT-4.1 MAS','GPT-4.1 vote 3','Luna medium single','Luna medium MAS','Luna medium vote 3','Sol medium single','Sol medium MAS','Sol medium vote 3']
    table=['| System | '+' | '.join(name for name,_ in fields)+' | Human outcome accuracy (50) |','|---|'+'---:|'*8]
    for key,label in zip(keys,labels):
        values=[s['scores'][key][f] for _,f in fields]
        table.append('| '+label+' | '+' | '.join('undefined' if x is None else f'{x:.3f}' for x in values)+f' | {s["human_qualification"][key]["accuracy"]:.0%} |')
    marker='## Version 4: medium-only comparison on all 583 existing test calls'
    section=marker+'\n\n**Completed:** Luna and Sol at medium reasoning, each with single, three-agent MAS and three-vote controls. Both models use the same frozen 583 test calls and the same bounded development prompt/schema/merge/repair contract. High is not rerun. The test was inspected in earlier project work; all comparisons are **exploratory**, not a fresh confirmatory holdout.\n\n'+'\n'.join(table)+'\n\n'
    section+='Kappa, question-set F1 and human outcome accuracy have different meanings/references. Missing release labels follow the original scorer; transfer-success reference counts are in the field CSV. Human accuracy uses the same 50 finalized A/B/C labels and counts abstentions as errors. Locked turn labels and excluded call fields inherit the adopted base and are not new model improvements. Historical GPT-4.1 differs in endpoint/temperature and technical failure rates.\n\n'
    section+='**Key findings:** Luna single and vote reach **49/50 (98%)** human outcome accuracy versus adopted **42/50 (84%)**; Luna MAS reaches 48/50, and every Sol arm reaches 46/50. Luna single minus adopted is +14 percentage points, paired 95% interval [+6, +24]. The sole mismatch-class reference is missed by every system, so 98% does not establish minority-class reliability. Luna single improves question F1, transfer-success and name-disclosure agreement, while category and consent regress. MAS does not provide a consistent gain over its single/vote controls; Sol costs about **7.65 times** Luna for the unique shared study. No wholesale pipeline replacement or post-test per-field combination is adopted.\n\n'
    section+='![Medium test model and architecture comparison](deliverables/MEDIUM_TEST_COMPARISON_2026-12-01.png)\n\n'
    section+='| Actual new shared study usage | Luna medium | Sol medium |\n|---|---:|---:|\n'
    for name,key in [('Unique returned responses','unique_model_responses'),('Input tokens','input_tokens'),('Output tokens, including thinking','output_tokens'),('Native thinking tokens','native_thinking_tokens'),('Failed logical stages','failed_stages'),('Contract repairs','repair_requests')]:
        section+='| '+name+' | '+' | '.join(str(s['usage'][m]['study'][key]) for m in ['luna','sol'])+' |\n'
    section+='| Recorded study USD | '+' | '.join(f'{s["usage"][m]["study"]["recorded_usd"]:.6f}' for m in ['luna','sol'])+' |\n'
    section+='| Mean provider seconds/response | '+' | '.join(f'{s["usage"][m]["study"]["provider_seconds_per_response"]["mean"]:.2f}' for m in ['luna','sol'])+' |\n\n'
    section+=f'Total new recorded expense including the quota probe: **USD {s["total_new_recorded_usd"]:.6f}**. Shared interleaved inference/admission wall time: **{s["interleaved_wall_seconds"]:.1f} seconds**; this excludes setup/probe/offline analysis and is not independent-arm or human time. Peak recorded provider usage: **{s["guard"]["peak_provider_tokens"]:,} / {s["guard"]["tpm"]:,} TPM**. HTTP errors: **{s["guard"]["HTTP_errors"]}**. Logical arm charges overlap and must not be summed.\n\n'
    section+='![Medium test compute costs and processing time](deliverables/MEDIUM_TEST_COST_LATENCY_2026-12-01.png)\n\n'
    section+='Read the [English findings](deliverables/MEDIUM_TEST_FINDINGS_2026-12-01.txt), [complete result JSON](deliverables/MEDIUM_TEST_RESULTS_2026-12-01.json), [all field scores](deliverables/MEDIUM_TEST_FIELD_RESULTS_2026-12-01.csv), [all paired contrasts](deliverables/MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv), [human qualification results](deliverables/MEDIUM_TEST_HUMAN_QUALIFICATION_2026-12-01.csv), [class confusion counts](deliverables/MEDIUM_TEST_HUMAN_CONFUSION_2026-12-01.csv), [subgroups](deliverables/MEDIUM_TEST_SUBGROUP_RESULTS_2026-12-01.csv), [logical costs/latencies](deliverables/MEDIUM_TEST_COST_LATENCY_2026-12-01.csv), and [frozen design/prediction bundle](deliverables/medium_test_v4/). The analysis reports all prespecified outcomes with paired whole-call bootstrap intervals; unadjusted field comparisons do not establish universal superiority or support post-test prompt tuning.\n\n'
    p=ROOT/'README.md';text=p.read_text()
    if marker in text:raise ValueError('Version-four README section already exists; review before replacing')
    text=text.replace('## Few-shot prompting scope',section+'## Few-shot prompting scope')
    text=text.replace('No Sol test run has occurred.','This development pilot did not run Sol test; the later medium-only test is reported in Version 4.')
    text=text.replace('python3 tools/verify_sol_dev30.py\n','python3 tools/verify_sol_dev30.py\npython3 tools/verify_medium_test.py\n')
    text=text.replace('python3 tools/plot_sol_luna_dev30.py\n','python3 tools/plot_sol_luna_dev30.py\npython3 tools/plot_medium_test.py\n')
    p.write_text(text)
    p=ROOT/'deliverables/README.md';text=p.read_text();block='''## Version 4: full medium-only exploratory test comparison

- [English findings](MEDIUM_TEST_FINDINGS_2026-12-01.txt), [complete result JSON](MEDIUM_TEST_RESULTS_2026-12-01.json).
- [Field scores and intervals](MEDIUM_TEST_FIELD_RESULTS_2026-12-01.csv), [all paired contrasts](MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv), [human outcomes](MEDIUM_TEST_HUMAN_QUALIFICATION_2026-12-01.csv), [class confusion counts](MEDIUM_TEST_HUMAN_CONFUSION_2026-12-01.csv), [subgroups](MEDIUM_TEST_SUBGROUP_RESULTS_2026-12-01.csv), [logical costs/latencies](MEDIUM_TEST_COST_LATENCY_2026-12-01.csv).
- [Comparison chart](MEDIUM_TEST_COMPARISON_2026-12-01.png), [compute chart](MEDIUM_TEST_COST_LATENCY_2026-12-01.png), [frozen design, analysis plan and compressed predictions](medium_test_v4/).

Both Luna and Sol use medium on the same 583 existing test calls, with single/MAS/vote arms. Earlier test inspection makes these results exploratory. The same 50 finalized human outcomes score every arm; they were not examples. Shared logical costs overlap; use actual unique study totals. Earlier development-only findings remain historical versioned records. Run `python3 tools/verify_medium_test.py` without API credentials to verify the published evidence.

''';text=text.replace('## Submission drafts',block+'## Submission drafts');p.write_text(text)
    p=ROOT/'docs/METHODS.md';text=p.read_text();block='''## Version 4 medium-only test

After the development effort comparisons, the user fixed medium and authorized full test evaluation. Both Luna and Sol use all 583 existing test IDs, with fixed single/MAS/vote controls and unchanged development codebook, role prompts, schema, evidence policy, 32768 output bound, merge and one-contract-repair limit. Conditions are interleaved through one model-priced project quota guard. High is not rerun. The design was frozen before new inference; the explicit analysis plan was frozen before any new test performance inspection. No test-stage prompt tuning or performance-guided retries are performed.

The analysis reports every prespecified field, paired whole-call contrasts, finalized 50-call human outcome scores, technical failures, fallback/parent counts, descriptive subgroups and actual recorded usage. Preserved fields remain inherited base output. Human abstentions stay errors in full-denominator scores; answered-only results are conditional. The prior test exposure remains: selecting medium on development does not restore an independent holdout. Historical GPT-4.1 comparisons have different endpoint/temperature and contract-failure behavior. Model-specific judge hypotheses and validation-repair content derive from each model and can differ.

One shared guard pools TPM and monthly costs across Luna and Sol while reserving each model's actual catalog price. Checkpoints retain request/response receipts; unresolved transmissions stop rather than silently incur duplicate requests. Per-response provider time and the shared interleaved wall clock are not independent-arm runtimes or measured human labor. Whole-call bootstrap uses 1000 rounds and seed 598; field comparisons are unadjusted for multiplicity. See the current result bundle and CSVs for exact denominators and all contrasts.

''';text=text.replace('## Scores, missingness and uncertainty',block+'## Scores, missingness and uncertainty');p.write_text(text)
    p=ROOT/'docs/RUNBOOK.md';text=p.read_text();text+='''\n## Medium-only test publication\n\nThe complete medium test is `runs/agent/medium_test_20261201/`; all raw transport checkpoints stay local. Its publication bundle is `deliverables/medium_test_v4/`. Offline publication verification does not require this private archive or a key:\n\n```bash\npython3 tools/verify_medium_test.py\npython3 tools/plot_medium_test.py\n```\n\nWith the original completed local archive, the following commands regenerate analysis and publication artifacts without model calls:\n\n```bash\npython3 tools/summarize_medium_test.py\npython3 tools/export_medium_test.py\n```\n\nThe frozen runner is `tools/run_medium_test.py`; a completed run exits without additional requests. Do not edit design/source hashes to force a new run. The shared `coding/asu_medium_test_guard.py` uses medium only and reserves model-specific prices against one TPM/monthly ledger. Unknown transmissions require receipt/ledger review before recovery. Report drafts and private handoff notes remain outside the result publication.\n''';p.write_text(text)
    p=ROOT/'docs/PROJECT_STATUS.md';p.write_text('''# Project status: December 1, 2026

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
''')
    print('ENGLISH_MEDIUM_TEST_DOCS_UPDATED')


if __name__=='__main__':main()
