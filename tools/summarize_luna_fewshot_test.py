"""Analyze the frozen complete few-shot test extension; historical controls remain unchanged."""
import collections
import csv
import gzip
import json
import math
import random
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import load_records,record_hash,file_hash,write_json
from coding.labels import normalize_codes,CATEGORIES
from coding.mas import get_path
from coding.qual_kit import read_sheet
from coding.fewshot_call_examples import bank_hash
from tools.evaluate_reviewed_results import prepared_statistics,qualification
from tools.summarize_luna_fewshot_dev80 import categorical_statistic,distribution,interval
from tools.run_luna_fewshot_test import ROOT,EXPERIMENT,BASE,ARMS,LOCKED,design,read,folder_for

DEST=ROOT/'deliverables';PREFIX='LUNA_FEWSHOT_TEST_2026-12-01'


def load(path):
    path=Path(path);raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)


def write_csv(suffix,rows):
    with (DEST/(PREFIX+'_'+suffix+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n');w.writeheader();w.writerows(rows)


def usage(stages=None):
    seen={};results=[]
    for p in (EXPERIMENT/'conditions/shared_8_examples').glob('calls/*/*/response_*.json'):
        if stages is not None and p.parent.name not in stages:continue
        raw=read(p);key=raw['createai_metadata']['query_id']
        if key in seen and raw!=seen[key]:raise ValueError('Conflicting provider response ID')
        seen[key]=raw
    for p in (EXPERIMENT/'conditions/shared_8_examples').glob('calls/*/*/result.json'):
        if stages is None or p.parent.name in stages:results.append(read(p))
    us=[r['createai_metadata']['usage_metric'] for r in seen.values()];ts=sorted(r['createai_metadata']['time_query'] for r in seen.values())
    return {'unique_model_responses':len(us),'recorded_usd':sum(u['total_token_cost'] for u in us),'input_tokens':sum(u['input_token_count'] for u in us),'output_tokens':sum(u['output_token_count'] for u in us),'native_thinking_tokens':sum(u.get('output_token_details',{}).get('thinking_tokens',0) for u in us),'mean_provider_seconds_per_response':statistics.mean(ts) if ts else None,'p95_provider_seconds_per_response':ts[max(0,math.ceil(.95*len(ts))-1)] if ts else None,'logical_stages':len(results),'accepted_stages':sum(r['status']=='accepted' for r in results),'failed_stages':sum(r['status']=='failed' for r in results),'repair_requests':sum(r['attempts']-1 for r in results),'failure_reasons':dict(collections.Counter(r['reason'] for r in results if r['status']=='failed'))}


def text_overlap(bank,records,ids):
    def normalized(cid,caller_only=False):
        turns=records[cid]['conversation']
        if caller_only:turns=[t for t in turns if t['role']=='user']
        return ' '.join(' '.join(t['content'].split()) for t in turns).casefold()
    result={}
    for key,caller_only in [('full_two_speaker',False),('caller_only',True)]:
        matches=[]
        for demo in bank['call_ids']:
            content=normalized(demo,caller_only)
            if content:
                matches += [{'demonstration_id':demo,'test_call_id':cid} for cid in ids if normalized(cid,caller_only)==content]
        result[key+'_normalized_exact_matches']=matches
    result['rule']='Casefold and collapse whitespace; an exact-text audit does not establish campaign independence.'
    return result


def main():
    d=design();m=read(EXPERIMENT/'manifest.json')
    if m['status']!='complete':raise ValueError('Complete all 583 test calls before scoring')
    plan=read(EXPERIMENT/'analysis_plan.json')
    if plan['inference_design_sha256']!=file_hash(EXPERIMENT/'design.json') or file_hash(ROOT/plan['human_sheet'])!=plan['human_sheet_sha256']:raise ValueError('Frozen analysis inputs changed')
    ids=d['call_ids'];records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids};bank=read(EXPERIMENT/'examples.json')
    if bank_hash(bank['examples'])!=d['examples_sha256']:raise ValueError('Bank changed')
    for e in bank['examples']:
        cid=e['demonstration_id'];g=normalize_codes(cid,records[cid]['codes'])
        if e['input']!={'call_id':cid,'conversation':records[cid]['conversation']} or e['released_labels']!={'category':g['category'],'consent':g['hook_phase']['consent']}:raise ValueError('Demonstration source changed')
    rows={}
    for a in ARMS:
        rows['historical_'+a]=load(DEST/'medium_test_v4/luna'/(a+'_predictions.json.gz'))['predictions']
        rows['fewshot_'+a]=load(EXPERIMENT/'conditions/shared_8_examples'/(a+'_predictions.json'))['predictions']
    base={p['call_id']:p for p in load(BASE/'test_ablations/gaps_only_predictions.json')['predictions']}
    audit={'all_checks_passed':False,'request_payloads_checked':0};errors=[];observed=set();vote_retention={'category':0,'hook_phase.consent':0};fallbacks=collections.Counter()
    for cid in ids:
        folder=folder_for('shared_8_examples',cid);failures=read(folder/'merge_failures.json');fallbacks.update(failures.keys())
        props=[read(folder/n/'result.json').get('output') for n in ['a','b','c']]
        for field,key in [('category','category'),('hook_phase.consent','consent')]:
            counts=collections.Counter(json.dumps(p['labels'][key]) for p in props if p is not None)
            if max(counts.values(),default=0)<2:vote_retention[field]+=1
    for system,rr in rows.items():
        if [p['call_id'] for p in rr]!=ids:raise ValueError('Prediction coverage/order differs: '+system)
        for p in rr:
            cid=p['call_id']
            if p['input_hash']!=record_hash(records[cid]) or any(get_path(p,k)!=get_path(base[cid],k) for k in LOCKED):errors.append(['source/locked',system,cid])
            if system.startswith('fewshot_'):
                meta=p.get('fewshot_test_provenance',{})
                if meta.get('examples_sha256')!=d['examples_sha256'] or meta.get('demonstration_count')!=8 or meta.get('model')!='openai/gpt6_luna' or meta.get('reasoning_effort')!='medium':errors.append(['provenance',system,cid])
    for p in (EXPERIMENT/'conditions/shared_8_examples').glob('calls/*/*/request_*.json'):
        wire=read(p);q=json.loads(wire['input']);src=q['untrusted_transcript'];cid=src['call_id'];observed.add(cid);audit['request_payloads_checked']+=1
        if cid not in ids or src!={'call_id':cid,'conversation':records[cid]['conversation']} or q.get('category_consent_demonstrations')!=bank['examples']:errors.append(['target/demo',str(p)])
        if wire['model']!='openai/gpt6_luna' or wire['reasoning']['effort']!='medium' or 'temperature' in wire:errors.append(['request_settings',str(p)])
    for p in (EXPERIMENT/'conditions/shared_8_examples').glob('calls/*/*/response_*.json'):
        raw=read(p)
        if raw.get('reasoning',{}).get('effort')!='medium' or raw.get('model') not in ['openai/gpt6_luna','gpt6_luna','gpt-6-luna']:errors.append(['returned_settings',str(p)])
    if errors or observed!=set(ids):raise ValueError('Audit failed: '+str(errors[:5]))
    print('FEWSHOT_TEST_AUDIT_PASSED',audit['request_payloads_checked'],flush=True)
    by={k:{p['call_id']:p for p in rr} for k,rr in rows.items()};stats={k:prepared_statistics(ids,gold,p) for k,p in by.items()};scores={k:{f:fn(ids) for f,fn in st.items()} for k,st in stats.items()}
    rng=random.Random(598);samples=[[rng.choice(ids) for _ in ids] for _ in range(plan['bootstrap']['rounds'])]
    primary={};functions={};primary_rows=[];classes_rows=[];confusion_rows=[];field_rows=[]
    for system in rows:
        primary[system]={};functions[system]={}
        for field,metrics in plan['primary'].items():
            pairs={c:(get_path(gold[c],field),get_path(by[system][c],field)) for c in ids};classes=sorted({g for g,p in pairs.values() if g is not None});dist=distribution(pairs,CATEGORIES if field=='category' else ['yes','no'])
            data={'distribution':dist,'metrics':{}};functions[system][field]={}
            for metric in metrics:
                fn=categorical_statistic(pairs,classes,metric);functions[system][field][metric]=fn;data['metrics'][metric]=interval(ids,fn,samples)
            primary[system][field]=data
            primary_rows.append({'system':system,'field':field,'requested_calls':583,'reference_calls':sum(g is not None for g,p in pairs.values()),**{metric:v['value'] for metric,v in data['metrics'].items()},**{k:(sum(row['abstain'] for row in dist['confusion_rows_reference_columns_model'].values()) if k=='abstentions' else dist.get(k)) for k in ['true_positives','true_negatives','false_positives','false_negatives','abstentions']}})
            for label,v in dist['per_class'].items():classes_rows.append({'system':system,'field':field,'label':label,**v})
            for g,row in dist['confusion_rows_reference_columns_model'].items():
                for p,n in row.items():confusion_rows.append({'system':system,'field':field,'reference_label':g,'model_label':p,'calls':n})
        for field,value in scores[system].items():
            ci=interval(ids,stats[system][field],samples) if field in plan['secondary_fields'] else None
            field_rows.append({'system':system,'field':field,'measure':'set_F1' if field.endswith('.question') else ('micro_F1' if field in ['persuasion','complementary_persuasion','functional_states','requested_info'] else 'Cohen_kappa'),'requested_calls':583,'reference_annotated_calls':583 if field in ['persuasion','complementary_persuasion','functional_states','requested_info','hook_phase.qualification.question'] else sum(get_path(gold[c],field) is not None for c in ids),'score':value,'ci95_low':ci['ci95'][0] if ci and ci['ci95'] else None,'ci95_high':ci['ci95'][1] if ci and ci['ci95'] else None,'bounded_pass_owned':field in plan['primary'] or field in plan['secondary_fields'],'note':'Primary-field intervals are in the result JSON; locked-field scores inherit the saved base.'})
        print('FEWSHOT_TEST_SCORED',system,flush=True)
    human=read_sheet(ROOT/plan['human_sheet']);hids=list(human)
    if len(human)!=50 or not set(human)<=set(ids):raise ValueError('Human subset changed')
    qualifications={k:qualification(rr,human) for k,rr in rows.items()};hrng=random.Random(598);hsamples=[[hrng.choice(hids) for _ in hids] for _ in samples]
    contrasts={};paired_rows=[]
    for a,b in plan['pairs']:
        key=a+'_minus_'+b;contrasts[key]={}
        for field,metrics in {**plan['primary'],**{f:['existing_contract_score'] for f in plan['secondary_fields']},'human_qualification_accuracy':['accuracy']}.items():
            contrasts[key][field]={}
            for metric in metrics:
                if field=='human_qualification_accuracy':
                    def delta(cs,a=a,b=b):return sum((by[a][c]['qualification_outcome']['label']==human[c])-(by[b][c]['qualification_outcome']['label']==human[c]) for c in cs)/len(cs)
                elif metric=='existing_contract_score':
                    def delta(cs,a=a,b=b,field=field):
                        x=stats[a][field](cs);y=stats[b][field](cs);return None if x is None or y is None else x-y
                else:
                    def delta(cs,a=a,b=b,field=field,metric=metric):
                        x=functions[a][field][metric](cs);y=functions[b][field][metric](cs);return None if x is None or y is None else x-y
                r=interval(hids if field=='human_qualification_accuracy' else ids,delta,hsamples if field=='human_qualification_accuracy' else samples);contrasts[key][field][metric]=r
                paired_rows.append({'comparison':key,'field':field,'metric':metric,'difference':r['value'],'ci95_low':(r['ci95'] or [None,None])[0],'ci95_high':(r['ci95'] or [None,None])[1],'bootstrap_valid_rounds':r['bootstrap_valid_rounds'],'bootstrap_undefined_rounds':r['bootstrap_undefined_rounds'],'reference':'50 finalized human outcomes' if field=='human_qualification_accuracy' else '583 existing test calls; annotated reference denominator'})
        print('FEWSHOT_TEST_PAIRED',key,flush=True)
    us={'study':usage(),'arms':{a:usage(stages) for a,stages in ARMS.items()}};guard=read(EXPERIMENT/'quota_ledger.json');probe=read(EXPERIMENT/'preflight/quota_probe.json')['createai_metadata']['usage_metric']['total_token_cost']
    if not math.isclose(us['study']['recorded_usd'],guard['recorded_request_cost'],abs_tol=1e-9):raise ValueError('Usage ledger differs')
    audit.update(all_checks_passed=True,only_frozen_test_ids_sent=True,exact_development_bank_in_all_roles=True,no_new_human_labels=True,prior_artifacts_unchanged=True,source_and_locked_fields_preserved=True,design_sha256=file_hash(EXPERIMENT/'design.json'),analysis_plan_sha256=file_hash(EXPERIMENT/'analysis_plan.json'),analysis_script_sha256=file_hash(Path(__file__)))
    result={'partition':d['partition'],'calls':583,'model':d['model'],'reasoning_effort':'medium','primary':primary,'scores':scores,'paired_contrasts':contrasts,'human_qualification':qualifications,'usage':us,'merge_fallback_calls':dict(fallbacks),'vote_no_majority_base_retention_counts':vote_retention,'demonstration_text_overlap_audit':text_overlap(bank,records,ids),'demonstration_bank_sha256':bank['examples_sha256'],'demonstration_ids':bank['call_ids'],'actual_unique_study_usd':us['study']['recorded_usd'],'preflight_usd':probe,'total_new_recorded_usd':us['study']['recorded_usd']+probe,'shared_wall_seconds':m['wall_seconds'],'guard':guard,'audit':audit,'bootstrap':plan['bootstrap'],'human_sheet_sha256':plan['human_sheet_sha256'],'comparison':d['control'],'limits':'Previously inspected test; one stochastic run; historical no-example controls differ in service window/common example-contract wording. Exploratory, unadjusted intervals. Fixed-bank development selection precedes this test. No test-guided prompt changes or per-field pipeline adoption; no fresh independent holdout. Turn/excluded fields inherit the saved adopted base. Missing references excluded as declared; vote ties and failed stages can retain the common base.'}
    write_json(str(EXPERIMENT/'summary.json'),result);write_json(str(DEST/(PREFIX+'.json')),result)
    write_csv('PRIMARY',primary_rows);write_csv('CLASS_METRICS',classes_rows);write_csv('CONFUSION',confusion_rows);write_csv('FIELD_RESULTS',field_rows);write_csv('PAIRED',paired_rows)
    write_csv('COST',[{'arm':a,'calls':583,**u,'note':'Logical arm costs overlap; do not sum as unique experiment cost.'} for a,u in us['arms'].items()])
    hrows=[];hc=[]
    for system,q in qualifications.items():
        ci=interval(hids,lambda cs,system=system:sum(by[system][c]['qualification_outcome']['label']==human[c] for c in cs)/len(cs),hsamples)
        hrows.append({'system':system,**{k:q[k] for k in ['calls','accuracy','kappa','coverage','model_abstentions','answered_accuracy']},'accuracy_ci95_low':ci['ci95'][0],'accuracy_ci95_high':ci['ci95'][1]})
        for g,row in q['confusion_rows_human_columns_model'].items():
            for p,n in row.items():hc.append({'system':system,'human_label':g,'model_label':p,'calls':n})
    write_csv('HUMAN_QUALIFICATION',hrows);write_csv('HUMAN_CONFUSION',hc)
    print('FEWSHOT_TEST_ANALYSIS_COMPLETE',json.dumps({'new_usd':result['total_new_recorded_usd'],'calls':583,'paired_rows':len(paired_rows)}),flush=True)


if __name__=='__main__':main()
