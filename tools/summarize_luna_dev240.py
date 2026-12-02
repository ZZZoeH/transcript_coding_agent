"""Complete-batch development metrics and frozen-selection validation; no test scoring."""
import collections
import csv
import gzip
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import load_records,read_ids,file_hash,write_json
from coding.labels import normalize_codes
from coding.mas import PATHS,get_path
from coding.agreement import f1
from coding.dev240_study import CORE,STABILITY,CANDIDATES,request,validate
from coding.dev240_selection import PRIMARY,SECONDARY,pairs_for,summary,choose_parent
from tools.summarize_luna_fewshot_dev80 import categorical_statistic,interval
from tools.run_luna_dev240 import ROOT,EXPERIMENT,design,read,folder
from tools.run_mas_study import PROFILE,REFERENCE
DEST=ROOT/'deliverables/luna_dev240_2026-12-02'


def secondary_stat(ids,outputs,gold,field):
    if field!='qualification_questions':
        pairs=pairs_for(ids,outputs,gold,field);return categorical_statistic(pairs,sorted({g for g,p in pairs.values() if g is not None}),'kappa')
    counts={}
    for c in ids:
        a=set(get_path(gold[c],PATHS[field]));b=set(outputs[c]['output']['labels'][field]) if outputs[c]['output'] else set();counts[c]=(len(a&b),len(b-a),len(a-b))
    return lambda cs:f1(*[sum(counts[c][i] for c in cs) for i in range(3)])[2]


def usage(condition):
    responses={};results=read(EXPERIMENT/'conditions'/condition/'outputs.json')['outputs']
    for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/response_*.json'):
        raw=read(p);key=raw['createai_metadata']['query_id']
        if key in responses and raw!=responses[key]:raise ValueError('Duplicate response conflict')
        responses[key]=raw
    uu=[r['createai_metadata']['usage_metric'] for r in responses.values()];tt=[r['createai_metadata']['time_query'] for r in responses.values()]
    return {'unique_model_responses':len(uu),'recorded_usd':sum(u['total_token_cost'] for u in uu),'input_tokens':sum(u['input_token_count'] for u in uu),'output_tokens':sum(u['output_token_count'] for u in uu),'native_thinking_tokens':sum(u.get('output_token_details',{}).get('thinking_tokens',0) for u in uu),'mean_provider_seconds_per_response':statistics.mean(tt),'logical_stages':len(results),'failed_stages':sum(p['status']=='failed' for p in results),'repair_requests':sum(p['attempts']-1 for p in results)}


