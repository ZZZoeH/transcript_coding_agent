"""Paired Luna medium development-only few-shot experiment with one shared example bank."""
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
from coding.fewshot_call_examples import build_bank,add_demonstrations,bank_hash
from tools.run_luna_effort_dev30 import native_request as development_request
from tools.run_mas_study import BASE,PROFILE,REFERENCE,read,SELECT_FIELDS

ROOT=Path(ROOT);EXPERIMENT=ROOT/'runs/agent/luna_fewshot_dev80_20261201'
CONDITIONS={'no_examples':'openai/gpt6_luna','shared_8_examples':'openai/gpt6_luna'}
ARMS={'single':['a'],'MAS':['a','b','judge'],'vote3':['a','b','c']}
LOCKED=['caller_utterances','hook_phase.execution','hook_phase.exists','hook_phase.only_greeting_turns','hook_phase.caller_identification.organization']


def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def folder_for(model,cid):return EXPERIMENT/'conditions'/model/'calls'/hashlib.sha256(cid.encode()).hexdigest()[:24]


def native_request(record,reference,profile,role,condition,bank,peers=None):
    wire=development_request(record,reference,profile,role,'medium',peers)
    return add_demonstrations(wire,record,bank,condition)


def source_hashes():
    paths=[Path(__file__),ROOT/'coding/fewshot_call_examples.py',ROOT/'coding/asu_medium_test_guard.py',
        ROOT/'coding/asu_responses_guard.py',ROOT/'coding/asu_guarded.py',ROOT/'tools/run_luna_effort_dev30.py',
        ROOT/'tools/run_medium_test.py',PROFILE,REFERENCE,BASE/'dev_ablations/gaps_only_predictions.json',BASE/'dev_ids.txt',
        ROOT/'codebook.txt',ROOT/'qual_sample/coding_guide.md',EXPERIMENT/'examples.json',
        *[ROOT/('coding/'+name+'.py') for name in ['agent','prompts','schema','mas','dev_profiles','reviewed_policies','novelty','novelty_refinement','labels','io_utils']],
        *sorted((ROOT/'transcript_inputs').glob('input*.json'))]
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def init():
    if (EXPERIMENT/'design.json').exists():raise ValueError('Development design already exists')
    ids=read_ids(BASE/'dev_ids.txt');test=read_ids(ROOT/'splits/test_ids.txt');records=load_records();profile=read(PROFILE)
    if len(ids)!=80 or len(set(ids))!=80 or not set(ids)<=set(read_ids(ROOT/'splits/dev_ids.txt')) or set(ids)&set(test):
        raise ValueError('Preserve the existing 80 development calls, disjoint from test')
    rows=read(BASE/'dev_ablations/gaps_only_predictions.json')['predictions']
    if [r['call_id'] for r in rows]!=ids or any(r['input_hash']!=record_hash(records[r['call_id']]) for r in rows):
        raise ValueError('Saved development base/source differs')
    bank=build_bank(records,profile,ids,test);write_json(str(EXPERIMENT/'examples.json'),bank)
    from coding.labels import normalize_codes
    from collections import Counter
    gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    catalog=read(EXPERIMENT/'preflight/model_catalog.json');price={'input':float(catalog['pricing']['prompt'])*1e6,'output':float(catalog['pricing']['completion'])*1e6}
    protected=[ROOT/'runs/agent/medium_test_20261201/design.json',ROOT/'runs/agent/medium_test_20261201/manifest.json',ROOT/'runs/agent/medium_test_20261201/summary.json',ROOT/'deliverables/MEDIUM_TEST_RESULTS_2026-12-01.json']
    protected += sorted((ROOT/'runs/agent/medium_test_20261201/models').glob('*/*_predictions.json'))
    d={'version':'luna-fewshot-dev80-v1-20261201','created_utc':now(),'partition':'development_only','test_forbidden':True,'call_ids':ids,
       'model':'openai/gpt6_luna','conditions':CONDITIONS,'reasoning_effort':'medium','arms':ARMS,'max_output_tokens':32768,'contract_repairs':1,
       'prices_usd_per_million':{'openai/gpt6_luna':price},'demonstrations_per_treatment_request':8,'examples_sha256':bank['examples_sha256'],
       'demonstration_ids':bank['call_ids'],'locked_paths':LOCKED,'source_hashes':source_hashes(),
       'protected_test_artifact_hashes':{str(p.relative_to(ROOT)):file_hash(p) for p in protected},
       'evaluation_category_counts':dict(Counter(gold[c]['category'] for c in ids)),
       'evaluation_consent_counts':dict(Counter(str(gold[c]['hook_phase']['consent']) for c in ids)),
       'primary_fields':['category','hook_phase.consent'],
       'primary_metrics':['Cohen kappa','accuracy','balanced accuracy','per-class precision/recall','consent false positives/false negatives'],
       'analysis':'Paired whole-call bootstrap, 1000 rounds, seed 598. Report all arms and all secondary bounded fields. Only three consent-positive calls; no rare-positive generalization claim.',
       'few_shot':'One fixed bank of eight full fitting transcripts with released category/consent labels only. Same bank/order for every target and role including judge. No human annotations or synthetic teacher labels added.',
       'control':'Fresh contemporary no-example requests with identical parameters/common demonstration explanation; only the demonstration list differs. Same label/merge/repair contract; other base fields remain inherited.',
       'schedule':'Interleave no-example/eight-example conditions per call and alternate first condition, under one project guard.',
       'policy':'No test inference/scoring, no human outcome scoring on test, no target/example overlap, no result-guided example selection or prompt changes.'}
    write_json(str(EXPERIMENT/'design.json'),d);print('FEWSHOT_DEVELOPMENT_FROZEN',file_hash(EXPERIMENT/'design.json'),flush=True)


