"""Paired development-only few-shot analysis with explicit rare-positive uncertainty."""
import collections
import csv
import json
import math
import random
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import load_records,record_hash,file_hash,write_json
from coding.labels import normalize_codes,CATEGORIES
from coding.agreement import kappa
from coding.mas import get_path
from coding.fewshot_call_examples import bank_hash
from tools.evaluate_reviewed_results import prepared_statistics
from tools.run_luna_fewshot_dev80 import ROOT,EXPERIMENT,BASE,ARMS,CONDITIONS,LOCKED,SELECT_FIELDS,design,read,folder_for

PRIMARY={'category':['kappa','accuracy','balanced_accuracy','recall:telemarketing','recall:vishing_gov','precision:telemarketing','precision:vishing_gov'],
         'hook_phase.consent':['kappa','accuracy','balanced_accuracy','recall:yes','recall:no','precision:yes','precision:no','false_positive_rate','false_negative_rate']}
SECONDARY=[f for f in SELECT_FIELDS+['hook_phase.qualification.question'] if f not in PRIMARY]


def categorical_statistic(pairs,classes,metric):
    def statistic(sample):
        rows=[pairs[c] for c in sample if pairs[c][0] is not None]
        if not rows:return None
        if metric=='kappa':return kappa([g for g,p in rows],[p for g,p in rows])
        if metric=='accuracy':return sum(g==p for g,p in rows)/len(rows)
        if metric=='balanced_accuracy':
            if any(not any(g==label for g,p in rows) for label in classes):return None
            return sum(sum(g==p==label for g,p in rows)/sum(g==label for g,p in rows) for label in classes)/len(classes)
        if metric.startswith('recall:'):
            label=metric.split(':',1)[1];n=sum(g==label for g,p in rows)
            return sum(g==p==label for g,p in rows)/n if n else None
        if metric.startswith('precision:'):
            label=metric.split(':',1)[1];n=sum(p==label for g,p in rows)
            return sum(g==p==label for g,p in rows)/n if n else None
        if metric=='false_positive_rate':
            n=sum(g=='no' for g,p in rows);return sum(g=='no' and p=='yes' for g,p in rows)/n if n else None
        if metric=='false_negative_rate':
            n=sum(g=='yes' for g,p in rows);return sum(g=='yes' and p!='yes' for g,p in rows)/n if n else None
        raise ValueError('Unknown categorical measure')
    return statistic


def interval(ids,stat,samples):
    vals=[stat(sample) for sample in samples];valid=sorted(v for v in vals if v is not None and math.isfinite(v))
    ci=[valid[int(.025*len(valid))],valid[max(0,int(.975*len(valid))-1)]] if valid else None
    return {'value':stat(ids),'ci95':ci,'bootstrap_valid_rounds':len(valid),'bootstrap_undefined_rounds':len(vals)-len(valid)}


def distribution(pairs,labels):
    matrix={g:{p:0 for p in labels+['abstain']} for g in labels}
    for g,p in pairs.values():
        if g is not None:matrix[g][p if p in labels else 'abstain']+=1
    per_class={}
    for label in labels:
        n=sum(matrix[label].values());predicted=sum(row[label] for row in matrix.values());correct=matrix[label][label]
        per_class[label]={'reference_calls':n,'predicted_calls':predicted,'correct':correct,'precision':correct/predicted if predicted else None,'recall':correct/n if n else None}
    extra={}
    if set(labels)=={'yes','no'}:
        extra={'true_positives':matrix['yes']['yes'],'true_negatives':matrix['no']['no'],'false_positives':matrix['no']['yes'],
               'false_negatives':matrix['yes']['no']+matrix['yes']['abstain'],'abstentions':sum(row['abstain'] for row in matrix.values())}
    return {'confusion_rows_reference_columns_model':matrix,'per_class':per_class,**extra}


