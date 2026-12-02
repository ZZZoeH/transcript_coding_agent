"""Complete-denominator medium test analysis; never score an unfinished batch."""
import collections
import csv
import gzip
import json
import math
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import load_records,file_hash,write_json,record_hash
from coding.labels import normalize_codes
from coding.agreement import bootstrap_ci
from coding.mas import get_path
from coding.qual_kit import read_sheet
from tools.evaluate_reviewed_results import prepared_statistics,qualification
from tools.run_medium_test import ROOT,EXPERIMENT,BASE,MODELS,ARMS,LOCKED,SELECT_FIELDS,design,read,folder_for

FIELDS=SELECT_FIELDS+['hook_phase.qualification.question']
HUMAN=ROOT/'runs/agent/qualification_review/adjudicated_after_C_v1/adjudicated_sheet.csv'


def load_predictions(path):
    path=Path(path);raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)['predictions']


def percentile(values):
    values=sorted(values)
    return {'mean':statistics.mean(values),'median':statistics.median(values),'p95':values[max(0,math.ceil(.95*len(values))-1)]} if values else None


def usage(model,stages=None):
    seen={};results=[];latencies=[];replays=0
    for p in (EXPERIMENT/'models'/model).glob('calls/*/*/response_*.json'):
        if stages is not None and p.parent.name not in stages:continue
        raw=read(p);key=raw.get('createai_metadata',{}).get('query_id',str(p))
        if key in seen:
            if raw!=seen[key]:raise ValueError('Conflicting provider replay envelopes')
            replays+=1
        else:seen[key]=raw
    for p in (EXPERIMENT/'models'/model).glob('calls/*/*/result.json'):
        if stages is None or p.parent.name in stages:results.append(read(p))
    metrics=[r['createai_metadata']['usage_metric'] for r in seen.values()]
    latencies=[r['createai_metadata']['time_query'] for r in seen.values() if type(r['createai_metadata'].get('time_query')) in [int,float]]
    return {'unique_model_responses':len(metrics),'checkpoint_replays_removed':replays,
       'recorded_usd':sum(u['total_token_cost'] for u in metrics),'input_tokens':sum(u['input_token_count'] for u in metrics),
       'output_tokens':sum(u['output_token_count'] for u in metrics),'total_tokens':sum(u['total_token_count'] for u in metrics),
       'native_thinking_tokens':sum(u.get('output_token_details',{}).get('thinking_tokens',0) for u in metrics),
       'provider_seconds_per_response':percentile(latencies),'total_network_seconds':sum(r.get('network_seconds',0) for r in results),
       'logical_stages':len(results),'accepted_stages':sum(r['status']=='accepted' for r in results),
       'failed_stages':sum(r['status']=='failed' for r in results),'repair_requests':sum(r['attempts']-1 for r in results),
       'failure_reasons':dict(collections.Counter(r['reason'] for r in results if r['status']=='failed'))}


def analysis_plan():
    pairs=[(m+'_'+a,'adopted') for m in MODELS for a in ARMS]
    pairs += [(m+'_MAS',m+'_'+c) for m in MODELS for c in ['single','vote3']]
    pairs += [('sol_'+a,'luna_'+a) for a in ARMS]
    return {'fields':FIELDS,'pairs':[list(p) for p in pairs],'bootstrap':{'unit':'paired_whole_call','rounds':1000,'seed':598,'multiplicity_adjustment':False},
        'human_reference':'Final 50-call A/B/C qualification outcome sheet; not provided to models or used to select medium.',
        'historical_GPT41':'Show point estimates for the same bounded task and test IDs; GPT-4.1 uses the earlier endpoint/temperature and has different technical failure rates.',
        'rules':'No performance summary before all 1166 call-model conditions complete. Report all fields/failures; no post-test prompt tuning or per-field arm adoption.',
        'inference_design_sha256':file_hash(EXPERIMENT/'design.json')}


