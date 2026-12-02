"""Paired medium/high Sol development pilot. No test execution or test scoring."""
import argparse
import collections
import concurrent.futures
import copy
import datetime
import fcntl
import hashlib
import json
import sys
import threading
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.asu_responses_guard import AdaptiveGuard,Limits
from coding.asu_guarded import GuardStop
from coding.agent import digest
from coding.mas import request_for,validate_proposal,majority,merge
from coding.io_utils import ROOT,load_records,record_hash,file_hash,write_json
from tools.run_mas_study import BASE,PROFILE,REFERENCE,read,SELECT_FIELDS
from tools.evaluate_reviewed_results import prepared_statistics
from coding.labels import normalize_codes
from coding.agreement import bootstrap_ci
ROOT=Path(ROOT);EXPERIMENT=ROOT/'runs/agent/sol_effort_dev30_20261201'
ARMS={'single':['a'],'MAS':['a','b','judge'],'vote3':['a','b','c']}


def native_request(record,reference,profile,role,effort,peers=None):
    native=request_for(record,reference,profile,{'project_id':'routing_in_HTTP_header','model':'gpt6_sol','provider':'openai'},role,'judge' if peers is not None else 'independent',peers)
    return {'model':'openai/gpt6_sol','instructions':native['model_params']['system_prompt'],'input':native['query'],
        'reasoning':{'effort':effort},'max_output_tokens':32768,'store':False,
        'text':{'format':{'type':'json_schema',**native['model_params']['response_format']['json_schema']}},
        'request_source':'override_params','enable_search':False,'enable_history':False,'semantic_caching':False,
        'enhance_prompt':{'time':False,'date':False}}


def source_hashes():
    paths=[Path(__file__),ROOT/'coding/asu_responses_guard.py',ROOT/'coding/asu_guarded.py',ROOT/'coding/mas.py',
           ROOT/'coding/agent.py',ROOT/'coding/prompts.py',ROOT/'coding/schema.py',PROFILE,REFERENCE,
           ROOT/'qual_sample/coding_guide.md',ROOT/'codebook.txt',BASE/'dev_ablations/gaps_only_predictions.json',EXPERIMENT/'sample.json']
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def init():
    path=EXPERIMENT/'design.json'
    if path.exists():raise ValueError('Design already exists')
    sample=read(EXPERIMENT/'sample.json');probes={e:read(EXPERIMENT/f'preflight/responses_{e}.json') for e in ['medium','high']}
    for e,data in probes.items():
        if data.get('status')!='completed' or data.get('reasoning',{}).get('effort')!=e:raise ValueError('Reasoning not confirmed')
        if not data.get('createai_metadata',{}).get('usage_metric'):raise ValueError('Quota telemetry not confirmed')
    d={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'partition':'development_only','test_forbidden':True,
        'call_ids':sample['calls'],'conditions':['medium','high'],'arms':ARMS,'model':'openai/gpt6_sol','input_usd_per_million':2.,'output_usd_per_million':10.,
        'matched_luna_design_sha256':file_hash(ROOT/'runs/agent/luna_effort_dev30_20261201/design.json'),
        'temperature':'Omitted: unsupported in ASU Sol catalog. Same supported settings in both conditions.',
        'max_output_tokens':32768,'contract_repairs':1,'sample_sha256':file_hash(EXPERIMENT/'sample.json'),
        'source_hashes':source_hashes(),'pairing':'Same 30 calls and prompt/schema/role/merge contract across reasoning conditions.',
        'order':'Interleave medium/high per call; reverse the first condition on alternating calls.',
        'cost':'Shared stages counted once for actual study cost and separately for logical arm costs. Include thinking tokens from native ASU metadata.',
        'runtime':'Interleaved shared run; report actual wall time and per-request network latency, not invented independent-arm wall times.',
        'selection':'Descriptive paired field metrics, repair/fallback rates, cost and latency. No test run or broad superiority claim from n=30.',
        'previous_experiment_hashes':{str(p.relative_to(ROOT)):file_hash(p) for p in [ROOT/'runs/agent/luna_effort_dev30_20261201/design.json',ROOT/'runs/agent/luna_effort_dev30_20261201/manifest.json',ROOT/'runs/agent/mas_20261130_v2/test_run/manifest.json']}}
    write_json(str(path),d);print('SOL_FROZEN_DESIGN',file_hash(path))


def design():
    d=read(EXPERIMENT/'design.json')
    if d['source_hashes']!=source_hashes():raise ValueError('Frozen pilot sources changed')
    if len(d['call_ids'])!=30 or d['partition']!='development_only' or not d['test_forbidden']:raise ValueError('Invalid scope')
    return d