def usage(condition,stages=None):
    seen={};results=[]
    for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/*/response_*.json'):
        if stages is not None and p.parent.name not in stages:continue
        raw=read(p);key=raw.get('createai_metadata',{}).get('query_id',str(p))
        if key in seen and raw!=seen[key]:raise ValueError('Conflicting duplicate response ID')
        seen[key]=raw
    for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/*/result.json'):
        if stages is None or p.parent.name in stages:results.append(read(p))
    us=[r['createai_metadata']['usage_metric'] for r in seen.values()];times=sorted(r['createai_metadata']['time_query'] for r in seen.values())
    return {'unique_model_responses':len(us),'recorded_usd':sum(u['total_token_cost'] for u in us),'input_tokens':sum(u['input_token_count'] for u in us),
        'output_tokens':sum(u['output_token_count'] for u in us),'native_thinking_tokens':sum(u.get('output_token_details',{}).get('thinking_tokens',0) for u in us),
        'mean_provider_seconds_per_response':statistics.mean(times) if times else None,'p95_provider_seconds_per_response':times[max(0,math.ceil(.95*len(times))-1)] if times else None,
        'logical_stages':len(results),'accepted_stages':sum(r['status']=='accepted' for r in results),'failed_stages':sum(r['status']=='failed' for r in results),
        'repair_requests':sum(r['attempts']-1 for r in results),'failure_reasons':dict(collections.Counter(r['reason'] for r in results if r['status']=='failed'))}