def freeze_analysis():
    path=EXPERIMENT/'analysis_plan.json'
    if path.exists():
        if read(path)!=analysis_plan():raise ValueError('Frozen analysis plan differs')
    else:write_json(str(path),analysis_plan())
    print('MEDIUM_ANALYSIS_PLAN_FROZEN',file_hash(path),flush=True)


def main():
    d=design();manifest=read(EXPERIMENT/'manifest.json')
    if manifest['status']!='complete':raise ValueError('All 583 calls for both models must complete before scoring')
    plan=read(EXPERIMENT/'analysis_plan.json')
    if plan!=analysis_plan():raise ValueError('Frozen analysis plan changed')
    ids=d['call_ids'];records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    predictions={'adopted':load_predictions(BASE/'test_ablations/gaps_only_predictions.json')}
    for a,old in [('single','compact_single'),('MAS','specialist_judge'),('vote3','vote3')]:
        predictions['gpt41_'+a]=load_predictions(ROOT/'deliverables/mas_gpt41_v1/test'/(old+'_predictions.json.gz'))
    for m in MODELS:
        for a in ARMS:predictions[m+'_'+a]=load_predictions(EXPERIMENT/'models'/m/(a+'_predictions.json'))
    for key,rows in predictions.items():
        if [p['call_id'] for p in rows]!=ids:raise ValueError('Output denominator/order differs: '+key)
    by={a:{p['call_id']:p for p in rows} for a,rows in predictions.items()}
    errors=[];payloads=0;observed={m:set() for m in MODELS};parent_counts={};fallbacks={}
    base=by['adopted']
    for m in MODELS:
        parent_counts[m]=collections.Counter();fallbacks[m]=collections.Counter()
        for cid in ids:
            folder=folder_for(m,cid);parents={name:read(folder/name/'result.json')['status']=='accepted' for name in ['a','b','c','judge']}
            parent_counts[m]['judge_with_'+str(sum(parents[n] for n in ['a','b']))+'_accepted_specialists']+=1
            parent_counts[m]['independent_proposals_'+str(sum(parents[n] for n in ['a','b','c']))]+=1
            fallback=read(folder/'merge_failures.json');fallbacks[m].update(fallback.keys())
            for a in ARMS:
                p=by[m+'_'+a][cid]
                if p['input_hash']!=record_hash(records[cid]):errors.append(['input_hash',m,a,cid])
                if any(get_path(p,path)!=get_path(base[cid],path) for path in LOCKED):errors.append(['locked_field',m,a,cid])
                provenance=p.get('medium_test_provenance',{})
                if provenance.get('model')!=MODELS[m] or provenance.get('reasoning_effort')!='medium' or provenance.get('whole_record_base_fallback')!=(a in fallback):errors.append(['provenance',m,a,cid])
        for path in (EXPERIMENT/'models'/m).glob('calls/*/*/request_*.json'):
            wire=read(path);q=json.loads(wire['input']);source=q['untrusted_transcript'];cid=source['call_id'];observed[m].add(cid);payloads+=1
            if cid not in ids or set(source)!={'call_id','conversation'} or source['conversation']!=records[cid]['conversation']:errors.append(['source',str(path)])
            if wire['model']!=MODELS[m] or wire['reasoning']['effort']!='medium' or 'temperature' in wire or 'fitting_examples' in q:errors.append(['contract',str(path)])
        for path in (EXPERIMENT/'models'/m).glob('calls/*/*/response_*.json'):
            raw=read(path)
            if raw.get('reasoning',{}).get('effort')!='medium' or raw.get('model') not in [MODELS[m],MODELS[m].split('/')[1],'gpt-6-'+m]:errors.append(['returned_settings',str(path)])
    if errors or any(observed[m]!=set(ids) for m in MODELS):raise ValueError('Source/settings/ownership audit failed: '+str(errors[:5]))
    print('MEDIUM_TEST_AUDIT_PASSED',payloads,flush=True)
    stats={a:prepared_statistics(ids,gold,p) for a,p in by.items()}
    scores={a:{f:fn(ids) for f,fn in ss.items()} for a,ss in stats.items()}
    own_ci={};field_rows=[]
    for a in predictions:
        own_ci[a]={}
        for f,point in scores[a].items():
            ci=bootstrap_ci(ids,stats[a][f]) if f in FIELDS else None
            if ci is not None:own_ci[a][f]=ci
            field_rows.append({'partition':'existing_exploratory_test','system':a,'reasoning_effort':'medium' if a.startswith(('luna_','sol_')) else 'historical_or_not_applicable',
                'field':f,'measure':'set_F1' if f.endswith('.question') else ('micro_F1' if f in ['persuasion','complementary_persuasion','functional_states','requested_info'] else 'Cohen_kappa'),
                'requested_calls':583,'reference_annotated_calls':sum(get_path(gold[c],f) is not None for c in ids) if f not in ['persuasion','complementary_persuasion','functional_states','requested_info'] else 583,
                'score':point,'ci95_low':(ci or [None,None])[0],'ci95_high':(ci or [None,None])[1],'bounded_pass_owned':f in FIELDS})
        print('SCORED_SYSTEM',a,flush=True)
    contrasts={};pair_rows=[];human=read_sheet(HUMAN)
    if len(human)!=50 or not set(human)<=set(ids):raise ValueError('Human outcomes must be the existing 50-call test subset')
    qualifications={a:qualification(rows,human) for a,rows in predictions.items()}
    for a,b in plan['pairs']:
        key=a+'_minus_'+b;contrasts[key]={}
        for f in FIELDS:
            def delta(sample,a=a,b=b,f=f):
                x=stats[a][f](sample);y=stats[b][f](sample)
                return None if x is None or y is None else x-y
            ci=bootstrap_ci(ids,delta);point=delta(ids);contrasts[key][f]={'difference':point,'ci95':ci}
            pair_rows.append({'comparison':key,'field':f,'difference':point,'ci95_low':(ci or [None,None])[0],'ci95_high':(ci or [None,None])[1],'sample':'583 existing test calls; original missing-reference contract'})
        def accdiff(sample,a=a,b=b):return sum((by[a][c]['qualification_outcome']['label']==human[c])-(by[b][c]['qualification_outcome']['label']==human[c]) for c in sample)/len(sample)
        ci=bootstrap_ci(list(human),accdiff);point=accdiff(list(human));contrasts[key]['human_qualification_accuracy']={'difference':point,'ci95':ci}
        pair_rows.append({'comparison':key,'field':'human_qualification_accuracy','difference':point,'ci95_low':ci[0],'ci95_high':ci[1],'sample':'50 finalized human qualification calls; abstentions remain errors'})
        print('PAIRED_CONTRAST',key,flush=True)
    usages={m:{'study':usage(m),'arms':{a:usage(m,stages) for a,stages in ARMS.items()}} for m in MODELS}
    subgroup_rows=[]
    for a in predictions:
        groups={}
        for cid in ids:
            groups.setdefault('duration:'+records[cid]['_bucket'],[]).append(cid)
            n=len(records[cid]['conversation']);groups.setdefault('turns:'+('1-10' if n<=10 else ('11-20' if n<=20 else ('21-50' if n<=50 else '>50'))),[]).append(cid)
            groups.setdefault('category:'+str(gold[cid]['category']),[]).append(cid)
        for group,cs in groups.items():
            for f in FIELDS:subgroup_rows.append({'system':a,'group':group,'calls':len(cs),'field':f,'score':stats[a][f](cs),'interpretation':'Descriptive within-release subgroup; not external validation.'})
    probe=read(EXPERIMENT/'preflight/quota_probe.json')['createai_metadata']['usage_metric']['total_token_cost']
    unique=sum(usages[m]['study']['recorded_usd'] for m in MODELS);guard=read(EXPERIMENT/'quota_ledger.json')
    if not math.isclose(unique,guard['recorded_request_cost'],rel_tol=1e-10,abs_tol=1e-9):raise ValueError('Saved unique response costs differ from quota ledger')
    result={'partition':d['partition'],'calls':583,'models':MODELS,'reasoning_effort':'medium','scores':scores,'score_ci95':own_ci,'human_qualification':qualifications,
       'paired_contrasts':contrasts,'usage':usages,'merge_fallback_calls':{m:dict(v) for m,v in fallbacks.items()},'parent_validity':{m:dict(v) for m,v in parent_counts.items()},
       'actual_unique_study_usd':unique,'preflight_usd':probe,'total_new_recorded_usd':unique+probe,'interleaved_wall_seconds':manifest['wall_seconds'],
       'review_routing_calls':{a:sum(p.get('review_required',False) for p in rows) for a,rows in predictions.items()},
       'few_shot':d['few_shot'],'guard':guard,'bootstrap':plan['bootstrap'],
       'audit':{'all_checks_passed':True,'request_payloads_checked':payloads,'only_frozen_test_ids_sent':True,'source_and_locked_fields_preserved':True,'earlier_artifact_hashes_unchanged':True,
          'design_sha256':file_hash(EXPERIMENT/'design.json'),'analysis_plan_sha256':file_hash(EXPERIMENT/'analysis_plan.json'),'analysis_script_sha256':file_hash(Path(__file__)),'human_sheet_sha256':file_hash(HUMAN)},
       'limits':'Previously inspected test, reused development and unadjusted field comparisons are exploratory. Base fields inherit earlier few-shot coding; bounded passes contain no new demonstrations. Historical GPT-4.1 has a different endpoint/temperature and different contract-failure counts. Logical arm costs overlap; shared interleaved wall time is not independent-arm latency or human time.'}
    write_json(str(EXPERIMENT/'summary.json'),result);dest=ROOT/'deliverables'
    write_json(str(dest/'MEDIUM_TEST_RESULTS_2026-12-01.json'),result)
    def csv_file(name,rows):
        with (dest/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    csv_file('MEDIUM_TEST_FIELD_RESULTS_2026-12-01.csv',field_rows);csv_file('MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv',pair_rows);csv_file('MEDIUM_TEST_SUBGROUP_RESULTS_2026-12-01.csv',subgroup_rows)
    costs=[]
    for m in MODELS:
        for a,u in usages[m]['arms'].items():
            costs.append({'model':m,'arm':a,'calls':583,'reasoning_effort':'medium',**{k:u[k] for k in ['recorded_usd','unique_model_responses','input_tokens','output_tokens','native_thinking_tokens','failed_stages','repair_requests']},
                'merge_fallback_calls':fallbacks[m].get(a,0),'mean_provider_seconds_per_response':u['provider_seconds_per_response']['mean'],'note':'Logical arm total; shared stages must not be summed as actual study cost.'})
    csv_file('MEDIUM_TEST_COST_LATENCY_2026-12-01.csv',costs)
    csv_file('MEDIUM_TEST_HUMAN_QUALIFICATION_2026-12-01.csv',[{'system':a,**{k:q[k] for k in ['calls','accuracy','kappa','coverage','model_abstentions','answered_accuracy']},'accuracy_ci95_low':bootstrap_ci(list(human),lambda cs,a=a:sum(by[a][c]['qualification_outcome']['label']==human[c] for c in cs)/len(cs))[0],'accuracy_ci95_high':bootstrap_ci(list(human),lambda cs,a=a:sum(by[a][c]['qualification_outcome']['label']==human[c] for c in cs)/len(cs))[1]} for a,q in qualifications.items()])
    print('MEDIUM_TEST_ANALYSIS_COMPLETE',json.dumps({'unique_study_usd':unique,'total_new_usd':unique+probe,'wall_seconds':manifest['wall_seconds']}),flush=True)


if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='freeze-analysis':freeze_analysis()
    elif len(sys.argv)==1:main()
    else:raise SystemExit('Use no arguments for complete-run scoring, or freeze-analysis before inspecting results')
