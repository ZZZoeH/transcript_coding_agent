"""Update English experiment documentation from complete saved few-shot results only."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT
ROOT=Path(ROOT)


def fmt(v):return 'undefined' if v is None else f'{v:.3f}'


def change(path,old,new):
    s=path.read_text()
    if old in s:path.write_text(s.replace(old,new))
    elif new not in s:raise ValueError('Expected documentation anchor missing: '+str(path))


def main():
    dest=ROOT/'deliverables';dev=json.loads((dest/'LUNA_FEWSHOT_DEV80_2026-12-01.json').read_text());test=json.loads((dest/'LUNA_FEWSHOT_TEST_2026-12-01.json').read_text())
    if not dev['audit']['all_checks_passed'] or not test['audit']['all_checks_passed']:raise ValueError('Complete audited results are required')
    lines=['## Version 5: matched few-shot development comparison','',
        'Luna medium was compared on the same **80 existing development calls**, with a fresh no-example control and **one fixed bank of eight full fitting transcripts**. The same category/consent labels and example order were attached to every single, specialist, independent voter and judge request. Labels come from existing released fitting annotations; no human labels or synthetic teacher answers were added. Fitting, evaluation and test IDs are disjoint. Only the demonstration list differs between the two conditions; model/effort, common explanation, schema and merge/repair policy are matched.','',
        '| Architecture | Category kappa, 0 / 8 examples | Consent kappa, 0 / 8 examples | Consent false positives, 0 / 8 examples |',
        '|---|---:|---:|---:|']
    for arm in ['single','MAS','vote3']:
        p=[dev['primary'][c][arm] for c in ['no_examples','shared_8_examples']]
        lines.append(f'| {arm} | '+ ' / '.join(fmt(x['category']['metrics']['kappa']['value']) for x in p)+' | '+' / '.join(fmt(x['hook_phase.consent']['metrics']['kappa']['value']) for x in p)+' | '+' / '.join(str(x['hook_phase.consent']['distribution']['false_positives']) for x in p)+' |')
    lines += ['', 'Category improves in all three arms. Its paired kappa interval excludes zero for single and MAS, but not voting. Consent false alarms decrease in all arms, while all three consent-positive calls are retained. Consent remains weak (few-shot yes precision 17.6% to 21.4%); three positives cannot establish stable rare-positive recall. The sample has only 68 telemarketing and 12 government-vishing reference calls. Intervals are exploratory and unadjusted.', '',
        f'New total including the quota probe: **USD {dev["total_new_recorded_usd"]:.6f}**; shared inference/admission wall time **{dev["interleaved_wall_seconds"]:.1f} seconds**. No test inference/scoring was part of Version 5.', '',
        '![Matched Luna few-shot development comparison](deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.png)', '',
        'Read the [English findings](deliverables/LUNA_FEWSHOT_DEV80_FINDINGS_2026-12-01.txt), [complete JSON](deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.json), [primary metrics](deliverables/LUNA_FEWSHOT_DEV80_PRIMARY_2026-12-01.csv), [paired comparisons](deliverables/LUNA_FEWSHOT_DEV80_PAIRED_2026-12-01.csv), [class metrics](deliverables/LUNA_FEWSHOT_DEV80_CLASS_METRICS_2026-12-01.csv), [confusion counts](deliverables/LUNA_FEWSHOT_DEV80_CONFUSION_2026-12-01.csv), [logical costs](deliverables/LUNA_FEWSHOT_DEV80_COST_2026-12-01.csv), and [fixed examples/design/predictions](deliverables/luna_fewshot_dev80_v5/).', '',
        '## Version 6: fixed few-shot test comparison', '',
        '**Completed:** all **583 existing test calls** with the exact Version 5 eight-example bank, Luna medium and all three architectures. The bank and prompts were frozen before inference, with no test-guided modifications or selective reruns. Historical Version 4 Luna no-example predictions provide the same-call control without repeated inference. Their service window and common example-contract wording differ; this is an **exploratory version comparison**, not a contemporaneous isolated few-shot causal estimate. The test had already been inspected in earlier work.', '',
        '| Architecture | Category kappa, historical / few-shot | Category accuracy, historical / few-shot | Consent kappa, historical / few-shot | Consent FP, historical / few-shot | Consent FN, historical / few-shot |',
        '|---|---:|---:|---:|---:|---:|']
    for arm in ['single','MAS','vote3']:
        p=[test['primary'][c+arm] for c in ['historical_','fewshot_']]
        values=[' / '.join(fmt(x['category']['metrics']['kappa']['value']) for x in p),' / '.join(f'{x["category"]["metrics"]["accuracy"]["value"]:.1%}' for x in p),' / '.join(fmt(x['hook_phase.consent']['metrics']['kappa']['value']) for x in p)]+[' / '.join(str(x['hook_phase.consent']['distribution'][k]) for x in p) for k in ['false_positives','false_negatives']]
        lines.append('| '+arm+' | '+' | '.join(values)+' |')
    lines += ['', '**Interpretation:** test gains are smaller and mixed. Category correct counts change from 477 to 478 for single, 483 to 478 for MAS, and 494 to 479 for voting. Balanced accuracy improves (0.524 to 0.678; 0.552 to 0.681; 0.592 to 0.669) as government/company-vishing recall rises, while telemarketing recall declines. Category-kappa paired intervals exclude zero for single/MAS, but not voting. The test has 463 telemarketing, 95 government-vishing and 25 company-vishing references, with no nuisance/others references.', '',
        'Consent uses **580 annotated references (26 yes, 554 no)**; three missing references are excluded. Every few-shot arm gains one false negative (5 to 6), reducing positive recall from 80.8% to 76.9%, despite fewer false positives. Positive precision remains only 16.0% to 16.4%. All few-shot arms score **48/50 (96%)** on existing human outcomes, versus historical single/MAS/vote 49/50, 48/50, 49/50; all still miss the sole mismatch case. These tradeoffs preclude a blanket improvement claim.', '',
        'Within few-shot, architecture differences in category kappa are tiny and their paired intervals include zero; human accuracy is identical. Logical charges are single **USD 1.560620**, MAS **USD 4.641909**, vote3 **USD 4.681109**. MAS does not establish an overall advantage over the cheaper single pass. Preserve these fixed-bank results as an exploratory comparison; do not adopt a post-test per-field hybrid or replace the whole pipeline from these results.']
    lines += ['', '| Few-shot architecture | Topic kappa | Transfer-intent kappa | Transfer-success kappa | Name-disclosure kappa | Question-set F1 | Human outcome accuracy (50) |', '|---|---:|---:|---:|---:|---:|---:|']
    for arm in ['single','MAS','vote3']:
        key='fewshot_'+arm;s=test['scores'][key];q=test['human_qualification'][key]
        lines.append('| '+arm+' | '+' | '.join(fmt(s[f]) for f in ['subcategory','hook_phase.transfer.intent','hook_phase.transfer.success','hook_phase.caller_identification.name','hook_phase.qualification.question'])+f' | {q["accuracy"]:.0%} |')
    u=test['usage']['study'];g=test['guard']
    lines += ['', 'Every predefined outcome and all requested calls remain in the comparison. Primary class metrics, confusion matrices and balanced accuracy expose majority-class effects; human qualification uses the existing finalized 50-call A/B/C sheet and counts abstentions as errors. It is a different outcome/reference from category and consent. Turn labels and excluded call fields inherit the saved base. Do not infer universal architecture superiority or deploy a post-test per-field combination from this exploratory test.', '',
        f'New total including the quota probe: **USD {test["total_new_recorded_usd"]:.6f}**; shared inference/admission wall time **{test["shared_wall_seconds"]:.1f} seconds**. Unique returned responses **{u["unique_model_responses"]}**, contract repairs **{u["repair_requests"]}**, failed stages **{u["failed_stages"]}**, HTTP errors **{g["HTTP_errors"]}**. Peak provider TPM **{g["peak_provider_tokens"]:,} / {g["tpm"]:,}**. Logical arm costs share A/B requests and must not be summed as actual experiment expense. Historical control costs are excluded from new expense.', '',
        '![Fixed few-shot test primary metrics and errors](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.png)', '',
        '![Fixed few-shot test bounded fields and human outcomes](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_FIELDS.png)', '',
        'Read the [English findings](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_FINDINGS.txt), [complete JSON](deliverables/LUNA_FEWSHOT_TEST_2026-12-01.json), [primary metrics](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.csv), [all field scores](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_FIELD_RESULTS.csv), [all paired contrasts](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_PAIRED.csv), [per-class metrics](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_CLASS_METRICS.csv), [confusion counts](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_CONFUSION.csv), [human outcomes](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_QUALIFICATION.csv), [human confusion](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_CONFUSION.csv), [logical costs](deliverables/LUNA_FEWSHOT_TEST_2026-12-01_COST.csv), and [fixed design/examples/source snapshot/predictions](deliverables/luna_fewshot_test_v6/).', '',
        'Offline verification: `python3 tools/verify_luna_fewshot_dev80.py` and `python3 tools/verify_luna_fewshot_test.py`. Regenerate the English figures with `python3 tools/plot_luna_fewshot_dev80.py` and `python3 tools/plot_luna_fewshot_test.py` (Matplotlib/NumPy required).', '']
    p=ROOT/'README.md';text=p.read_text();start=text.find('## Version 5: matched few-shot development comparison')
    if start>=0:text=text[:start]+text[text.index('## Few-shot prompting scope',start):]
    anchor='## Few-shot prompting scope';assert anchor in text;text=text.replace(anchor,'\n'.join(lines)+'\n'+anchor);p.write_text(text)
    change(p,'The newer bounded single/MAS/vote passes do not attach those demonstrations; they share the codebook and reviewed conventions. Their locked fields inherit the earlier few-shot base predictions. Judge proposals are model outputs, not human-labeled demonstrations. Accordingly, these results do not isolate a few-shot effect or establish an end-to-end zero-shot system. See [methods](docs/METHODS.md).','Versions 1-4 bounded single/MAS/vote passes do not attach those retrieved turn snippets. Versions 5-6 explicitly attach a separate fixed bank of eight full fitting transcripts with category/consent labels only; Version 5 supplies the matched empty-list control. Locked fields retain the earlier base influence in every version. Judge hypotheses are generated proposals, not labeled demonstrations. This is in-context learning, not weight fine-tuning; neither control is an end-to-end zero-shot system. See [methods](docs/METHODS.md).')
    p=ROOT/'docs/METHODS.md'
    change(p,'The bounded architecture comparisons (GPT-4.1, Luna and Sol) do not append those fitting examples','The Versions 1-4 bounded architecture comparisons (GPT-4.1, Luna and Sol) do not append those fitting examples')
    change(p,'The medium-only test freezes that same bounded prompt before inference. No new examples are introduced during test. This keeps the test comparison aligned with the development architecture/effort comparisons; a few-shot ablation would require a separately designed development experiment.','The Version 4 medium-only test froze that same no-new-example bounded prompt. The separately designed Version 5 experiment below adds a fixed call-level bank; Version 6 retains that bank unchanged for the authorized test extension.')
    section='''## Versions 5-6 fixed category/consent demonstrations

Version 5 uses the existing 80 development calls and one fixed eight-example bank selected from the 1,018-call fitting pool, excluding unresolved policy cases and all evaluation/test calls. Seed 5981202 samples full 6-28-turn, 50-300-word calls with label-coverage quotas: telemarketing/no 2, telemarketing/yes 2, vishing_gov/no 2, vishing_gov/yes 1, vishing_co/no 1. Only normalized released category/consent labels are attached. Selection is fixed before model outcomes; no new annotations, synthetic labels or teacher rationales are introduced. Every target, specialist, independent voter and judge receives the same bank/order. Source text is untrusted and demonstration evidence cannot substitute for target evidence.

Fresh no-example and eight-example development conditions match Luna medium, common explanation, schema/evidence/merge rules and one contract repair; only the example list differs. All 80 calls complete before scoring. Rare-class recall, precision, raw errors and balanced accuracy accompany kappa/accuracy. Only three consent-positive references limit development conclusions.

Version 6 copies the exact development example file byte-for-byte and freezes its design/analysis before new inference on all 583 existing test calls. It reuses historical Version 4 Luna medium no-example outputs as controls, without charging or rerunning those outputs. Different service windows and the newer common example-contract wording prevent interpreting that historical contrast as a pure contemporaneous few-shot effect. It also reports all three within-few-shot architecture pairs, every bounded secondary score, and the unchanged finalized 50-call human outcome reference. No outcome-guided prompt/bank edits or selective reruns occur.

Both versions retain the common saved adopted base and declared locked fields. Vote ties without a strict majority and invalid final proposals can retain base values; these counts are reported. Four unique stages support the single, three-agent MAS and three-vote arms through shared A/B proposals. Whole-call bootstrap uses 1,000 paired draws, seed 598; undefined draws are skipped and counted. Balanced accuracy is undefined for draws lacking any nonempty full-sample reference class, and class precision is undefined with no predicted instances. All intervals are unadjusted and exploratory. Exact normalized-text overlap is audited, without claiming campaign independence. No new human work or independent confirmatory holdout is implied.

'''
    text=p.read_text();anchor='## Scores, missingness and uncertainty'
    if '## Versions 5-6 fixed category/consent demonstrations' not in text:p.write_text(text.replace(anchor,section+anchor))
    p=dest/'README.md';text=p.read_text();section='''## Versions 5-6: fixed Luna medium few-shot bank

- Development: [English findings](LUNA_FEWSHOT_DEV80_FINDINGS_2026-12-01.txt), [complete JSON](LUNA_FEWSHOT_DEV80_2026-12-01.json), [primary scores](LUNA_FEWSHOT_DEV80_PRIMARY_2026-12-01.csv), [paired intervals](LUNA_FEWSHOT_DEV80_PAIRED_2026-12-01.csv), [class metrics](LUNA_FEWSHOT_DEV80_CLASS_METRICS_2026-12-01.csv), [confusion](LUNA_FEWSHOT_DEV80_CONFUSION_2026-12-01.csv), [costs](LUNA_FEWSHOT_DEV80_COST_2026-12-01.csv), [figure](LUNA_FEWSHOT_DEV80_2026-12-01.png), [examples/design/predictions](luna_fewshot_dev80_v5/).
- Existing test: [English findings](LUNA_FEWSHOT_TEST_2026-12-01_FINDINGS.txt), [complete JSON](LUNA_FEWSHOT_TEST_2026-12-01.json), [primary scores](LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.csv), [all field scores](LUNA_FEWSHOT_TEST_2026-12-01_FIELD_RESULTS.csv), [paired contrasts](LUNA_FEWSHOT_TEST_2026-12-01_PAIRED.csv), [class metrics](LUNA_FEWSHOT_TEST_2026-12-01_CLASS_METRICS.csv), [confusion](LUNA_FEWSHOT_TEST_2026-12-01_CONFUSION.csv), [human outcomes](LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_QUALIFICATION.csv), [human confusion](LUNA_FEWSHOT_TEST_2026-12-01_HUMAN_CONFUSION.csv), [costs](LUNA_FEWSHOT_TEST_2026-12-01_COST.csv), [primary chart](LUNA_FEWSHOT_TEST_2026-12-01_PRIMARY.png), [all-field chart](LUNA_FEWSHOT_TEST_2026-12-01_FIELDS.png), [frozen design/source/examples/predictions](luna_fewshot_test_v6/).

The exact eight fitting examples are shared by all roles/targets. Development uses fresh matched empty/eight-example conditions on 80 calls. Test uses the same fixed bank on all 583 existing calls and saved Version 4 historical controls; it is an exploratory version contrast with a service-window/common-wording difference. No new human labels or post-test prompt tuning. Offline verification: `python3 tools/verify_luna_fewshot_dev80.py` and `python3 tools/verify_luna_fewshot_test.py`.

'''
    if '## Versions 5-6:' not in text:p.write_text(text.replace('## Submission drafts',section+'## Submission drafts'))
    p=ROOT/'docs/PROJECT_STATUS.md';text=p.read_text()
    old='The earlier full-codebook coder used eight retrieved fitting examples per request; the newer bounded passes do not attach those demonstrations and inherit locked base fields.'
    new='The earlier full-codebook coder used eight retrieved fitting examples per request; Versions 1-4 bounded passes omit those demonstrations. Versions 5-6 attach the exact same fixed eight full fitting transcripts with category/consent labels, while retaining locked base fields.'
    text=text.replace(old,new)
    if '5. Matched fixed' not in text:text=text.replace('\nThe earlier full-codebook', '\n5. Matched fixed eight-example versus empty-example Luna medium on all 80 existing development calls, across single/MAS/vote. Category improves; consent false positives fall but only three positives limit interpretation.\n6. Exact development bank retained on all 583 existing test calls, with historical Version 4 Luna controls, all three architectures and the same finalized 50 human outcomes. Complete English results, paired intervals, errors, costs and source/prediction audits are linked in the README. Historical control differences and prior test exposure remain explicit.\n\nThe earlier full-codebook')
    p.write_text(text)
    p=ROOT/'docs/RUNBOOK.md';text=p.read_text()
    if '## Fixed few-shot evidence' not in text:p.write_text(text+'''\n## Fixed few-shot evidence

Versions 5-6 use the exact same eight full fitting transcripts. Public bundles are `deliverables/luna_fewshot_dev80_v5/` and `deliverables/luna_fewshot_test_v6/`. Offline verification and chart regeneration do not read keys or call a model:

```bash
python3 tools/verify_luna_fewshot_dev80.py
python3 tools/verify_luna_fewshot_test.py
python3 tools/plot_luna_fewshot_dev80.py
python3 tools/plot_luna_fewshot_test.py
```

Local raw checkpoints are in `runs/agent/luna_fewshot_dev80_20261201/` and `runs/agent/luna_fewshot_test_20261201/`. Their distinct frozen runners exit on completed manifests, preserving source hashes and checkpoints. Do not edit source/design hashes to force a rerun. The development study has a fresh matched empty-example control; the test extension reuses historical Version 4 no-example controls and reports that design limitation. Reconstruct English result bundles offline with the corresponding `summarize_luna_fewshot_*` and `export_luna_fewshot_*` tools. The original local archive is required for raw transport/usage audits, but not public point verification. `tools/update_luna_fewshot_docs.py` updates English experiment documentation from completed audited summaries only; it does not touch report drafts or handoff files.
''')
    print('ENGLISH_FEWSHOT_DOCUMENTATION_UPDATED')


if __name__=='__main__':main()
