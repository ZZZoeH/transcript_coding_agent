"""Frozen development-first MAS study; credentials are read by the existing ASU client."""
import argparse
import concurrent.futures
import copy
import datetime
import hashlib
import json
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.agent import post_query,extract_output,digest
from coding.io_utils import ROOT,load_records,read_ids,file_hash,write_json,record_hash
from coding.mas import VERSION,PATHS,request_for,validate_proposal,majority,merge
from coding.labels import normalize_codes
from coding.agreement import bootstrap_ci
from tools.evaluate_reviewed_results import prepared_statistics,FIELDS,qualification
from tools.evaluate_refinement import audit,novelty_rows,novelty_summary

ROOT=Path(ROOT)
EXPERIMENT=ROOT/'runs/agent/mas_20261130_v2'
BASE=ROOT/'runs/agent/refined_v2_20261126'
PROFILE=ROOT/'runs/agent/reviewed_20261126/profile_v4.json'
REFERENCE=ROOT/'runs/novelty/reference_calibrated.json'
SELECT_FIELDS=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent','hook_phase.transfer.success','hook_phase.caller_identification.name']
STAGES={'compact_single':['a'],'vote3':['a','b','c'],'specialist_judge':['a','b','judge'],
        'debate':['a','b','c','debate_a','debate_b','debate_c'],
        'self_refine3':['a','self_1','self_2']}


def read(path):return json.loads(Path(path).read_text())


def inputs():
    paths=[Path(__file__),ROOT/'coding/mas.py',ROOT/'coding/asu_api.py',ROOT/'coding/agent.py',
           ROOT/'coding/prompts.py',ROOT/'coding/schema.py',ROOT/'coding/novelty.py',
           ROOT/'coding/novelty_refinement.py',ROOT/'coding/dev_profiles.py',ROOT/'coding/reviewed_policies.py',
           ROOT/'coding/io_utils.py',PROFILE,REFERENCE,ROOT/'codebook.txt',ROOT/'qual_sample/coding_guide.md',
           *sorted((ROOT/'transcript_inputs').glob('input*.json')),
           BASE/'dev_ablations/gaps_only_predictions.json',BASE/'test_ablations/gaps_only_predictions.json',
           BASE/'dev_ids.txt',BASE/'test_ids.txt']
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def init():
    if EXPERIMENT.exists():raise ValueError('Experiment already exists')
    EXPERIMENT.mkdir(parents=True)
    config=read(ROOT/'runs/agent/reviewed_20261126/dev_run/manifest.json')['config']
    d={'version':VERSION,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'arms':STAGES,'temperature':0.3,'workers':6,'validation_repairs':1,
       'base':'adopted qualification-gaps-only-v1-20261126',
       'owned_fields':list(PATHS.values()),'coupled_repair':'Clear transfer failure reason only when intent=no or success=yes.',
       'locked':'All turn labels, execution, greeting, hook existence and organization disclosure.',
       'dev_ids':read_ids(BASE/'dev_ids.txt'),'test_ids':read_ids(BASE/'test_ids.txt'),
       'model':config['model'],'provider':config['provider'],'endpoint':config['endpoint'],'project_id':config['project_id'],
       'test_permission':'User authorized test comparison after architecture and selection rule are frozen.',
       'test_previously_inspected_exploratory':True,'new_human_labels':0,
       'selection':{'primary':'Unweighted mean of six prespecified categorical kappas, used ONLY for architecture selection; report every field separately.',
                    'fields':SELECT_FIELDS,'mas_candidates':['specialist_judge','debate'],
                    'compute_control_candidates':['vote3','self_refine3'],
                    'tie_break':'Fewer logical requests, then arm name.',
                    'test_arms':'historical adopted baseline, compact_single, selected MAS, selected compute control. Do not tune after test.'},
       'scope_limit':'Targeted call-level MAS adaptation, not a complete multi-agent reimplementation. All four turn F1 scores are locked.',
       'api_accounting':'Saved response usage including rejected attempts; shared stages counted once for actual study and separately for logical arm cost.',
       'inputs':inputs(),
       'references':[
        {'method':'MAD','venue':'ICML 2024','url':'https://proceedings.mlr.press/v235/du24e.html'},
        {'method':'MAD versus alternatives','venue':'ICML 2024','url':'https://proceedings.mlr.press/v235/smit24a.html'},
        {'method':'Majority vote control','venue':'NeurIPS 2025','url':'https://proceedings.neurips.cc/paper_files/paper/2025/hash/934252acd87f254d5d4672fbde283bd2-Abstract-Conference.html'},
        {'method':'Layered proposals and aggregator','venue':'ICLR 2025','url':'https://proceedings.iclr.cc/paper_files/paper/2025/hash/5434be94e82c54327bb9dcaf7fca52b6-Abstract-Conference.html'},
        {'method':'Self-correction caveat','venue':'ICLR 2024','url':'https://openreview.net/forum?id=IkmD3fKBPQ'}]}
    write_json(str(EXPERIMENT/'design.json'),d)
    print('FROZEN_DESIGN',file_hash(EXPERIMENT/'design.json'),flush=True)


