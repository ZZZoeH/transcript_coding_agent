"""Frozen Luna/Sol medium test; retain checkpoints and never tune on test outcomes."""
import argparse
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
from coding.asu_medium_test_guard import MediumTestGuard
from coding.asu_responses_guard import Limits
from coding.asu_guarded import GuardStop
from coding.io_utils import ROOT,load_records,read_ids,record_hash,file_hash,write_json
from coding.mas import validate_proposal,majority,merge
from tools.run_luna_effort_dev30 import native_request as development_request
from tools.run_mas_study import BASE,PROFILE,REFERENCE,read,SELECT_FIELDS

ROOT=Path(ROOT);EXPERIMENT=ROOT/'runs/agent/medium_test_20261201'
MODELS={'luna':'openai/gpt6_luna','sol':'openai/gpt6_sol'}
ARMS={'single':['a'],'MAS':['a','b','judge'],'vote3':['a','b','c']}
LOCKED=['caller_utterances','hook_phase.execution','hook_phase.exists','hook_phase.only_greeting_turns','hook_phase.caller_identification.organization']


def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def folder_for(model,cid):return EXPERIMENT/'models'/model/'calls'/hashlib.sha256(cid.encode()).hexdigest()[:24]


def native_request(record,reference,profile,role,model,peers=None):
    if model not in MODELS:raise ValueError('Unknown test model')
    wire=development_request(record,reference,profile,role,'medium',peers)
    wire['model']=MODELS[model]
    return wire


def source_hashes():
    paths=[Path(__file__),ROOT/'coding/asu_medium_test_guard.py',ROOT/'coding/asu_responses_guard.py',ROOT/'coding/asu_guarded.py',
        ROOT/'tools/run_luna_effort_dev30.py',ROOT/'tools/run_sol_effort_dev30.py',PROFILE,REFERENCE,
        BASE/'test_ablations/gaps_only_predictions.json',BASE/'test_ids.txt',ROOT/'splits/test_ids.txt',
        ROOT/'codebook.txt',ROOT/'qual_sample/coding_guide.md',EXPERIMENT/'preflight/model_catalog.json',
        *[ROOT/('coding/'+s+'.py') for s in ['agent','prompts','schema','mas','dev_profiles','reviewed_policies','novelty','novelty_refinement','labels','io_utils']],
        *sorted((ROOT/'transcript_inputs').glob('input*.json'))]
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def init():
    if (EXPERIMENT/'design.json').exists():raise ValueError('Test design already exists')
    ids=read_ids(BASE/'test_ids.txt')
    if len(ids)!=583 or len(set(ids))!=583 or ids!=read_ids(ROOT/'splits/test_ids.txt'):
        raise ValueError('Existing 583-call test order must be preserved')
    if set(ids)&set(read_ids(ROOT/'splits/dev_ids.txt')):raise ValueError('Development/test IDs overlap')
    rows=read(BASE/'test_ablations/gaps_only_predictions.json')['predictions']
    if [p['call_id'] for p in rows]!=ids:raise ValueError('Saved adopted test predictions differ')
    records=load_records()
    if any(p['input_hash']!=record_hash(records[p['call_id']]) for p in rows):raise ValueError('Source transcript fingerprint differs')
    catalog=read(EXPERIMENT/'preflight/model_catalog.json')
    prices={k:{'input':float(catalog[k]['pricing']['prompt'])*1e6,'output':float(catalog[k]['pricing']['completion'])*1e6} for k in MODELS.values()}
    preserved=[ROOT/'runs/agent/mas_20261130_v2/test_run/manifest.json']
    for m in MODELS:
        previous=ROOT/('runs/agent/'+m+'_effort_dev30_20261201')
        preserved += [previous/'design.json',previous/'manifest.json',previous/'summary.json']
    d={'version':'medium-test-v1-20261201','created_utc':now(),'partition':'existing_exploratory_test','call_ids':ids,
       'models':MODELS,'reasoning_effort':'medium','arms':ARMS,'max_output_tokens':32768,'contract_repairs':1,
       'prices_usd_per_million':prices,'owned_fields':'Same eight bounded call-level fields as development; coupled failure-reason clearing retained.',
       'locked_paths':LOCKED,'prior_test_inspection':True,'user_authorized_test':True,
       'policy':'Freeze before new test inference. No high requests, prompt changes, outcome-guided reruns, per-field architecture selection or dropped failures.',
       'few_shot':{'bounded_pass_demonstrations':0,'base_pipeline':'Saved adopted reviewed/gap-filled predictions inherit a full-codebook profile with 8 retrieved examples per request from 72 fitting snippets in 68 calls. Test cases and human test answers are not demonstrations.'},
       'pairing':'Same 583 calls, role/codebook/schema/merge/repair contract across models and arms. Judge inputs derive from each model; A/B stages shared within each model.',
       'schedule':'Interleave Luna/Sol per call and alternate which model is enqueued first. One shared project TPM/budget guard.',
       'quota_policy':'Full available task budget with conservative per-request reservations; no allocation reserved for unrelated tasks.',
       'report':'All prespecified field scores; paired whole-call intervals (1000 rounds, seed 598), human qualification outcomes on existing finalized 50-call subset, costs, failures, fallbacks and shared wall time. Do not claim confirmatory generalization.',
       'source_hashes':source_hashes(),'prior_artifact_hashes':{str(p.relative_to(ROOT)):file_hash(p) for p in preserved}}
    write_json(str(EXPERIMENT/'design.json'),d)
    print('MEDIUM_TEST_FROZEN',file_hash(EXPERIMENT/'design.json'),'calls',len(ids),'models',list(MODELS),flush=True)