def design():
    d=read(EXPERIMENT/'design.json')
    if d['source_hashes']!=source_hashes():raise ValueError('Frozen few-shot inference inputs changed')
    if any(file_hash(ROOT/p)!=h for p,h in d['protected_test_artifact_hashes'].items()):raise ValueError('Protected prior test artifact changed')
    if d['partition']!='development_only' or not d['test_forbidden'] or len(d['call_ids'])!=80 or d['reasoning_effort']!='medium':raise ValueError('Frozen development scope differs')
    return d


def parse_output(raw,condition):
    from tools.run_medium_test import parse_output as parse_medium
    return parse_medium(raw,'luna')


def run():
    d=design();manifest_path=EXPERIMENT/'manifest.json'
    previous=read(manifest_path) if manifest_path.exists() else {}
    if previous.get('status')=='complete':print('FEWSHOT_DEV80_ALREADY_COMPLETE; no API requests',flush=True);return
    quota=read(EXPERIMENT/'preflight/confirmed_limits.json');u=quota['usage']
    limits=Limits(quota['project_id'],u['tpm'],u['cost_per_month'],u['cost_per_month_used']+u['total_token_cost'])
    guard=MediumTestGuard(limits,EXPERIMENT/'quota_ledger.json',d['prices_usd_per_million'])
    records=load_records();base={p['call_id']:p for p in read(BASE/'dev_ablations/gaps_only_predictions.json')['predictions']}
    profile=read(PROFILE);reference=read(REFERENCE);bank=read(EXPERIMENT/'examples.json');stop=threading.Event();lock=threading.Lock();started=time.monotonic()
    manifest={'status':'running','partition':d['partition'],'calls_per_condition':80,'conditions':CONDITIONS,'reasoning_effort':'medium','design_sha256':file_hash(EXPERIMENT/'design.json'),
        'started_utc':previous.get('started_utc',now()),'sessions':previous.get('sessions',[]),'prior_wall_seconds':previous.get('wall_seconds',0.)}
    session={'started_utc':now()};completed=0
    write_json(str(manifest_path),manifest)
    def stage(cid,model,name,role,peers=None):
        folder=folder_for(model,cid)/name;folder.mkdir(parents=True,exist_ok=True);saved=folder/'result.json'
        if saved.exists():return read(saved).get('output')
        request=native_request(records[cid],reference,profile,role,model,bank,peers)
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
            results[arm]['fewshot_dev_provenance']={'model':CONDITIONS[model],'condition':model,'demonstration_count':8 if model=='shared_8_examples' else 0,'examples_sha256':d['examples_sha256'],'reasoning_effort':'medium','arm':arm,'whole_record_base_fallback':arm in failures,
                'note':'Existing full-codebook provider metadata belongs to the inherited base; this model owns only the declared bounded pass.'}
        write_json(str(folder/'merge_failures.json'),failures);write_json(str(saved),results)
        return model,cid
    tasks=[(m,cid) for i,cid in enumerate(d['call_ids']) for m in (['no_examples','shared_8_examples'] if i%2==0 else ['shared_8_examples','no_examples'])]
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            futures=[pool.submit(process,t) for t in tasks]
            try:
                for future in concurrent.futures.as_completed(futures):
                    future.result();completed+=1
                    if completed%10==0:
                        print('FEWSHOT_DEV80_PROGRESS',completed,'/160','responses',guard.state['completed'],'USD',round(guard.state['recorded_request_cost'],6),'concurrency',guard.state['concurrency'],'peak_TPM',guard.state['peak_provider_tokens'],flush=True)
            except BaseException:
                stop.set()
                for f in futures:f.cancel()
                raise
        for model in CONDITIONS:
            for arm in ARMS:
                rows=[read(folder_for(model,cid)/'arms.json')[arm] for cid in d['call_ids']]
                write_json(str(EXPERIMENT/'conditions'/model/(arm+'_predictions.json')),{'predictions':rows})
        manifest['status']='complete'
    except BaseException as error:
        manifest.update(status='stopped',reason=str(error)[:1000]);raise
    finally:
        elapsed=time.monotonic()-started;session.update(ended_utc=now(),wall_seconds=elapsed,status=manifest['status'])
        manifest['sessions'].append(session);manifest.update(ended_utc=now(),wall_seconds=manifest['prior_wall_seconds']+elapsed,completed_call_condition_pairs=len(list((EXPERIMENT/'conditions').glob('*/calls/*/arms.json'))))
        write_json(str(manifest_path),manifest)
    print('FEWSHOT_DEV80_COMPLETE',manifest['wall_seconds'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init','run']);args=parser.parse_args()
    if args.action=='init':init()
    else:
        with (EXPERIMENT/'runner.lock').open('a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