def run():
    d=design();records=load_records();base={p['call_id']:p for p in read(BASE/'dev_ablations/gaps_only_predictions.json')['predictions']}
    profile=read(PROFILE);reference=read(REFERENCE);pre=read(EXPERIMENT/'preflight/responses_high.json')['createai_metadata']['usage_metric']
    bootstrap=read(ROOT/'runs/agent/mas_20261130_v2/service_bootstrap_20261201.json')
    limits=Limits(bootstrap['project_id'],pre['tpm'],pre['cost_per_month'],pre['cost_per_month_used']+pre['total_token_cost'],input_price=2.,output_price=10.)
    guard=AdaptiveGuard(limits,EXPERIMENT/'quota_ledger.json');started=time.monotonic();stop=threading.Event();counter=0;lock=threading.Lock()
    manifest={'status':'running','partition':'development_only','calls':30,'conditions':d['conditions'],'design_sha256':file_hash(EXPERIMENT/'design.json'),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write_json(str(EXPERIMENT/'manifest.json'),manifest)
    def stage(cid,effort,name,role,peers=None):
        nonlocal counter
        folder=EXPERIMENT/'conditions'/effort/'calls'/hashlib.sha256(cid.encode()).hexdigest()[:24]/name;folder.mkdir(parents=True,exist_ok=True)
        saved=folder/'result.json'
        if saved.exists():return read(saved).get('output')
        record=records[cid];request=native_request(record,reference,profile,role,effort,peers)
        begin=time.monotonic();queue_network=0;attempts=0
        for attempt in [1,2]:
            if stop.is_set():raise GuardStop('Pilot transport stopped')
            req=folder/f'request_{attempt:03d}.json';response_path=folder/f'response_{attempt:03d}.json';write_json(str(req),request)
            if response_path.exists():raw=read(response_path);elapsed=0
            else:
                try:raw,elapsed=guard.post(request)
                except GuardStop:stop.set();raise
                write_json(str(response_path),raw)
            queue_network+=elapsed;attempts+=1
            with lock:
                counter+=1
                if counter%5==0:print('SOL_HTTP',counter,'completed_stages',guard.state['completed'],'concurrency',guard.state['concurrency'],'project_reserved_usd',round(guard.state['spent'],6),flush=True)
            output=None
            try:
                if raw.get('reasoning',{}).get('effort')!=effort:
                    stop.set();raise GuardStop('Effective reasoning mismatch')
                if raw.get('model') not in ['openai/gpt6_sol','gpt6_sol','gpt-6-sol']:
                    stop.set();raise GuardStop('Effective model mismatch')
                if raw.get('status')!='completed':raise ValueError('Model response incomplete: '+str(raw.get('incomplete_details')))
                text=raw.get('output_text')
                if text is None:text=''.join(c.get('text','') for o in raw.get('output',[]) if o.get('type')=='message' for c in o.get('content',[]) if c.get('type')=='output_text')
                output=json.loads(text);output=validate_proposal(output,record,profile)
                write_json(str(saved),{'status':'accepted','output':output,'attempts':attempts,'network_seconds':queue_network,'elapsed_seconds':time.monotonic()-begin});return output
            except (ValueError,KeyError,TypeError) as error:
                if attempt==2:
                    write_json(str(saved),{'status':'failed','reason':str(error)[:1000],'attempts':attempts,'network_seconds':queue_network,'elapsed_seconds':time.monotonic()-begin});return None
                query=json.loads(request['input']);query['validation_repair']={'error':str(error)[:1000],'previous_output':output,'instruction':'Correct only the contract using the same original source; never invent evidence.'};request['input']=json.dumps(query,ensure_ascii=False)
    def process(task):
        cid,effort=task;folder=EXPERIMENT/'conditions'/effort/'calls'/hashlib.sha256(cid.encode()).hexdigest()[:24];saved=folder/'arms.json'
        if saved.exists():return cid,effort
        if base[cid]['input_hash']!=record_hash(records[cid]):raise ValueError('Source fingerprint differs')
        props={}
        for name,role in [('a','context'),('b','sequence'),('c','evidence')]:props[name]=stage(cid,effort,name,role)
        props['judge']=stage(cid,effort,'judge','evidence',[props[n] for n in ['a','b'] if props[n]])
        results={};fails={}
        for arm in ARMS:
            proposal=majority([props[n] for n in ARMS[arm]],base[cid]) if arm=='vote3' else props['a' if arm=='single' else 'judge']
            try:
                if proposal is None:raise ValueError('No valid final proposal')
                results[arm]=merge(base[cid],proposal,records[cid],reference,profile)
            except (ValueError,KeyError,TypeError) as error:results[arm]=copy.deepcopy(base[cid]);fails[arm]=str(error)[:800]
        write_json(str(folder/'merge_failures.json'),fails);write_json(str(saved),results);return cid,effort
    tasks=[]
    for i,cid in enumerate(d['call_ids']):
        for effort in (['medium','high'] if i%2==0 else ['high','medium']):tasks.append((cid,effort))
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            for count,result in enumerate(pool.map(process,tasks),1):
                if count%2==0:print('SOL_CASE_CONDITIONS',count,'/60',flush=True)
    except GuardStop as error:
        manifest.update(status='stopped_by_guard',reason=str(error));raise
    else:
        for effort in d['conditions']:
            for arm in ARMS:
                rows=[read(EXPERIMENT/'conditions'/effort/'calls'/hashlib.sha256(c.encode()).hexdigest()[:24]/'arms.json')[arm] for c in d['call_ids']]
                write_json(str(EXPERIMENT/'conditions'/effort/(arm+'_predictions.json')),{'predictions':rows})
        manifest['status']='complete'
    finally:
        manifest.update(ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),wall_seconds=time.monotonic()-started)
        write_json(str(EXPERIMENT/'manifest.json'),manifest)
    print('SOL_DEV30_COMPLETE',manifest['wall_seconds'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','run']);a=p.parse_args()
    if a.action=='init':init()
    else:
        with (EXPERIMENT/'runner.lock').open('a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
