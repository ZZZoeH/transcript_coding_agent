"""Frozen Luna medium few-shot test extension; preserve development bank and historical controls."""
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

ROOT=Path(ROOT);EXPERIMENT=ROOT/'runs/agent/luna_fewshot_test_20261201'
CONDITIONS={'shared_8_examples':'openai/gpt6_luna'}
DEVELOPMENT=ROOT/'runs/agent/luna_fewshot_dev80_20261201'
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
        ROOT/'tools/run_medium_test.py',DEVELOPMENT/'design.json',DEVELOPMENT/'examples.json',ROOT/'splits/test_ids.txt',PROFILE,REFERENCE,BASE/'test_ablations/gaps_only_predictions.json',BASE/'test_ids.txt',
        ROOT/'codebook.txt',ROOT/'qual_sample/coding_guide.md',EXPERIMENT/'examples.json',
        *[ROOT/('coding/'+name+'.py') for name in ['agent','prompts','schema','mas','dev_profiles','reviewed_policies','novelty','novelty_refinement','labels','io_utils']],
        *sorted((ROOT/'transcript_inputs').glob('input*.json'))]
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def init():
    if (EXPERIMENT/'design.json').exists():raise ValueError('Test design already exists')
    from tools.run_luna_fewshot_dev80 import design as development_design
    dev=development_design();ids=read_ids(BASE/'test_ids.txt');records=load_records();profile=read(PROFILE)
    if len(ids)!=583 or len(set(ids))!=583 or ids!=read_ids(ROOT/'splits/test_ids.txt') or set(ids)&set(read_ids(ROOT/'splits/dev_ids.txt')):
        raise ValueError('Preserve exactly the existing 583 test IDs and order')
    rows=read(BASE/'test_ablations/gaps_only_predictions.json')['predictions']
    if [r['call_id'] for r in rows]!=ids or any(r['input_hash']!=record_hash(records[r['call_id']]) for r in rows):raise ValueError('Saved test base/source differs')
    bank=read(DEVELOPMENT/'examples.json')
    if bank_hash(bank['examples'])!=dev['examples_sha256'] or set(bank['call_ids'])&set(ids):raise ValueError('Changed or leaking development bank')
    (EXPERIMENT/'examples.json').write_bytes((DEVELOPMENT/'examples.json').read_bytes())
    catalog=read(EXPERIMENT/'preflight/model_catalog.json');price={'input':float(catalog['pricing']['prompt'])*1e6,'output':float(catalog['pricing']['completion'])*1e6}
    preserved={**dev['protected_test_artifact_hashes'],str((DEVELOPMENT/'manifest.json').relative_to(ROOT)):file_hash(DEVELOPMENT/'manifest.json'),str((DEVELOPMENT/'summary.json').relative_to(ROOT)):file_hash(DEVELOPMENT/'summary.json')}
    preserved.update({str(p.relative_to(ROOT)):file_hash(p) for p in sorted((ROOT/'deliverables/medium_test_v4/luna').glob('*_predictions.json.gz'))})
    d={'version':'luna-fewshot-test-v1-20261201','created_utc':now(),'partition':'existing_exploratory_test','user_authorized_test':True,'call_ids':ids,
       'model':'openai/gpt6_luna','conditions':CONDITIONS,'reasoning_effort':'medium','arms':ARMS,'max_output_tokens':32768,'contract_repairs':1,
       'prices_usd_per_million':{'openai/gpt6_luna':price},'demonstrations_per_treatment_request':8,'examples_sha256':bank['examples_sha256'],
       'demonstration_ids':bank['call_ids'],'locked_paths':LOCKED,'source_hashes':source_hashes(),'prior_artifact_hashes':preserved,
       'development_design_sha256':file_hash(DEVELOPMENT/'design.json'),'development_examples_file_sha256':file_hash(DEVELOPMENT/'examples.json'),
       'primary_fields':['category','hook_phase.consent'],'analysis':'All 583 test calls after completion; primary categorical agreement, accuracy, balanced accuracy, per-class precision/recall and raw consent errors. All secondary bounded scores, existing 50-call human outcomes, paired whole-call intervals (1000 draws, seed 598), failures/costs.',
       'few_shot':'Exact eight full fitting transcripts and released category/consent labels from completed development comparison, in the same order for every role/target/judge. No new labels, example retrieval or post-test tuning.',
       'control':'Reuse saved Luna medium no-example predictions from Version 4 on the same test IDs. Historical service window; common demonstration-contract wording was added in Version 5, so this is an exploratory version contrast, not a contemporaneous isolated few-shot causal effect. Inherited adopted base and merge/schema policy are shared.',
       'schedule':'One fixed eight-example condition; context A, sequence B, independent evidence C, and A/B evidence judge. A/B shared across the three logical arms under one project TPM/budget guard.',
       'policy':'Freeze before new test inference; report every call and predefined field, including failures. No result-guided prompt/bank changes, outcome retries or per-field pipeline adoption. Prior test was already inspected; no confirmatory holdout claim.'}
    write_json(str(EXPERIMENT/'design.json'),d)
    print('FEWSHOT_TEST_FROZEN',file_hash(EXPERIMENT/'design.json'),flush=True)