def main():
    d=design();m=read(EXPERIMENT/'manifest.json')
    if m['status']!='complete':raise ValueError('Complete all six development conditions before final scoring')
    split=read(EXPERIMENT/'split.json');selection=read(EXPERIMENT/'selection.json')
    if file_hash(EXPERIMENT/'selection.json')!=m['selection_sha256'] or choose_parent(EXPERIMENT)!=selection:raise ValueError('Frozen selection changed')
    records=load_records();ids=d['call_ids'];gold={c:normalize_codes(c,records[c]['codes']) for c in ids};conditions=CORE+STABILITY
    legacy=read(EXPERIMENT/'legacy8.json');banks={i:read(EXPERIMENT/('bank'+str(i)+'.json')) for i in [1,2]};profile=read(PROFILE);reference=read(REFERENCE);outputs={};request_count=0;observed={c:set() for c in conditions}
    for condition in conditions:
        rows=read(EXPERIMENT/'conditions'/condition/'outputs.json')['outputs']
        if [r['call_id'] for r in rows]!=ids:raise ValueError('Development denominator/order differs')
        outputs[condition]={r['call_id']:r for r in rows}
        mode=selection['parent'] if condition in STABILITY else condition;bank=banks[2 if condition=='selected_bank2' else 1]
        for p in (EXPERIMENT/'conditions'/condition).glob('calls/*/request_*.json'):
            wire=read(p);q=json.loads(wire['input']);source=q['untrusted_transcript'];cid=source['call_id'];request_count+=1;observed[condition].add(cid)
            if cid not in ids or source!={'call_id':cid,'conversation':records[cid]['conversation']}:raise ValueError('Non-development source sent')
            actual=json.loads(wire['input']);actual.pop('validation_repair',None);expected=request(records[cid],reference,profile,condition,legacy,bank,selection['parent']);body=json.loads(expected['input'])
            if actual!=body or {k:v for k,v in wire.items() if k!='input'}!={k:v for k,v in expected.items() if k!='input'}:raise ValueError('Frozen request contract differs')
        for r in rows:
            if r['status']=='accepted':
                raw={**r['output'],**({'observations':r['observations']} if mode=='evidence_first' else {})};validate(raw,records[r['call_id']],profile,mode=='evidence_first')
        if observed[condition]!=set(ids):raise ValueError('Incomplete actual development request set')
    old80=set(read_ids(ROOT/'runs/agent/refined_v2_20261126/dev_ids.txt'))
    subsets={'selection120':split['selection'],'validation120':split['validation'],'full240':ids,'original80':[c for c in ids if c in old80],'additional160':[c for c in ids if c not in old80]}
    all_scores={};secondary={};functions={};fieldrows=[];classrows=[];confusionrows=[];uncertainty=[];own_ci={}
    for subset,cs in subsets.items():
        all_scores[subset]={};secondary[subset]={};functions[subset]={};own_ci[subset]={}
        rng=random.Random(598);samples=[[rng.choice(cs) for _ in cs] for _ in range(1000)]
        for condition in conditions:
            s=summary(cs,outputs[condition],gold);all_scores[subset][condition]=s;functions[subset][condition]={};secondary[subset][condition]={};own_ci[subset][condition]={}
            for field,metrics in PRIMARY.items():
                pairs=pairs_for(cs,outputs[condition],gold,field);classes=sorted({g for g,p in pairs.values() if g is not None});functions[subset][condition][field]={};own_ci[subset][condition][field]={}
                for metric in metrics:
                    fn=categorical_statistic(pairs,classes,metric);functions[subset][condition][field][metric]=fn
                    if subset in ['selection120','validation120','full240']:own_ci[subset][condition][field][metric]=interval(cs,fn,samples)
                    fieldrows.append({'subset':subset,'condition':condition,'field':field,'metric':metric,'value':fn(cs),'reference_calls':sum(g is not None for g,p in pairs.values()),'requested_calls':len(cs)})
                dist=s['primary'][field]['distribution']
                for label,r in dist['per_class'].items():classrows.append({'subset':subset,'condition':condition,'field':field,'label':label,**r})
                for g,row in dist['confusion_rows_reference_columns_model'].items():
                    for p,n in row.items():confusionrows.append({'subset':subset,'condition':condition,'field':field,'reference_label':g,'model_label':p,'calls':n})
            for field in SECONDARY:
                fn=secondary_stat(cs,outputs[condition],gold,field);functions[subset][condition][field]={'score':fn};secondary[subset][condition][field]=fn(cs)
                fieldrows.append({'subset':subset,'condition':condition,'field':field,'metric':'set_F1' if field=='qualification_questions' else 'Cohen_kappa','value':fn(cs),'reference_calls':len(cs) if field=='qualification_questions' else sum(get_path(gold[c],PATHS[field]) is not None for c in cs),'requested_calls':len(cs)})
            uncertainty.append({'subset':subset,'condition':condition,'calls':len(cs),'consent_uncertain':sum(r['output'] is not None and 'consent' in r['output']['uncertain_fields'] for c in cs for r in [outputs[condition][c]]),'category_uncertain':sum(r['output'] is not None and 'category' in r['output']['uncertain_fields'] for c in cs for r in [outputs[condition][c]]),'category_abstentions':sum(outputs[condition][c]['output'] is None or outputs[condition][c]['output']['labels']['category'] is None for c in cs),'consent_abstentions':sum(outputs[condition][c]['output'] is None or outputs[condition][c]['output']['labels']['consent'] is None for c in cs)})
        print('DEV240_SUBSET_SCORED',subset,flush=True)
    # All contrasts fixed from the pre-inference condition design; stability never reselects a winner.
    contrasts=[(c,'no_examples') for c in conditions if c!='no_examples']+[(c,'legacy8') for c in CANDIDATES]+[('evidence_first','contrastive')]+[(c,selection['parent']) for c in STABILITY]
    paired={};pairedrows=[]
    for subset in ['selection120','validation120','full240']:
        cs=subsets[subset];rng=random.Random(598);samples=[[rng.choice(cs) for _ in cs] for _ in range(1000)]
        groups=[g for g in split['script_groups'] if set(g)<=set(cs)];gsamples=[]
        if subset=='validation120':
            grng=random.Random(598);gsamples=[[c for group in [grng.choice(groups) for _ in groups] for c in group] for _ in range(1000)]
        paired[subset]={}
        for a,b in contrasts:
            key=a+'_minus_'+b;paired[subset][key]={}
            for field,metrics in {**{f:['kappa','accuracy','balanced_accuracy']+(['recall:yes','precision:yes','false_positive_rate','false_negative_rate'] if f=='consent' else ['recall:telemarketing','recall:vishing_gov','recall:vishing_co']) for f in PRIMARY},**{f:['score'] for f in SECONDARY}}.items():
                paired[subset][key][field]={}
                for metric in metrics:
                    def delta(sample,a=a,b=b,field=field,metric=metric):
                        x=functions[subset][a][field][metric](sample);y=functions[subset][b][field][metric](sample);return None if x is None or y is None else x-y
                    r=interval(cs,delta,samples);paired[subset][key][field][metric]=r
                    row={'subset':subset,'comparison':key,'field':field,'metric':metric,'difference':r['value'],'ci95_low':(r['ci95'] or [None,None])[0],'ci95_high':(r['ci95'] or [None,None])[1],'bootstrap_valid_rounds':r['bootstrap_valid_rounds'],'bootstrap_undefined_rounds':r['bootstrap_undefined_rounds']}
                    if gsamples:
                        g=interval(cs,delta,gsamples);r['script_group_ci95']=g['ci95'];r['script_group_defined_rounds']=g['bootstrap_valid_rounds'];row.update(script_group_ci95_low=(g['ci95'] or [None,None])[0],script_group_ci95_high=(g['ci95'] or [None,None])[1])
                    pairedrows.append(row)
        print('DEV240_PAIRED_COMPLETE',subset,flush=True)
    us={c:usage(c) for c in conditions};guard=read(EXPERIMENT/'quota_ledger.json');cost=sum(u['recorded_usd'] for u in us.values());probe=read(EXPERIMENT/'preflight/quota_probe.json')['createai_metadata']['usage_metric']['total_token_cost']
    if not math.isclose(cost,guard['recorded_request_cost'],abs_tol=1e-9):raise ValueError('Saved unique usage differs from guard ledger')
    result={'partition':'development_only','model':'openai/gpt6_luna','reasoning_effort':'medium','single_only':True,'calls':240,'conditions':conditions,'selection':selection,'scores':all_scores,'secondary_scores':secondary,'own_bootstrap_intervals':own_ci,'paired_contrasts':paired,'uncertainty_and_abstentions':uncertainty,'usage':us,'guard':guard,'unique_study_usd':cost,'preflight_usd':probe,'total_new_recorded_usd':cost+probe,'shared_wall_seconds':m['wall_seconds'],'split_counts':{name:{'calls':len(cs),'category':dict(collections.Counter(gold[c]['category'] for c in cs)),'consent':dict(collections.Counter(gold[c]['hook_phase']['consent'] for c in cs))} for name,cs in subsets.items()},'audit':{'all_checks_passed':True,'request_payloads_checked':request_count,'all_target_ids_in_development240':True,'test_inference_or_scoring':False,'new_human_labels':0,'prior_test_artifacts_unchanged':True,'selection_frozen_before_stability':True,'no_validation_reselection':True,'design_sha256':file_hash(EXPERIMENT/'design.json'),'selection_sha256':file_hash(EXPERIMENT/'selection.json'),'analysis_script_sha256':file_hash(Path(__file__))},'limits':'Reused development data; internal validation split is prospectively hidden in this run, not a pristine external holdout. Only 5/6 consent-positive references and four company-vishing calls per half. One model sample per condition/call; order and bank variants give limited sensitivity checks. Script groups are heuristic. Example count/content/guidance are package changes; evidence-first also changes the output schema and checks. Invalid outputs/abstentions remain errors where applicable; uncertainty does not remove calls. No test or finalized test human-outcome scores are read.'}
    DEST.mkdir(exist_ok=True);write_json(str(EXPERIMENT/'summary.json'),result);write_json(str(DEST/'results.json'),result)
    for name,rows in [('field_metrics',fieldrows),('class_metrics',classrows),('confusion',confusionrows),('paired_comparisons',pairedrows),('uncertainty',uncertainty),('cost',[{'condition':c,**u} for c,u in us.items()])]:
        with (DEST/(name+'.csv')).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    bundle=DEST/'evidence';bundle.mkdir(exist_ok=True)
    for name in ['design.json','split.json','legacy8.json','bank1.json','bank2.json','selection.json','manifest.json']:(bundle/name).write_bytes((EXPERIMENT/name).read_bytes())
    files={}
    for c in conditions:
        raw=(EXPERIMENT/'conditions'/c/'outputs.json').read_bytes();p=bundle/(c+'_outputs.json.gz');p.write_bytes(gzip.compress(raw,mtime=0));files[p.name]={'sha256':file_hash(p),'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'calls':240}
    write_json(str(bundle/'publication_manifest.json'),{'files':files,'scope':'Local English development evidence; no raw transport envelopes or credentials. No Git publication requested.'})
    print('DEV240_ANALYSIS_COMPLETE',json.dumps({'total_USD':cost+probe,'wall_seconds':m['wall_seconds'],'requests':request_count}),flush=True)


if __name__=='__main__':main()