def main():
    d=design();manifest=read(EXPERIMENT/'manifest.json')
    if manifest['status']!='complete':raise ValueError('All 80 calls in both conditions must complete before scoring')
    plan=read(EXPERIMENT/'analysis_plan.json')
    if plan['primary_metrics']!=PRIMARY or plan['secondary_existing_contract_fields']!=SECONDARY or plan['inference_design_sha256']!=file_hash(EXPERIMENT/'design.json'):raise ValueError('Frozen analysis plan differs')
    ids=d['call_ids'];records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids};bank=read(EXPERIMENT/'examples.json')
    base={p['call_id']:p for p in read(BASE/'dev_ablations/gaps_only_predictions.json')['predictions']}
    if set(bank['call_ids'])&set(ids):raise ValueError('Demonstration/target overlap')
    for e in bank['examples']:
        cid=e['demonstration_id'];g=normalize_codes(cid,records[cid]['codes'])
        if e['input']!={'call_id':cid,'conversation':records[cid]['conversation']} or e['released_labels']!={'category':g['category'],'consent':g['hook_phase']['consent']}:raise ValueError('Demonstration source or released labels changed')
    classes={'category':sorted({g['category'] for g in gold.values()}),'hook_phase.consent':['yes','no']}
    rng=random.Random(598);samples=[[rng.choice(ids) for _ in ids] for _ in range(1000)]
    predictions={};stats={};primary={};secondary={};functions={};fallbacks={};audit={'request_payloads_checked':0,'actual_shared_demo_requests':0,'actual_control_requests':0}
    errors=[];observed={c:set() for c in CONDITIONS};primary_rows=[];class_rows=[];confusion_rows=[];vote_retention={}
    for condition in CONDITIONS:
        predictions[condition]={};stats[condition]={};primary[condition]={};secondary[condition]={};functions[condition]={}
        fallbacks[condition]=dict(collections.Counter(a for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/merge_failures.json') for a in read(p)))
        for arm in ARMS:
            rows=read(EXPERIMENT/'conditions'/condition/(arm+'_predictions.json'))['predictions']
            if [p['call_id'] for p in rows]!=ids:raise ValueError('Output denominator/order differs')
            by={p['call_id']:p for p in rows};predictions[condition][arm]=by;stats[condition][arm]=prepared_statistics(ids,gold,by)
            secondary[condition][arm]={f:fn(ids) for f,fn in stats[condition][arm].items()};primary[condition][arm]={};functions[condition][arm]={}
            for cid,p in by.items():
                if p['input_hash']!=record_hash(records[cid]) or any(get_path(p,path)!=get_path(base[cid],path) for path in LOCKED):errors.append(['locked/source',condition,arm,cid])
                meta=p.get('fewshot_dev_provenance',{})
                if meta.get('condition')!=condition or meta.get('demonstration_count')!=(8 if condition=='shared_8_examples' else 0) or meta.get('examples_sha256')!=bank['examples_sha256']:errors.append(['condition_metadata',condition,arm,cid])
            for field,metrics in PRIMARY.items():
                pairs={c:(get_path(gold[c],field),get_path(by[c],field)) for c in ids};labels=CATEGORIES if field=='category' else ['yes','no']
                dist=distribution(pairs,labels);report={'distribution':dist,'metrics':{}};functions[condition][arm][field]={}
                for metric in metrics:
                    fn=categorical_statistic(pairs,classes[field],metric);functions[condition][arm][field][metric]=fn;report['metrics'][metric]=interval(ids,fn,samples)
                primary[condition][arm][field]=report
                primary_rows.append({'condition':condition,'arm':arm,'field':field,'requested_development_calls':80,'reference_calls':sum(g is not None for g,p in pairs.values()),
                    **{metric:report['metrics'][metric]['value'] for metric in metrics},**{k:dist.get(k) for k in ['true_positives','true_negatives','false_positives','false_negatives','abstentions']}})
                for label,data in dist['per_class'].items():class_rows.append({'condition':condition,'arm':arm,'field':field,'label':label,**data})
                for g,row in dist['confusion_rows_reference_columns_model'].items():
                    for p,n in row.items():confusion_rows.append({'condition':condition,'arm':arm,'field':field,'reference_label':g,'model_label':p,'calls':n})
        vote_retention[condition]={'category':0,'hook_phase.consent':0}
        for cid in ids:
            accepted=[read(folder_for(condition,cid)/name/'result.json').get('output') for name in ['a','b','c']]
            for field,key in [('category','category'),('hook_phase.consent','consent')]:
                counts=collections.Counter(json.dumps(p['labels'][key]) for p in accepted if p is not None)
                if max(counts.values(),default=0)<2:vote_retention[condition][field]+=1
        for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/*/request_*.json'):
            wire=read(p);q=json.loads(wire['input']);source=q['untrusted_transcript'];cid=source['call_id'];observed[condition].add(cid);audit['request_payloads_checked']+=1
            if cid not in ids or source!={'call_id':cid,'conversation':records[cid]['conversation']}:errors.append(['target_source',str(p)])
            expected=bank['examples'] if condition=='shared_8_examples' else []
            if q.get('category_consent_demonstrations')!=expected:errors.append(['demonstration_parity',str(p)])
            if wire['model']!='openai/gpt6_luna' or wire['reasoning']['effort']!='medium' or 'temperature' in wire:errors.append(['model_settings',str(p)])
            audit['actual_shared_demo_requests' if condition=='shared_8_examples' else 'actual_control_requests']+=1
        for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/*/response_*.json'):
            raw=read(p)
            if raw.get('reasoning',{}).get('effort')!='medium' or raw.get('model') not in ['openai/gpt6_luna','gpt6_luna','gpt-6-luna']:errors.append(['returned_settings',str(p)])
    if errors or any(observed[c]!=set(ids) for c in CONDITIONS):raise ValueError('Frozen scope/source/example audit failed: '+str(errors[:5]))
    contrasts={};paired_rows=[]
    for arm in ARMS:
        contrasts[arm]={}
        for field,metrics in PRIMARY.items():
            contrasts[arm][field]={}
            for metric in metrics:
                def delta(cs,arm=arm,field=field,metric=metric):
                    a=functions['shared_8_examples'][arm][field][metric](cs);b=functions['no_examples'][arm][field][metric](cs)
                    return None if a is None or b is None else a-b
                result=interval(ids,delta,samples);contrasts[arm][field][metric]=result
                paired_rows.append({'arm':arm,'field':field,'metric':metric,'fewshot_minus_control':result['value'],'ci95_low':(result['ci95'] or [None,None])[0],'ci95_high':(result['ci95'] or [None,None])[1],
                    'bootstrap_valid_rounds':result['bootstrap_valid_rounds'],'bootstrap_undefined_rounds':result['bootstrap_undefined_rounds']})
        for field in SECONDARY:
            def delta(cs,arm=arm,field=field):
                a=stats['shared_8_examples'][arm][field](cs);b=stats['no_examples'][arm][field](cs)
                return None if a is None or b is None else a-b
            result=interval(ids,delta,samples);contrasts[arm][field]={'existing_contract_score':result}
            paired_rows.append({'arm':arm,'field':field,'metric':'existing_contract_score','fewshot_minus_control':result['value'],'ci95_low':(result['ci95'] or [None,None])[0],'ci95_high':(result['ci95'] or [None,None])[1],
                'bootstrap_valid_rounds':result['bootstrap_valid_rounds'],'bootstrap_undefined_rounds':result['bootstrap_undefined_rounds']})
    usages={c:{'study':usage(c),'arms':{a:usage(c,stages) for a,stages in ARMS.items()}} for c in CONDITIONS};total=sum(u['study']['recorded_usd'] for u in usages.values())
    guard=read(EXPERIMENT/'quota_ledger.json')
    if not math.isclose(total,guard['recorded_request_cost'],rel_tol=1e-10,abs_tol=1e-9):raise ValueError('Unique saved usage differs from quota ledger')
    probe=read(EXPERIMENT/'preflight/quota_probe.json')['createai_metadata']['usage_metric']['total_token_cost']
    audit.update(all_checks_passed=True,only_frozen_development_targets_sent=True,same_fixed_examples_in_all_treatment_roles=True,demonstrations_disjoint_from_evaluation_and_test=True,
        no_test_inference_or_scoring=True,no_new_human_labels=True,protected_test_artifacts_unchanged=True,design_sha256=file_hash(EXPERIMENT/'design.json'),analysis_script_sha256=file_hash(Path(__file__)),analysis_plan_sha256=file_hash(EXPERIMENT/'analysis_plan.json'))
    result={'partition':'development_only','calls_per_condition':80,'model':'openai/gpt6_luna','reasoning_effort':'medium','primary':primary,'secondary_scores':secondary,'fewshot_minus_control':contrasts,
        'usage':usages,'merge_fallback_calls':fallbacks,'vote_no_majority_base_retention_counts':vote_retention,'demonstration_text_overlap_audit':read(EXPERIMENT/'text_overlap_audit.json'),'actual_unique_study_usd':total,'preflight_usd':probe,'total_new_recorded_usd':total+probe,'interleaved_wall_seconds':manifest['wall_seconds'],
        'guard':guard,'audit':audit,'demonstration_bank_sha256':bank['examples_sha256'],'demonstration_ids':bank['call_ids'],
        'reference_counts':{'category':d['evaluation_category_counts'],'consent':d['evaluation_consent_counts']},
        'bootstrap':{'rounds':1000,'seed':598,'unit':'paired_whole_call','undefined_draws':'Skipped and counted explicitly. Balanced accuracy requires every full-sample reference class in the draw.','multiplicity_adjustment':False},
        'limits':'Reused development sample and one stochastic run per condition. Only 3 consent=yes references and two category reference classes; no claims about missing/rare classes. Demonstrations are existing released labels, not new adjudication. No bank/prompt tuning after results. Existing test outputs are preserved, not rescored. All locked fields retain inherited base output; vote ties and declared failures retain the common saved base as in prior experiments.'}
    write_json(str(EXPERIMENT/'summary.json'),result);dest=ROOT/'deliverables';write_json(str(dest/'LUNA_FEWSHOT_DEV80_2026-12-01.json'),result)
    def export(name,rows):
        with (dest/name).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    export('LUNA_FEWSHOT_DEV80_PRIMARY_2026-12-01.csv',primary_rows);export('LUNA_FEWSHOT_DEV80_PAIRED_2026-12-01.csv',paired_rows)
    export('LUNA_FEWSHOT_DEV80_CLASS_METRICS_2026-12-01.csv',class_rows);export('LUNA_FEWSHOT_DEV80_CONFUSION_2026-12-01.csv',confusion_rows)
    export('LUNA_FEWSHOT_DEV80_COST_2026-12-01.csv',[{'condition':c,'arm':a,**u} for c,cs in usages.items() for a,u in cs['arms'].items()])
    print('FEWSHOT_DEV80_ANALYSIS_COMPLETE',json.dumps({'new_usd':total+probe,'wall_seconds':manifest['wall_seconds'],'requests_checked':audit['request_payloads_checked']}),flush=True)


if __name__=='__main__':main()