def validate_design():
    d=read(EXPERIMENT/'design.json')
    if d['inputs']!=inputs():raise ValueError('Frozen sources or implementation changed')
    return d


def stage(record,base,folder,name,role,mode,peers,reference,profile,config):
    p=folder/name;p.mkdir(parents=True,exist_ok=True);cached=p/'result.json'
    if cached.exists():return read(cached).get('output')
    request=request_for(record,reference,profile,config,role,mode,peers)
    start=time.monotonic();output=None
    try:
        for attempt in range(1,3):
            write_json(str(p/f'request_{attempt:03d}.json'),request)
            raw=post_query(request,config['endpoint'],90)
            write_json(str(p/f'response_{attempt:03d}.json'),raw)
            try:
                output,metadata=extract_output(raw)
                output=validate_proposal(output,record,profile)
                write_json(str(cached),{'status':'accepted','output':output,'seconds':time.monotonic()-start})
                return output
            except (ValueError,KeyError,TypeError) as error:
                if attempt==2:raise
                query=json.loads(request['query']);query['validation_repair']={'error':str(error)[:1000],
                    'previous_output':output,'instruction':'Correct only the contract using the same original source; never invent evidence.'}
                request['query']=json.dumps(query,ensure_ascii=False)
    except (ValueError,RuntimeError,KeyError,TypeError) as error:
        write_json(str(cached),{'status':'failed','reason':str(error)[:1000],'seconds':time.monotonic()-start})
        return None


