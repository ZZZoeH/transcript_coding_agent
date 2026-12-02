"""Local English development evidence bundle; no credentials or publication side effects."""
import gzip
import hashlib
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import write_json,file_hash
from tools.run_luna_fewshot_dev80 import ROOT,EXPERIMENT,ARMS,CONDITIONS,read


def main():
    m=read(EXPERIMENT/'manifest.json')
    if m['status']!='complete':raise ValueError('Do not export incomplete development results')
    s=read(ROOT/'deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.json');bundle=ROOT/'deliverables/luna_fewshot_dev80_v5';bundle.mkdir(exist_ok=True)
    for name in ['design.json','manifest.json','examples.json','analysis_plan.json','text_overlap_audit.json']:(bundle/name).write_bytes((EXPERIMENT/name).read_bytes())
    manifest={'scope':'Existing development labels only; all evaluation and demonstration calls are disjoint from test. No new human annotations, raw HTTP envelopes or credentials.','files':{}}
    for condition in CONDITIONS:
        for arm in ARMS:
            raw=(EXPERIMENT/'conditions'/condition/(arm+'_predictions.json')).read_bytes();p=bundle/condition/(arm+'_predictions.json.gz');p.parent.mkdir(exist_ok=True);p.write_bytes(gzip.compress(raw,mtime=0))
            manifest['files'][str(p.relative_to(bundle))]={'sha256':file_hash(p),'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'calls':80}
    write_json(str(bundle/'publication_manifest.json'),manifest)
    from tools.export_luna_fewshot_test import source_snapshot
    source_snapshot(bundle,read(EXPERIMENT/'design.json'))
    lines=['LUNA MEDIUM: MATCHED FEW-SHOT DEVELOPMENT COMPARISON','Completed December 1, 2026 (America/Phoenix)','','DESIGN',
        'Use the same 80 existing development calls for a fresh no-example control and a fixed eight-example condition. Each condition supports context-only single, context/sequence/evidence-judge MAS, and three-independent-proposal vote controls. Identical A/B stages are shared within each condition. Medium, schemas, evidence/merge/repair policy and 32768 output bound are matched. No temperature is sent.',
        'The same eight complete fitting transcripts, same labels and order are attached to every treatment role and target, including the judge. Their category and consent labels come directly from existing normalized released fitting annotations. No target/test answers, new human coding, synthetic demonstration labels or model-generated teacher rationales are added. Other demonstration fields are deliberately unannotated.',
        'Demonstrations are selected deterministically (seed 5981202) for fitting-label coverage among complete 6-28-turn, 50-300-word calls, excluding unresolved/excluded cases. Example IDs are disjoint from evaluation and test. A shared explanation is present in both conditions, and only the example list is empty versus eight entries. Judge hypotheses and repair feedback derive from each condition and can differ.',
        'This is a reused development study with one stochastic run per condition. Evaluation has 68 telemarketing and 12 vishing_gov calls, and 77 consent=no versus only 3 consent=yes calls. There are no evaluation examples of vishing_co, nuisance or others. No test inference, scoring or new human labels are performed. Protected prior test hashes remain unchanged.',
        '', 'PRIMARY RESULTS','Field | Arm | Examples | Kappa | Accuracy | Balanced accuracy | Consent FP | Consent FN | Yes recall']
    for field in ['category','hook_phase.consent']:
        for arm in ARMS:
            for condition in CONDITIONS:
                p=s['primary'][condition][arm][field];v=p['metrics'];dist=p['distribution']
                def fmt(x):return 'undefined' if x is None else f'{x:.4f}'
                lines.append(f'{field} | {arm} | {8 if condition=="shared_8_examples" else 0} | '+ ' | '.join(fmt(v[k]['value']) for k in ['kappa','accuracy','balanced_accuracy'])+f' | {dist.get("false_positives","n/a")} | {dist.get("false_negatives","n/a")} | '+fmt(v.get('recall:yes',{}).get('value')))
    lines += ['', 'INTERPRETATION',
        'Category improves directionally in all three architectures: single kappa 0.5308 to 0.8633 (72 to 77 correct), MAS 0.6373 to 0.9059 (73 to 78), and vote3 0.7389 to 0.9059 (75 to 78). Government-vishing recall rises from 5/12, 7/12 and 8/12 to 11/12 in each arm. The paired kappa interval excludes zero for single and MAS, but includes zero for vote3; these are exploratory, unadjusted intervals from one development run.',
        'Consent false positives decrease from 16 to 11 for single, 18 to 14 for MAS, and 19 to 11 for vote3, with no false negatives among the same three reference-positive calls in either condition. Kappa rises to only 0.3103, 0.2523 and 0.3103 respectively. Consent=yes precision remains low: 21.4%, 17.6% and 21.4%. Thus fewer false alarms is supported on these calls, while reliable consent recognition is not established.',
        'Few-shot MAS and vote3 tie on category aggregate metrics; few-shot single and vote3 tie on consent aggregate metrics. This study does not demonstrate an MAS advantage over the simpler few-shot single. Single is the cheapest candidate (USD 0.2196888 per 80-call logical arm, versus 0.6473988 for MAS and 0.6496448 for vote3). Shared A/B requests make logical-arm costs overlap in the actual experiment.',
        'Secondary changes are mixed and exploratory: qualification-question F1 changes by -0.0043, +0.0096 and -0.0115 for single, MAS and vote3, while transfer-success kappa improves in all three. Demonstration labels target category/consent; no global improvement is claimed. Retain this fixed bank as a candidate for later authorized evaluation; do not change the adopted pipeline from development evidence alone.']
    lines += ['','PAIRED UNCERTAINTY','Few-shot minus control, same 80 calls; 1000 whole-call bootstrap draws, seed 598. Undefined draws are skipped and counted explicitly. Balanced accuracy requires every full-sample reference class in the draw; precision can be undefined when no positives are predicted. Intervals are unadjusted for multiple comparisons. Three consent-positive calls cannot establish stable rare-positive performance.','Field | Arm | Metric | Difference | CI95 | Valid bootstrap draws']
    for arm in ARMS:
        for field in ['category','hook_phase.consent']:
            for metric,result in s['fewshot_minus_control'][arm][field].items():lines.append(f'{field} | {arm} | {metric} | {result["value"]} | {result["ci95"]} | {result["bootstrap_valid_rounds"]}/1000')
    lines += ['','COST AND TIME','Condition | Unique responses | Recorded USD | Input tokens | Output tokens incl. thinking | Native thinking tokens | Repairs | Failed stages']
    for condition in CONDITIONS:
        u=s['usage'][condition]['study'];lines.append(f'{condition} | {u["unique_model_responses"]} | {u["recorded_usd"]:.7f} | {u["input_tokens"]} | {u["output_tokens"]} | {u["native_thinking_tokens"]} | {u["repair_requests"]} | {u["failed_stages"]}')
    lines += [f'Total new recorded charge including one bounded quota probe: USD {s["total_new_recorded_usd"]:.7f}. Shared inference/admission wall time: {s["interleaved_wall_seconds"]:.2f} seconds, excluding preparation/probe/offline analysis. Logical-arm costs share requests and must not be summed. Recorded native usage is not a provider invoice.',
        f'Peak recorded provider TPM: {s["guard"]["peak_provider_tokens"]:,} of {s["guard"]["tpm"]:,}; peak in-flight {s["guard"]["peak_inflight"]}; HTTP errors {s["guard"]["HTTP_errors"]}.',
        '', 'SCOPE AND REPRODUCTION',f'Vote ties without a strict majority retain the common saved base; primary-field counts are {s["vote_no_majority_base_retention_counts"]}. Whole-record merge fallbacks are {s["merge_fallback_calls"]}.',
        f'Demonstration/evaluation text-overlap audit: {s["demonstration_text_overlap_audit"]}.',
        'All turn labels and excluded fields inherit the saved adopted base. Secondary bounded-field point scores and paired differences are retained; no human test qualification outcome scores are computed. This experiment does not automatically replace the adopted pipeline or authorize a test rerun.',
        f'Source/role/example audit: {s["audit"]}.',
        'The designated create-ai_api-key_mas.text is reopened immediately before every authenticated transmission. Key values are never embedded in code, saved request bodies, artifacts, logs or environment variables. Only selected English evidence is eligible for explicitly authorized personal-branch/PR publication; raw HTTP archives and credentials stay local.',
        'Verify without API access or private checkpoints: python3 tools/verify_luna_fewshot_dev80.py',
        'Files: LUNA_FEWSHOT_DEV80_2026-12-01.json; PRIMARY, PAIRED, CLASS_METRICS, CONFUSION and COST CSVs; English comparison PNG; and luna_fewshot_dev80_v5/ with exact demos, frozen design and six compressed predictions.']
    (ROOT/'deliverables/LUNA_FEWSHOT_DEV80_FINDINGS_2026-12-01.txt').write_text('\n'.join(lines)+'\n')
    print('FEWSHOT_DEV80_LOCAL_EVIDENCE_EXPORTED',len(manifest['files']),'prediction archives')


if __name__=='__main__':main()
