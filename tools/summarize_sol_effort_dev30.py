"""Score only the frozen paired Sol development pilot; report actual cost/time."""
import collections
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import load_records,write_json,file_hash
from coding.labels import normalize_codes
from coding.agreement import bootstrap_ci
from tools.evaluate_reviewed_results import prepared_statistics
from tools.run_sol_effort_dev30 import EXPERIMENT,ROOT,BASE,ARMS,SELECT_FIELDS,design,read

FIELDS=SELECT_FIELDS+['hook_phase.qualification.question']
NAMES=['Category kappa','Topic kappa','Consent kappa','Transfer-intent kappa','Transfer-success kappa','Name-disclosure kappa','Qualification-question F1']


def percentiles(xs):
    xs=sorted(xs)
    return {'mean':statistics.mean(xs),'median':statistics.median(xs),'p95':xs[max(0,math.ceil(.95*len(xs))-1)]} if xs else None


def usage(effort,stages=None):
    folder=EXPERIMENT/'conditions'/effort;seen={};latencies=[];failed=[];results=[]
    for p in folder.glob('calls/*/*/response_*.json'):
        if stages is not None and p.parent.name not in stages:continue
        raw=read(p);meta=raw.get('createai_metadata',{});key=meta.get('query_id',str(p))
        if key in seen:
            if raw!=seen[key][1]:raise ValueError('Conflicting replay envelopes')
        else:seen[key]=(p,raw)
    for p in folder.glob('calls/*/*/result.json'):
        if stages is not None and p.parent.name not in stages:continue
        r=read(p);results.append(r)
        if r['status']=='failed':failed.append(r['reason'])
    us=[raw['createai_metadata']['usage_metric'] for _,raw in seen.values()]
    latencies=[raw['createai_metadata']['time_query'] for _,raw in seen.values() if type(raw['createai_metadata'].get('time_query')) in [float,int]]
    return {'unique_model_responses':len(us),'recorded_usd':sum(u['total_token_cost'] for u in us),
        'input_tokens':sum(u['input_token_count'] for u in us),'output_tokens':sum(u['output_token_count'] for u in us),
        'total_tokens':sum(u['total_token_count'] for u in us),
        'reported_thinking_tokens':sum(u.get('output_token_details',{}).get('thinking_tokens',0) for u in us),
        'provider_seconds_per_response':percentiles(latencies),
        'total_network_seconds':sum(r.get('network_seconds',0) for r in results),
        'logical_stages':len(results),'accepted_stages':sum(r['status']=='accepted' for r in results),
        'first_pass_accepted':sum(r['status']=='accepted' and r['attempts']==1 for r in results),
        'repair_requests':sum(r['attempts']-1 for r in results),'failed_stages':len(failed),
        'failure_reasons':dict(collections.Counter(failed))}