def design():
    d=read(EXPERIMENT/'design.json')
    if d['source_hashes']!=source_hashes():raise ValueError('Frozen few-shot test inference inputs changed')
    if any(file_hash(ROOT/p)!=h for p,h in d['prior_artifact_hashes'].items()):raise ValueError('Earlier artifacts changed')
    if d['partition']!='existing_exploratory_test' or not d['user_authorized_test'] or len(d['call_ids'])!=583 or d['reasoning_effort']!='medium' or d['conditions']!=CONDITIONS:raise ValueError('Frozen test scope differs')
    if file_hash(EXPERIMENT/'examples.json')!=d['development_examples_file_sha256']:raise ValueError('Development example file changed')
    return d


def parse_output(raw,condition):
    from tools.run_medium_test import parse_output as parse_medium
    return parse_medium(raw,'luna')


def run():
    d=design();manifest_path=EXPERIMENT/'manifest.json'
    previous=read(manifest_path) if manifest_path.exists() else {}
    if previous.get('status')=='complete':print('FEWSHOT_TEST_ALREADY_COMPLETE; no API requests',flush=True);return
    quota=read(EXPERIMENT/'preflight/confirmed_limits.json');u=quota['usage']
    limits=Limits(quota['project_id'],u['tpm'],u['cost_per_month'],u['cost_per_month_used']+u['total_token_cost'])
    guard=MediumTestGuard(limits,EXPERIMENT/'quota_ledger.json',d['prices_usd_per_million'])
    records=load_records();base={p['call_id']:p for p in read(BASE/'test_ablations/gaps_only_predictions.json')['predictions']}
    profile=read(PROFILE);reference=read(REFERENCE);bank=read(EXPERIMENT/'examples.json');stop=threading.Event();lock=threading.Lock();started=time.monotonic()
    manifest={'status':'running','partition':d['partition'],'calls_per_condition':583,'conditions':CONDITIONS,'reasoning_effort':'medium','design_sha256':file_hash(EXPERIMENT/'design.json'),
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
            results[arm]['fewshot_test_provenance']={'model':CONDITIONS[model],'condition':model,'demonstration_count':8 if model=='shared_8_examples' else 0,'examples_sha256':d['examples_sha256'],'reasoning_effort':'medium','arm':arm,'whole_record_base_fallback':arm in failures,
                'note':'Existing full-codebook provider metadata belongs to the inherited base; this model owns only the declared bounded pass.'}
        write_json(str(folder/'merge_failures.json'),failures);write_json(str(saved),results)
        return model,cid
    tasks=[('shared_8_examples',cid) for cid in d['call_ids']]
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            futures=[pool.submit(process,t) for t in tasks]
            try:
                for future in concurrent.futures.as_completed(futures):
                    future.result();completed+=1
                    if completed%10==0:
                        print('FEWSHOT_TEST_PROGRESS',completed,'/583','responses',guard.state['completed'],'USD',round(guard.state['recorded_request_cost'],6),'concurrency',guard.state['concurrency'],'peak_TPM',guard.state['peak_provider_tokens'],flush=True)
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
    print('FEWSHOT_TEST_COMPLETE',manifest['wall_seconds'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init','run']);args=parser.parse_args()
    if args.action=='init':init()
    else:
        with (EXPERIMENT/'runner.lock').open('a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
