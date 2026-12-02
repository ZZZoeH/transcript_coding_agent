"""Export credential-free medium-test evidence and English findings after completion."""
import gzip
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,write_json,file_hash
from tools.run_medium_test import EXPERIMENT,MODELS,ARMS,read
ROOT=Path(ROOT)


def main():
    manifest=read(EXPERIMENT/'manifest.json')
    if manifest['status']!='complete':raise ValueError('Refuse to publish incomplete test results')
    dest=ROOT/'deliverables';s=read(dest/'MEDIUM_TEST_RESULTS_2026-12-01.json');d=read(EXPERIMENT/'design.json');bundle=dest/'medium_test_v4';bundle.mkdir(exist_ok=True)
    for name in ['design.json','manifest.json','analysis_plan.json']:shutil.copyfile(EXPERIMENT/name,bundle/name)
    shutil.copyfile(EXPERIMENT/'preflight/model_catalog.json',bundle/'model_catalog.json')
    for name in ['inference_source_snapshot.tar.gz','inference_source_snapshot.json']:shutil.copyfile(EXPERIMENT/name,bundle/name)
    audit={'scope':'Credential-free publication; raw model requests/responses remain local.','files':{},'source_audit':s['audit'],
        'model_pricing':'ASU catalog and returned native usage; output counts already include native thinking tokens.',
        'inference_source_snapshot':read(EXPERIMENT/'inference_source_snapshot.json')}
    for model in MODELS:
        for arm in ARMS:
            source=EXPERIMENT/'models'/model/(arm+'_predictions.json');raw=source.read_bytes();target=bundle/model/(arm+'_predictions.json.gz');target.parent.mkdir(exist_ok=True);target.write_bytes(gzip.compress(raw,mtime=0))
            audit['files'][str(target.relative_to(bundle))]={'sha256':file_hash(target),'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'calls':583}
    write_json(str(bundle/'publication_manifest.json'),audit)
    names={'adopted':'Adopted gap filling','gpt41_single':'GPT-4.1 single','gpt41_MAS':'GPT-4.1 MAS','gpt41_vote3':'GPT-4.1 vote3',
        'luna_single':'Luna medium single','luna_MAS':'Luna medium MAS','luna_vote3':'Luna medium vote3','sol_single':'Sol medium single','sol_MAS':'Sol medium MAS','sol_vote3':'Sol medium vote3'}
    fields=[('Category kappa','category'),('Topic kappa','subcategory'),('Consent kappa','hook_phase.consent'),('Transfer-intent kappa','hook_phase.transfer.intent'),('Transfer-success kappa','hook_phase.transfer.success'),('Name-disclosure kappa','hook_phase.caller_identification.name'),('Qualification-question set F1','hook_phase.qualification.question')]
    lines=['MEDIUM-ONLY TEST COMPARISON','Completed December 1, 2026 (America/Phoenix)','','DESIGN AND INTERPRETATION',
        'Both GPT-6 Luna and GPT-6 Sol use medium reasoning on all 583 existing test calls, with matched codebook, operational conventions, role prompts, schemas, 32768 output bound, merge policy and at most one contract repair. No temperature is sent. The same single, three-agent specialist/judge MAS and three-vote controls are frozen before new inference. High is not rerun.',
        'The test split was inspected in earlier iterations. These results are exploratory and do not create a fresh confirmatory holdout. Development was reused for effort selection. All requested calls and declared technical failures/fallbacks remain visible; no outcome-guided reruns or test-stage prompt changes are made.',
        'Luna/Sol A/B/C/judge stages are shared within each model to support the three logical arms. Judges verify model-specific proposals against the original source and may reject both. An evidence validator is software, not another LLM agent. The historical GPT-4.1 comparison uses the same bounded task but a different endpoint/temperature and different technical failure rates.',
        'Only eight declared call-level fields can change. All turn-label sets, execution, greeting, hook existence and organization disclosure inherit adopted outputs; the transfer-failure field changes only through the frozen coupled clearing rule. These preserved fields are not new model improvements.',
        '', 'FEW-SHOT SCOPE',
        'The earlier full-codebook reviewed profile uses eight retrieved fitting examples per request from 72 snippets in 68 calls. Test cases, target labels and final human qualification answers are not demonstrations. The new bounded single/MAS/vote requests contain zero fitting demonstrations; their locked base fields retain the earlier few-shot influence. Judge hypotheses are model outputs, not labeled human examples. These comparisons do not isolate the few-shot effect and are not end-to-end zero-shot evaluations.',
        '', 'FIELD RESULTS ON THE SAME TEST CALLS',
        'Categorical measures are unweighted Cohen kappa; qualification-question summaries use pooled set F1. Missing references follow the original contract; 583 requested calls is not the annotated reference denominator for every field. Full denominators, point estimates and intervals are in the field CSV.',
        'System | '+ ' | '.join(label for label,_ in fields)+' | Human outcome accuracy (50)']
    for key,name in names.items():
        values=[s['scores'][key][f] for _,f in fields]
        lines.append(name+' | '+' | '.join('undefined' if v is None else f'{v:.4f}' for v in values)+f' | {s["human_qualification"][key]["accuracy"]:.1%}')
    lines += ['','HUMAN QUALIFICATION STUDY','The same 50 finalized A/B/C outcomes are used for every system. Abstentions count as errors in primary accuracy/kappa; coverage and answered-only accuracy are separate. The mismatch class has one human reference example. This outcome study is not full-codebook reliability or a representative sample of all calls.','System | Correct / 50 | Accuracy | Kappa | Coverage | Answered-only accuracy']
    for key,name in names.items():
        q=s['human_qualification'][key];lines.append(f'{name} | {round(q["accuracy"]*50)}/50 | {q["accuracy"]:.1%} | {q["kappa"]:.4f} | {q["coverage"]:.1%} | {q["answered_accuracy"]:.1%}')
    lines += ['','PAIRED COMPARISONS','The analysis plan fixes 13 contrasts: each new arm versus adopted, MAS versus its single/vote controls, and Sol versus Luna at matching arms. All seven bounded release-label measures and the human-outcome accuracy contrast are reported. Whole calls are resampled together (1000 rounds, seed 598). Intervals are unadjusted for multiple comparisons; field-specific gains do not establish universal superiority. See MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv for every result.','','ACTUAL NEW COMPUTE','Model | Unique returned responses | Study USD | Input tokens | Output tokens incl. thinking | Native thinking tokens | Failed logical stages | Contract repairs | Mean provider seconds/response']
    for model in MODELS:
        u=s['usage'][model]['study'];lines.append(f'{model} | {u["unique_model_responses"]} | {u["recorded_usd"]:.7f} | {u["input_tokens"]} | {u["output_tokens"]} | {u["native_thinking_tokens"]} | {u["failed_stages"]} | {u["repair_requests"]} | {u["provider_seconds_per_response"]["mean"]:.2f}')
    lines += [f'Unique study charge: USD {s["actual_unique_study_usd"]:.7f}. One bounded live-quota/medium probe: USD {s["preflight_usd"]:.7f}. Total new recorded charge: USD {s["total_new_recorded_usd"]:.7f}.',
        f'Actual shared interleaved inference/admission wall time: {s["interleaved_wall_seconds"]:.2f} seconds. Implementation, setup/probe and offline analysis are excluded. Independent model/arm end-to-end wall times were not measured. Provider time is not human review time.',
        'Standalone logical-arm charges share A/B requests and must not be summed. Actual study cost deduplicates provider query IDs. Recorded returned usage is not a provider invoice; unreported failed requests can leave expense unaccounted for. Historical adopted/GPT-4.1 generation costs are excluded from this new experiment total.',
        '', 'FAILURES AND REVIEW ROUTING',f'Whole-record adopted-base fallbacks: {s["merge_fallback_calls"]}. Parent validity: {s["parent_validity"]}.',
        'A failed bounded proposal can retain the adopted base under the frozen merge policy; it must not be described as an independently successful proposal. Review flags route possible issues, not independently verified errors or measured human labor.',f'Review-routed call counts: {s["review_routing_calls"]}.',
        '', 'RATE LIMIT, SECURITY AND REPRODUCTION',f'Peak recorded provider TPM {s["guard"]["peak_provider_tokens"]:,} of {s["guard"]["tpm"]:,}; peak in flight {s["guard"]["peak_inflight"]}; final concurrency cap {s["guard"]["concurrency"]}; HTTP errors {s["guard"]["HTTP_errors"]}. Peak conservative admitted tokens {s["guard"]["peak_admitted_tokens"]:,}.',
        'One shared model-priced guard uses the available monthly task budget, conservative in-flight token/cost reservations and live reconciliation. The TPM margin handles estimator/window uncertainty, not reservations for unrelated tasks.',
        'Each authenticated transmission rereads create-ai_api-key_mas.text. No credential is embedded in code, predictions, logs or documentation. The key files remain ignored/untracked; raw request/response archives remain local. Publication is separately authorized to the personal branch and PR, never a direct main push. Report drafts and private handoff files are excluded.',
        f'Completed source/settings/ownership audit: {s["audit"]}. Earlier development and GPT-4.1 test artifacts are preserved.',
        'Run python3 tools/verify_medium_test.py to reproduce published point estimates, human metrics, paired point differences and compressed-archive checks without API access.',
        '', 'GENERALIZABILITY',
        'The source is an LLM telephone honeypot with redacted text. Call-disjoint splitting can retain shared campaigns/scripts and collection dates. These results do not demonstrate transfer to future calls, new campaigns, other languages, human victims or missing audio properties. Duration, turn-count and category slices are descriptive; small groups can have undefined or unstable kappa. A new independently locked dataset is needed for confirmatory claims.']
    key_findings=[
        'MAIN FINDINGS AND REGRESSIONS',
        'Luna medium single and vote3 achieve 49/50 human outcome accuracy (98%), versus adopted 42/50 (84%); Luna MAS is 48/50 (96%), and all Sol arms are 46/50 (92%). Luna single minus adopted is +14 percentage points, paired 95% interval [+6, +24]. These exploratory intervals are unadjusted.',
        'The 50 references are 35 matches_profile, one mismatch_call_continues, and 14 call_terminates. Every system misses the sole mismatch case, including the 98% Luna arms. Overall accuracy does not establish reliable minority-class detection or superiority to human coders.',
        'Luna single improves qualification-question F1 from 0.633 to 0.685, transfer-success kappa from 0.061 to 0.411, and name-disclosure kappa from 0.472 to 0.769 versus adopted. Its category kappa falls from 0.527 to 0.426 (difference -0.100, interval [-0.171, -0.032]) and consent from 0.396 to 0.174 (difference -0.221, interval [-0.337, -0.078]). These regressions preclude a blanket pipeline-upgrade claim.',
        'MAS improves category kappa over its fresh single control for both models, but loses category agreement versus the matched voting controls. Luna MAS also lowers consent versus single; Sol MAS lowers transfer-success kappa versus single by 0.068 (interval [-0.108, -0.035]). Neither MAS improves question F1 or human outcome accuracy over its single control in the point estimates.',
        'Sol provides stronger topic agreement and selected transfer-success comparisons, but its unique study charge is USD 36.007272 versus Luna USD 4.704924, approximately 7.65 times as much. Its human outcome accuracy is lower in this sample, with the Sol-minus-Luna human interval including zero. Cost/field tradeoffs do not support a universal Sol upgrade.',
        'Recommendation for subsequent comparisons: retain Luna medium single as the efficient bounded-pass reference. Keep the adopted full pipeline pending review of category/consent regressions; do not deploy a post-test per-field combination or replace the whole pipeline based on these exploratory results.',
        '']
    lines[4:4]=key_findings
    confusion=[]
    for system,q in s['human_qualification'].items():
        for human_label,row in q['confusion_rows_human_columns_model'].items():
            for model_label,count in row.items():confusion.append({'system':system,'human_label':human_label,'model_label':model_label,'calls':count})
    with (dest/'MEDIUM_TEST_HUMAN_CONFUSION_2026-12-01.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(confusion[0]),lineterminator='\n');writer.writeheader();writer.writerows(confusion)
    (dest/'MEDIUM_TEST_FINDINGS_2026-12-01.txt').write_text('\n'.join(lines)+'\n')
    print('MEDIUM_TEST_FINDINGS_AND_PUBLICATION_BUNDLE_EXPORTED',len(audit['files']),'prediction archives',flush=True)


if __name__=='__main__':main()