def main():
    d=design();manifest=read(EXPERIMENT/'manifest.json')
    if manifest['status']!='complete':raise ValueError('All 30 calls in both conditions must complete before scoring')
    ids=d['call_ids'];records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    predictions={};stats={};scores={};usages={};fallbacks={};errors=[];observed_calls=set();requests=0
    base_rows=read(BASE/'dev_ablations/gaps_only_predictions.json')['predictions'];base={p['call_id']:p for p in base_rows if p['call_id'] in ids}
    locked=['caller_utterances','execution','exists','only_greeting_turns','organization']
    from coding.mas import get_path
    paths=['caller_utterances','hook_phase.execution','hook_phase.exists','hook_phase.only_greeting_turns','hook_phase.caller_identification.organization']
    for effort in d['conditions']:
        stats[effort]={};scores[effort]={};usages[effort]={'study':usage(effort),'arms':{a:usage(effort,s) for a,s in ARMS.items()}};fallbacks[effort]={}
        for arm in ARMS:
            rows=read(EXPERIMENT/'conditions'/effort/(arm+'_predictions.json'))['predictions']
            if [p['call_id'] for p in rows]!=ids:raise ValueError('Denominator/order mismatch')
            by={p['call_id']:p for p in rows};predictions[effort,arm]=by;stats[effort][arm]=prepared_statistics(ids,gold,by)
            scores[effort][arm]={f:stats[effort][arm][f](ids) for f in stats[effort][arm]}
            fallbacks[effort][arm]=sum(arm in read(p) for p in (EXPERIMENT/'conditions'/effort).glob('calls/*/merge_failures.json'))
            for cid,p in by.items():
                for path in paths:
                    if get_path(p,path)!=get_path(base[cid],path):errors.append([effort,arm,cid,path])
        for p in (EXPERIMENT/'conditions'/effort).glob('calls/*/*/request_*.json'):
            wire=read(p);q=json.loads(wire['input']);source=q['untrusted_transcript'];cid=source['call_id'];observed_calls.add(cid);requests+=1
            if cid not in ids or set(source)!={'call_id','conversation'} or source['conversation']!=records[cid]['conversation']:
                errors.append(['source',str(p)])
            if wire['reasoning']['effort']!=effort or 'temperature' in wire:errors.append(['reasoning',str(p)])
        for p in (EXPERIMENT/'conditions'/effort).glob('calls/*/*/response_*.json'):
            raw=read(p)
            if raw.get('reasoning',{}).get('effort')!=effort:errors.append(['returned_effort',str(p)])
            if raw.get('model') not in ['openai/gpt6_sol','gpt6_sol','gpt-6-sol']:errors.append(['returned_model',str(p)])
    if any(file_hash(ROOT/p)!=h for p,h in d['previous_experiment_hashes'].items()):raise ValueError('Previous experiment artifacts changed')
    if errors:raise ValueError('Source/ownership/reasoning audit failed: '+str(errors[:5]))
    diffs={};arm_contrasts={}
    for arm in ARMS:
        diffs[arm]={}
        for f in FIELDS:
            def difference(sample,arm=arm,f=f):
                a=stats['high'][arm][f](sample);b=stats['medium'][arm][f](sample)
                return None if a is None or b is None else a-b
            diffs[arm][f]={'high_minus_medium':difference(ids),'ci95':bootstrap_ci(ids,difference)}
    for effort in d['conditions']:
        arm_contrasts[effort]={}
        for control in ['single','vote3']:
            arm_contrasts[effort]['MAS_minus_'+control]={}
            for f in FIELDS:
                def difference(sample,effort=effort,control=control,f=f):
                    a=stats[effort]['MAS'][f](sample);b=stats[effort][control][f](sample)
                    return None if a is None or b is None else a-b
                arm_contrasts[effort]['MAS_minus_'+control][f]={'difference':difference(ids),'ci95':bootstrap_ci(ids,difference)}
    probes=[read(p) for p in (EXPERIMENT/'preflight').glob('responses_*.json')]
    probe_cost=sum(x['createai_metadata']['usage_metric']['total_token_cost'] for x in probes)
    actual=sum(usages[e]['study']['recorded_usd'] for e in d['conditions'])
    # No test reference is scored: read only the old frozen test manifest hash for preservation.
    old=ROOT/'runs/agent/mas_20261130_v2';old_audit=read(old/'provenance_audit.json')
    test_unchanged=file_hash(old/'test_run/manifest.json')==old_audit['partitions']['test']['manifest_sha256']
    if not test_unchanged:raise ValueError('Existing test manifest changed')
    result={'partition':'development_only','calls_per_condition':30,'conditions':d['conditions'],'model':d['model'],
        'metric_reference_denominators':{f:sum(get_path(gold[c],f) is not None for c in ids) for f in FIELDS},
        'scores':scores,'high_minus_medium':diffs,'MAS_minus_controls':arm_contrasts,'usage':usages,'whole_record_merge_fallbacks':fallbacks,
        'actual_unique_study_usd':actual,'preflight_usd':probe_cost,'total_new_recorded_usd':actual+probe_cost,
        'actual_interleaved_study_wall_seconds':manifest['wall_seconds'],
        'latency_note':'Per-response provider time is measured; logical arms share stages and interleaved conditions do not have independently measured wall times.',
        'qualification_outcome_note':'No human outcome accuracy is available on these 30 development calls; the human test subset was not used.',
        'guard':read(EXPERIMENT/'quota_ledger.json'),
        'audit':{'source_ownership_reasoning_checks_passed':True,'request_payloads_checked':requests,'only_sample_call_ids_sent':observed_calls==set(ids),'old_test_manifest_unchanged':test_unchanged,'design_sha256':file_hash(EXPERIMENT/'design.json'),'analysis_sha256':file_hash(Path(__file__))}}
    write_json(str(EXPERIMENT/'summary.json'),result)
    dest=ROOT/'deliverables';write_json(str(dest/'SOL_DEV30_MEDIUM_HIGH_2026-12-01.json'),result)
    rows=[]
    for effort in d['conditions']:
        for arm in ARMS:
            for name,f in zip(NAMES,FIELDS):
                pair=diffs[arm][f];ci=pair['ci95'] or [None,None]
                rows.append({'partition':'development','calls':30,'reasoning_effort':effort,'arm':arm,'measure':name,'reference_annotated_calls':sum(get_path(gold[c],f) is not None for c in ids),'score':scores[effort][arm][f],
                    'high_minus_medium':pair['high_minus_medium'],'paired_ci95_low':ci[0],'paired_ci95_high':ci[1]})
    with (dest/'SOL_DEV30_FIELD_RESULTS_2026-12-01.csv').open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
    rows=[]
    for effort in d['conditions']:
        for arm,u in usages[effort]['arms'].items():
            lat=u['provider_seconds_per_response'] or {}
            rows.append({'reasoning_effort':effort,'arm':arm,'calls':30,'logical_stages_per_call':len(ARMS[arm]),
                **{k:u[k] for k in ['unique_model_responses','recorded_usd','input_tokens','output_tokens','reported_thinking_tokens','failed_stages','repair_requests']},
                'mean_provider_seconds_per_response':lat.get('mean'),'p95_provider_seconds_per_response':lat.get('p95'),
                'whole_record_merge_fallbacks':fallbacks[effort][arm]})
    with (dest/'SOL_DEV30_COST_LATENCY_2026-12-01.csv').open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
    print('SOL_DEV30_ANALYSIS_COMPLETE',json.dumps({'actual_new_usd':actual+probe_cost,'wall_seconds':manifest['wall_seconds'],'requests_checked':requests}),flush=True)


if __name__=='__main__':main()
