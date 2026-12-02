"""Checkpointed Luna medium single development ablations; test dispatch is forbidden."""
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
from coding.io_utils import ROOT,load_records,read_ids,file_hash,write_json
from coding.labels import normalize_codes
from coding.asu_guarded import GuardStop
from coding.asu_medium_test_guard import MediumTestGuard
from coding.asu_responses_guard import Limits
from coding.dev240_study import CORE,STABILITY,CANDIDATES,request,validate
from coding.fewshot_call_examples import bank_hash
from tools.run_medium_test import parse_output
from tools.run_mas_study import PROFILE,REFERENCE,read
ROOT=Path(ROOT);EXPERIMENT=ROOT/'runs/agent/luna_dev240_20261202'


def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def folder(condition,cid):return EXPERIMENT/'conditions'/condition/'calls'/hashlib.sha256(cid.encode()).hexdigest()[:24]


def source_hashes():
    paths=[Path(__file__),ROOT/'coding/dev240_selection.py',ROOT/'tools/run_luna_effort_dev30.py',ROOT/'tools/summarize_luna_fewshot_dev80.py',ROOT/'tools/run_luna_fewshot_dev80.py',ROOT/'tools/run_medium_test.py',ROOT/'tools/run_mas_study.py',PROFILE,REFERENCE,ROOT/'codebook.txt',ROOT/'qual_sample/coding_guide.md',ROOT/'splits/dev_ids.txt',ROOT/'splits/test_ids.txt',EXPERIMENT/'split.json',EXPERIMENT/'legacy8.json',EXPERIMENT/'bank1.json',EXPERIMENT/'bank2.json',*sorted((ROOT/'coding').glob('*.py')),*sorted((ROOT/'transcript_inputs').glob('input*.json'))]
    return {str(p.relative_to(ROOT)):file_hash(p) for p in paths}


def init():
    if (EXPERIMENT/'design.json').exists():raise ValueError('Design already exists')
    records=load_records();profile=read(PROFILE);split=read(EXPERIMENT/'split.json');ids=sorted(split['selection']+split['validation']);dev=set(read_ids(ROOT/'splits/dev_ids.txt'));test=set(read_ids(ROOT/'splits/test_ids.txt'))
    expected=dev-set(profile['fit_call_ids'])-{c for c in dev if normalize_codes(c,records[c]['codes'])['subcategory']=='accident_claim'}
    if set(ids)!=expected or len(ids)!=240 or len(set(ids))!=240 or set(ids)&test:raise ValueError('Existing 240-call development calibration pool differs')
    for name in ['bank1','bank2']:
        b=read(EXPERIMENT/(name+'.json'))
        if set(b['call_ids'])&set(ids) or not set(b['call_ids'])<=set(profile['fit_call_ids']) or bank_hash(b['examples'])!=b['examples_sha256']:raise ValueError('Demonstration leakage/hash mismatch')
    old=ROOT/'deliverables/luna_fewshot_dev80_v5/examples.json';(EXPERIMENT/'legacy8.json').write_bytes(old.read_bytes())
    protected=[*sorted((ROOT/'deliverables/medium_test_v4').rglob('*')),*sorted((ROOT/'deliverables/luna_fewshot_test_v6').rglob('*'))]
    protected += [ROOT/('runs/agent/'+run+'/'+name) for run in ['medium_test_20261201','luna_fewshot_test_20261201'] for name in ['manifest.json','quota_ledger.json','summary.json']]
    d={'version':'luna-dev240-single-v1-20261202','created_utc':now(),'partition':'development_only','test_forbidden':True,'call_ids':ids,'split':'Fixed 120 selection /120 validation; heuristic caller-script groups at Jaccard >=0.8 stay together. Each half has 96 telemarketing,20 government-vishing,4 company-vishing; consent positives 5/6. Historical development exposure remains.','core_conditions':CORE,'stability_conditions':STABILITY,'model':'openai/gpt6_luna','reasoning_effort':'medium','max_output_tokens':32768,'contract_repairs':1,'single_only':True,'prices_usd_per_million':{'openai/gpt6_luna':{'input':.2,'output':1.}},'owned_fields':'Same eight bounded fields as earlier studies; score category/consent plus all five release-label secondary fields. No full-codebook base recoding or test human outcome scoring.','examples':'Original eight-example and empty-list controls keep the earlier request contract. New banks have six category and six consent full-call demonstrations, field labels separated, <=1200 source words total; all fitting-only. New-bank fit sources with caller-script Jaccard >=0.8 to any evaluation call are excluded. No synthetic labels or teacher rationales.','conditions':'contrastive adds field-specific banks/identity separation guidance; evidence_first adds source-quoted structured observations and explicit speech-act/ambiguity checks, within the same single model request. These are package ablations, not solely changes in example count.','selection_rule':'Score only selection120 after all four core conditions complete. Compare contrastive/evidence_first against no_examples; eligibility requires category correct count no lower, consent false negatives no higher, and no increase in failed stages, plus either fewer consent false positives or a higher mean primary balanced accuracy. Rank eligible by mean(category balanced accuracy, consent balanced accuracy), then fewer consent false positives, then fixed condition order. If neither eligible, record no eligible improvement and choose a diagnostic parent with smallest FN excess, then category-error excess, then highest mean balanced accuracy. The parent is never replaced from validation results.','stability':'After parent selection is written, run its bank1 reversed order and seed2 bank on all240. These are sensitivity diagnostics, not another winner-selection opportunity. Score validation only after all six conditions complete.','analysis':'Report selection120, validation120, full240, original80 and remaining160, all six conditions, per-class precision/recall/confusion, abstentions, FP/FN, secondary scores, 1000 paired whole-call bootstrap draws seed598, and script-group paired validation intervals. No confirmatory holdout claim or multi-field hybrid adoption.','quota':'Same exclusive-task 750000 TPM/monthly actual budget policy with conservative per-request reservations and adaptive concurrency. Read designated key before every authenticated transmission. Stop on HTTP/usage/model mismatch; checkpoints avoid repeated successful transmissions.','source_hashes':source_hashes(),'protected_test_hashes':{str(p.relative_to(ROOT)):file_hash(p) for p in protected if p.is_file()}}
    write_json(str(EXPERIMENT/'design.json'),d);print('DEV240_DESIGN_FROZEN',file_hash(EXPERIMENT/'design.json'),flush=True)