def design():
    d=read(EXPERIMENT/'design.json')
    if d['source_hashes']!=source_hashes():raise ValueError('Frozen test source/input files changed')
    if any(file_hash(ROOT/p)!=h for p,h in d['prior_artifact_hashes'].items()):raise ValueError('Earlier experiment artifacts changed')
    if d['reasoning_effort']!='medium' or len(d['call_ids'])!=583 or d['models']!=MODELS or d['arms']!=ARMS:
        raise ValueError('Frozen test contract differs')
    return d


def parse_output(raw,model):
    if raw.get('reasoning',{}).get('effort')!='medium':raise GuardStop('Returned reasoning effort differs from medium')
    returned=raw.get('model');native=MODELS[model].split('/')[1]
    if returned not in [MODELS[model],native,'gpt-6-'+model]:raise GuardStop('Returned model differs from frozen test model')
    if raw.get('status')!='completed':raise ValueError('Model response incomplete: '+str(raw.get('incomplete_details')))
    text=raw.get('output_text')
    if text is None:text=''.join(c.get('text','') for o in raw.get('output',[]) if o.get('type')=='message' for c in o.get('content',[]) if c.get('type')=='output_text')
    return json.loads(text)


def run():
    d=design();manifest_path=EXPERIMENT/'manifest.json'
    previous=read(manifest_path) if manifest_path.exists() else {}
    if previous.get('status')=='complete':print('MEDIUM_TEST_ALREADY_COMPLETE; no API requests',flush=True);return
    quota=read(EXPERIMENT/'preflight/confirmed_limits.json');u=quota['usage']
    limits=Limits(quota['project_id'],u['tpm'],u['cost_per_month'],u['cost_per_month_used']+u['total_token_cost'])
    guard=MediumTestGuard(limits,EXPERIMENT/'quota_ledger.json',d['prices_usd_per_million'])
    records=load_records();base={p['call_id']:p for p in read(BASE/'test_ablations/gaps_only_predictions.json')['predictions']}
    profile=read(PROFILE);reference=read(REFERENCE);stop=threading.Event();lock=threading.Lock();started=time.monotonic()
    manifest={'status':'running','partition':d['partition'],'calls_per_model':583,'models':MODELS,'reasoning_effort':'medium','design_sha256':file_hash(EXPERIMENT/'design.json'),
        'started_utc':previous.get('started_utc',now()),'sessions':previous.get('sessions',[]),'prior_wall_seconds':previous.get('wall_seconds',0.)}
    session={'started_utc':now()};completed=0
    write_json(str(manifest_path),manifest)
    def stage(cid,model,name,role,peers=None):
        folder=folder_for(model,cid)/name;folder.mkdir(parents=True,exist_ok=True);saved=folder/'result.json'
        if saved.exists():return read(saved).get('output')
        request=native_request(records[cid],reference,profile,role,model,peers)
        begin=time.monotonic();network=0.;attempts=0
        for attempt in [1,2]:
            if stop.is_set():raise GuardStop('Test dispatch stopped')
            request_path=folder/f'request_{attempt:03d}.json';response_path=folder/f'response_{attempt:03d}.json';ticket=folder/f'transport_{attempt:03d}.json'
            if request_path.exists() and digest(read(request_path))!=digest(request):raise GuardStop('Checkpoint request changed')
            write_json(str(request_path),request)
            if response_path.exists():
                raw=read(response_path);elapsed=read(ticket).get('network_seconds',0.) if ticket.exists() else 0.
            else:
                if ticket.exists():raise GuardStop('Unresolved prior transmission; inspect checkpoint before retry')
                write_json(str(ticket),{'status':'reserved_or_transmitting','request_sha256':digest(request),'started_utc':now()})
                try:raw,elapsed=guard.post(request)
                except GuardStop as error:
                    stop.set();write_json(str(ticket),{'status':'stopped_or_unknown_charge','request_sha256':digest(request),'reason':str(error),'ended_utc':now()});raise
                write_json(str(response_path),raw)
                write_json(str(ticket),{'status':'response_saved','request_sha256':digest(request),'network_seconds':elapsed,'ended_utc':now()})
            network+=elapsed;attempts+=1;output=None
            try:
                output=parse_output(raw,model);output=validate_proposal(output,records[cid],profile)
                write_json(str(saved),{'status':'accepted','output':output,'attempts':attempts,'network_seconds':network,'elapsed_seconds':time.monotonic()-begin});return output
            except GuardStop:stop.set();raise
            except (ValueError,KeyError,TypeError) as error:
                if attempt==2:
                    write_json(str(saved),{'status':'failed','reason':str(error)[:1000],'attempts':attempts,'network_seconds':network,'elapsed_seconds':time.monotonic()-begin});return None
                query=json.loads(request['input']);query['validation_repair']={'error':str(error)[:1000],'previous_output':output,'instruction':'Correct only the contract using the same original source; never invent evidence.'};request['input']=json.dumps(query,ensure_ascii=False)
    def process(task):
        model,cid=task;folder=folder_for(model,cid);saved=folder/'arms.json'
        if saved.exists():return model,cid
        props={}
        for name,role in [('a','context'),('b','sequence'),('c','evidence')]:props[name]=stage(cid,model,name,role)
        props['judge']=stage(cid,model,'judge','evidence',[props[n] for n in ['a','b'] if props[n]])
        results={};failures={}
        for arm in ARMS:
            proposal=majority([props[n] for n in ARMS[arm]],base[cid]) if arm=='vote3' else props['a' if arm=='single' else 'judge']
            try:
                if proposal is None:raise ValueError('No valid final proposal')
                results[arm]=merge(base[cid],proposal,records[cid],reference,profile)
            except (ValueError,KeyError,TypeError) as error:results[arm]=copy.deepcopy(base[cid]);failures[arm]=str(error)[:800]
            results[arm]['medium_test_provenance']={'model':MODELS[model],'reasoning_effort':'medium','arm':arm,'whole_record_base_fallback':arm in failures,
                'note':'Existing full-codebook provider metadata belongs to the inherited base; this model owns only the declared bounded pass.'}
        write_json(str(folder/'merge_failures.json'),failures);write_json(str(saved),results)
        return model,cid
    tasks=[(m,cid) for i,cid in enumerate(d['call_ids']) for m in (['luna','sol'] if i%2==0 else ['sol','luna'])]
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            futures=[pool.submit(process,t) for t in tasks]
            try:
                for future in concurrent.futures.as_completed(futures):
                    future.result();completed+=1
                    if completed%10==0:
                        print('MEDIUM_TEST_PROGRESS',completed,'/1166','responses',guard.state['completed'],'USD',round(guard.state['recorded_request_cost'],6),'concurrency',guard.state['concurrency'],'peak_TPM',guard.state['peak_provider_tokens'],flush=True)
            except BaseException:
                stop.set()
                for f in futures:f.cancel()
                raise
        for model in MODELS:
            for arm in ARMS:
                rows=[read(folder_for(model,cid)/'arms.json')[arm] for cid in d['call_ids']]
                write_json(str(EXPERIMENT/'models'/model/(arm+'_predictions.json')),{'predictions':rows})
        manifest['status']='complete'
    except BaseException as error:
        manifest.update(status='stopped',reason=str(error)[:1000]);raise
    finally:
        elapsed=time.monotonic()-started;session.update(ended_utc=now(),wall_seconds=elapsed,status=manifest['status'])
        manifest['sessions'].append(session);manifest.update(ended_utc=now(),wall_seconds=manifest['prior_wall_seconds']+elapsed,completed_call_model_pairs=len(list((EXPERIMENT/'models').glob('*/calls/*/arms.json'))))
        write_json(str(manifest_path),manifest)
    print('MEDIUM_TEST_COMPLETE',manifest['wall_seconds'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init','run']);args=parser.parse_args()
    if args.action=='init':init()
    else:
        with (EXPERIMENT/'runner.lock').open('a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