def run(partition,limit=None):
    design=validate_design();selection=None
    if partition=='test':
        selection=read(EXPERIMENT/'selection.json')
        if selection['design_sha256']!=file_hash(EXPERIMENT/'design.json'):raise ValueError('Selection design mismatch')
        if selection['dev_summary_sha256']!=file_hash(EXPERIMENT/'dev_summary.json'):raise ValueError('Development result changed')
    arms=list(STAGES) if partition=='dev' else list(dict.fromkeys(['compact_single',selection['mas'],selection['compute_control']]))
    ids=design[partition+'_ids'];records=load_records();bases={p['call_id']:p for p in read(BASE/(partition+'_ablations/gaps_only_predictions.json'))['predictions']}
    profile=read(PROFILE);reference=read(REFERENCE);config={k:design[k] for k in ['project_id','provider','model','endpoint']}
    out=EXPERIMENT/(partition+'_run');out.mkdir(exist_ok=True)
    manifest={'status':'running','ids':ids,'arms':arms,'design_sha256':file_hash(EXPERIMENT/'design.json'),
              'partition':partition,'started_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write_json(str(out/'manifest.json'),manifest);started=time.monotonic()
    def process(cid):
        record=records[cid];base=bases[cid];folder=out/'calls'/hashlib.sha256(cid.encode()).hexdigest()[:24]
        folder.mkdir(parents=True,exist_ok=True);saved=folder/'arms.json'
        if saved.exists():return cid,read(saved)
        if base['input_hash']!=record_hash(record):raise ValueError('Source fingerprint mismatch')
        if base.get('pipeline_status'):
            result={arm:copy.deepcopy(base) for arm in arms};write_json(str(saved),result);return cid,result
        wanted=set(x for arm in arms for x in STAGES[arm]);proposals={}
        for name,role in [('a','context'),('b','sequence'),('c','evidence')]:
            if name in wanted:proposals[name]=stage(record,base,folder,name,role,'independent',[],reference,profile,config)
        if 'judge' in wanted:
            proposals['judge']=stage(record,base,folder,'judge','evidence','judge',
                [proposals[n] for n in ['a','b'] if proposals.get(n)],reference,profile,config)
        if 'debate_a' in wanted:
            peers=[{'agent':n,**p} for n,p in proposals.items() if n in ['a','b','c'] and p]
            for name,role in [('a','context'),('b','sequence'),('c','evidence')]:
                proposals['debate_'+name]=stage(record,base,folder,'debate_'+name,role,'debate',peers,reference,profile,config)
        if 'self_1' in wanted:
            prior=proposals.get('a')
            for name in ['self_1','self_2']:
                proposals[name]=stage(record,base,folder,name,'context','self_refine',[prior] if prior else [],reference,profile,config)
                prior=proposals[name] or prior
        result={};failures={}
        for arm in arms:
            proposal=(majority([proposals.get(x) for x in STAGES[arm]],base) if arm in ['vote3','debate'] else
                      proposals.get({'compact_single':'a','specialist_judge':'judge','self_refine3':'self_2'}[arm]))
            try:
                if proposal is None:raise ValueError('No valid final proposal')
                result[arm]=merge(base,proposal,record,reference,profile)
            except (ValueError,KeyError,TypeError) as error:
                result[arm]=copy.deepcopy(base);failures[arm]=str(error)[:800]
        write_json(str(folder/'merge_failures.json'),failures);write_json(str(saved),result)
        return cid,result
    results={}
    chosen=ids[:limit] if limit else ids
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for cid,result in pool.map(process,chosen):
            results[cid]=result
            if len(results)%5==0 or len(results)==len(chosen):print('MAS_PROGRESS',partition,len(results),'/',len(chosen),flush=True)
    for arm in arms:write_json(str(out/(arm+'_predictions.json')),{'predictions':[results[c][arm] for c in chosen]})
    manifest.update(status='complete' if len(chosen)==len(ids) else 'engineering_probe',processed=len(chosen),runtime_seconds=time.monotonic()-started)
    write_json(str(out/'manifest.json'),manifest)
    print('MAS_RUN_COMPLETE',partition,len(chosen),flush=True)


def usage(out,stages=None):
    total=0.0;responses=0;errors=0;seconds=0.0;tokens=0
    for path in out.glob('calls/*/*/result.json'):
        if stages is None or path.parent.name in stages:
            d=read(path);errors+=d['status']=='failed';seconds+=d['seconds']
    for path in out.glob('calls/*/*/response_*.json'):
        if stages is not None and path.parent.name not in stages:continue
        raw=read(path);wrapper=raw.get('response');meta=wrapper.get('metadata',{}) if isinstance(wrapper,dict) and 'response' in wrapper else raw.get('metadata',{})
        metric=meta.get('usage_metric',{});total+=metric.get('total_token_cost',0);tokens+=metric.get('total_token_count',0);responses+=1
    return {'recorded_usd':total,'recorded_responses':responses,'tokens':tokens,'failed_stages':errors,'sum_stage_seconds':seconds}


def evaluate(partition):
    design=validate_design();out=EXPERIMENT/(partition+'_run');manifest=read(out/'manifest.json');ids=design[partition+'_ids']
    if manifest['status']!='complete':raise ValueError('All predefined calls must finish before scoring')
    records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    arms={'adopted_baseline':read(BASE/(partition+'_ablations/gaps_only_predictions.json'))['predictions']}
    arms.update({a:read(out/(a+'_predictions.json'))['predictions'] for a in manifest['arms']})
    statistics={};metrics={};paired={};slices={}
    for arm,rows in arms.items():
        if [x['call_id'] for x in rows]!=ids:raise ValueError('Denominator or order differs')
        predictions={p['call_id']:p for p in rows};statistics[arm]=prepared_statistics(ids,gold,predictions)
        metrics[arm]={field:fn(ids) for field,fn in statistics[arm].items()}
        paired[arm]={}
        for field in SELECT_FIELDS+['hook_phase.qualification.question']:
            def diff(sample,arm=arm,field=field):
                a=statistics[arm][field](sample);b=statistics['adopted_baseline'][field](sample)
                return None if a is None or b is None else a-b
            paired[arm][field]={'difference':diff(ids),'ci95':bootstrap_ci(ids,diff)}
        groups={}
        for c in ids:
            groups.setdefault('duration:'+records[c]['_bucket'],[]).append(c)
            n=len(records[c]['conversation']);label='1-10' if n<=10 else '11-20' if n<=20 else '21-50' if n<=50 else '>50'
            groups.setdefault('turns:'+label,[]).append(c)
            groups.setdefault('category:'+str(gold[c]['category']),[]).append(c)
        slices[arm]={g:{'calls':len(cs),'scores':{f:statistics[arm][f](cs) for f in SELECT_FIELDS}} for g,cs in groups.items()}
    reference=read(REFERENCE)
    result={'partition':partition,'calls':len(ids),'design_sha256':file_hash(EXPERIMENT/'design.json'),
            'exploratory':True,'metrics':metrics,'paired_minus_adopted':paired,'slices':slices,
            'study_usage':usage(out),'arm_usage':{a:usage(out,STAGES[a]) for a in manifest['arms']},
            'review':{a:audit(rows,gold) for a,rows in arms.items()},
            'novelty':{a:novelty_summary(novelty_rows(rows,records,reference)) for a,rows in arms.items()},
            'selection_kappa_means':{a:sum(metrics[a][f] for f in SELECT_FIELDS)/len(SELECT_FIELDS) for a in arms},
            'scope':'Only bounded call-level fields can change. Four turn-label F1 metrics are locked by design.'}
    if partition=='test':
        from coding.qual_kit import read_sheet
        human=read_sheet(ROOT/'runs/agent/qualification_review/adjudicated_after_C_v1/adjudicated_sheet.csv')
        result['qualification']={a:qualification(rows,human) for a,rows in arms.items()}
    write_json(str(EXPERIMENT/(partition+'_summary.json')),result)
    print('MAS_SCORES',partition,json.dumps(result['selection_kappa_means']),flush=True)
    print('MAS_USAGE',partition,json.dumps(result['study_usage']),flush=True)


def select():
    design=validate_design();d=read(EXPERIMENT/'dev_summary.json')
    path=EXPERIMENT/'selection.json'
    if path.exists():raise ValueError('Selection already frozen')
    def best(names):return sorted(names,key=lambda a:(-d['selection_kappa_means'][a],len(STAGES[a]),a))[0]
    selected={'mas':best(design['selection']['mas_candidates']),
              'compute_control':best(design['selection']['compute_control_candidates']),
              'design_sha256':file_hash(EXPERIMENT/'design.json'),'dev_summary_sha256':file_hash(EXPERIMENT/'dev_summary.json'),
              'rule':design['selection'],'scores':d['selection_kappa_means'],
              'note':'Architecture comparison is frozen before new test inference. No per-field gold cherry-picking or post-test tuning.'}
    write_json(str(path),selected);print('FROZEN_SELECTION',json.dumps(selected),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','run','evaluate','select']);p.add_argument('--partition',choices=['dev','test'],default='dev');p.add_argument('--limit',type=int)
    a=p.parse_args()
    if a.action=='init':init()
    elif a.action=='run':run(a.partition,a.limit)
    elif a.action=='evaluate':evaluate(a.partition)
    else:select()