def design():
    d=read(EXPERIMENT/'design.json')
    if d['source_hashes']!=source_hashes():raise ValueError('Frozen development inference/selection code changed')
    if any(file_hash(ROOT/p)!=h for p,h in d['protected_test_hashes'].items()):raise ValueError('Protected test artifact changed')
    if len(d['call_ids'])!=240 or not d['test_forbidden'] or d['partition']!='development_only':raise ValueError('Development scope differs')
    return d


def run():
    d=design();mp=EXPERIMENT/'manifest.json';previous=read(mp) if mp.exists() else {}
    if previous.get('status')=='complete':print('DEV240_ALREADY_COMPLETE; no API requests',flush=True);return
    q=read(EXPERIMENT/'preflight/confirmed_limits.json');u=q['usage'];guard=MediumTestGuard(Limits(q['project_id'],u['tpm'],u['cost_per_month'],u['cost_per_month_used']+u['total_token_cost']),EXPERIMENT/'quota_ledger.json',d['prices_usd_per_million'])
    records=load_records();profile=read(PROFILE);reference=read(REFERENCE);legacy=read(EXPERIMENT/'legacy8.json');banks={i:read(EXPERIMENT/('bank'+str(i)+'.json')) for i in [1,2]};stop=threading.Event();begin=time.monotonic()
    manifest={'status':'running_core','partition':'development_only','test_forbidden':True,'conditions':CORE+STABILITY,'calls_per_condition':240,'design_sha256':file_hash(EXPERIMENT/'design.json'),'started_utc':previous.get('started_utc',now()),'sessions':previous.get('sessions',[]),'prior_wall_seconds':previous.get('wall_seconds',0)}
    write_json(str(mp),manifest)
    def stage(condition,cid,parent):
        f=folder(condition,cid);f.mkdir(parents=True,exist_ok=True);saved=f/'result.json'
        if saved.exists():return
        if cid not in d['call_ids']:raise GuardStop('Non-development target rejected')
        bank=banks[2 if condition=='selected_bank2' else 1];mode=parent if condition in STABILITY else condition
        wire=request(records[cid],reference,profile,condition,legacy,bank,parent);network=0.;start=time.monotonic();output=None
        for attempt in [1,2]:
            if stop.is_set():raise GuardStop('Development dispatch stopped')
            req=f/('request_%03d.json'%attempt);response=f/('response_%03d.json'%attempt);receipt=f/('transport_%03d.json'%attempt)
            if req.exists() and digest(read(req))!=digest(wire):raise GuardStop('Checkpoint request changed')
            write_json(str(req),wire)
            if response.exists():raw=read(response);elapsed=read(receipt).get('network_seconds',0) if receipt.exists() else 0.
            else:
                if receipt.exists():raise GuardStop('Unresolved transmission requires inspection')
                write_json(str(receipt),{'status':'reserved_or_transmitting','started_utc':now(),'request_sha256':digest(wire)})
                try:raw,elapsed=guard.post(wire)
                except GuardStop as error:
                    stop.set();write_json(str(receipt),{'status':'stopped_or_unknown_charge','reason':str(error),'request_sha256':digest(wire)});raise
                write_json(str(response),raw);write_json(str(receipt),{'status':'response_saved','network_seconds':elapsed,'request_sha256':digest(wire)})
            network+=elapsed
            try:
                output=parse_output(raw,'luna');proposal,observations=validate(output,records[cid],profile,mode=='evidence_first')
                write_json(str(saved),{'call_id':cid,'condition':condition,'effective_mode':mode,'status':'accepted','output':proposal,'observations':observations,'attempts':attempt,'network_seconds':network,'elapsed_seconds':time.monotonic()-start});return
            except GuardStop:stop.set();raise
            except (ValueError,KeyError,TypeError) as error:
                if attempt==2:
                    write_json(str(saved),{'call_id':cid,'condition':condition,'effective_mode':mode,'status':'failed','reason':str(error)[:1000],'output':None,'observations':None,'attempts':attempt,'network_seconds':network,'elapsed_seconds':time.monotonic()-start});return
                query=json.loads(wire['input']);query['validation_repair']={'error':str(error)[:1000],'previous_output':output,'instruction':'Correct only the declared contract using the same original target source. Do not invent evidence or change the provided roles.'};wire['input']=json.dumps(query,ensure_ascii=False)
    def phase(conditions,parent=None):
        tasks=[(c,cid) for i,cid in enumerate(d['call_ids']) for c in conditions[i%len(conditions):]+conditions[:i%len(conditions)]]
        completed=0
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            futures=[pool.submit(stage,c,cid,parent) for c,cid in tasks]
            try:
                for future in concurrent.futures.as_completed(futures):
                    future.result();completed+=1
                    if completed%20==0:print('DEV240_PROGRESS',manifest['status'],completed,'/',len(tasks),'responses',guard.state['completed'],'USD',round(guard.state['recorded_request_cost'],6),'peak_TPM',guard.state['peak_provider_tokens'],flush=True)
            except BaseException:
                stop.set()
                for future in futures:future.cancel()
                raise
        for c in conditions:write_json(str(EXPERIMENT/'conditions'/c/'outputs.json'),{'outputs':[read(folder(c,cid)/'result.json') for cid in d['call_ids']]})
    try:
        phase(CORE);manifest['status']='core_complete';write_json(str(mp),manifest)
        from coding.dev240_selection import choose_parent
        selection=choose_parent(EXPERIMENT);manifest['selection_sha256']=file_hash(EXPERIMENT/'selection.json');manifest['status']='running_stability';write_json(str(mp),manifest)
        print('DEV240_SELECTION_FROZEN',selection['parent'],'eligible',selection['eligible_improvement'],flush=True)
        phase(STABILITY,selection['parent']);manifest['status']='complete'
    except BaseException as error:manifest.update(status='stopped',reason=str(error)[:1000]);raise
    finally:
        elapsed=time.monotonic()-begin;manifest['sessions'].append({'ended_utc':now(),'wall_seconds':elapsed,'status':manifest['status']});manifest.update(wall_seconds=manifest['prior_wall_seconds']+elapsed,ended_utc=now(),completed_conditions_calls=len(list((EXPERIMENT/'conditions').glob('*/calls/*/result.json'))));write_json(str(mp),manifest)
    print('DEV240_COMPLETE',manifest['wall_seconds'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init','run']);args=parser.parse_args()
    if args.action=='init':init()
    else:
        with (EXPERIMENT/'runner.lock').open('a+') as lock:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
