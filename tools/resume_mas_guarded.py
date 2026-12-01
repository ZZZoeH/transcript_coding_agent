"""Resume frozen MAS test checkpoints through the project-wide quota guard."""
import argparse
import copy
import dataclasses
import datetime
import hashlib
import json
import sys
import threading
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.asu_guarded import GuardStop,Policy,ProjectGuard
from coding.io_utils import write_json,file_hash
from tools import run_mas_study as study
from tools.resume_mas_service import prepare


def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(data):return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def settings(maximum_additional_usd=None):
    boot=study.read(study.EXPERIMENT/'service_bootstrap_20261201.json')
    if boot['status']!='success':raise ValueError('A successful quota bootstrap is required')
    u=boot['usage']
    return Policy(project_id=boot['project_id'],tpm=u['tpm'],monthly_budget_usd=u['cost_per_month'],
        month_used_usd=u['cost_per_month_used']+u['total_token_cost'],maximum_output_tokens=32768,
        input_usd_per_million=max(2.,u['input_token_cost']/u['input_token_count']*1e6),
        output_usd_per_million=max(8.,u['output_token_cost']/u['output_token_count']*1e6),
        maximum_additional_usd=maximum_additional_usd,limits_confirmed=True,budget_fraction=1.0,requests_per_minute=20,minimum_interval_seconds=3.)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run',action='store_true');parser.add_argument('--maximum-additional-usd',type=float,default=None);args=parser.parse_args()
    design=study.validate_design();policy=settings(args.maximum_additional_usd)
    print('CONFIRMED_GUARD',json.dumps(dataclasses.asdict(policy)),flush=True)
    if not args.run:return
    if study.read(study.EXPERIMENT/'test_run/manifest.json')['status']=='complete':
        print('Test already complete; no inference or recovery-record changes.',flush=True);return
    prepare()  # Archive only interrupted/upstream stages and affected dependent judges.
    root=study.EXPERIMENT/'guarded_recovery_20261201';root.mkdir(exist_ok=True)
    wire_dir=root/'transmissions';wire_dir.mkdir(exist_ok=True)
    snapshot_path=root/'preserved_checkpoints.json'
    if snapshot_path.exists():snapshot=study.read(snapshot_path)
    else:
        files=list((study.EXPERIMENT/'test_run/calls').glob('*/arms.json'))+list((study.EXPERIMENT/'test_run/calls').glob('*/*/result.json'))
        snapshot={str(p.relative_to(study.ROOT)):file_hash(p) for p in files}
        write_json(str(snapshot_path),snapshot)
    for path in list((study.EXPERIMENT/'test_run/calls').glob('*/arms.json'))+list((study.EXPERIMENT/'test_run/calls').glob('*/*/result.json')):
        name=str(path.relative_to(study.ROOT));h=file_hash(path)
        if name in snapshot and snapshot[name]!=h:raise ValueError('Preserved checkpoint changed')
        snapshot[name]=h
    write_json(str(snapshot_path),snapshot)
    guard=ProjectGuard(policy,study.ROOT/'runs/agent/asu_project_guard')
    protocol={'started_at_utc':now(),'old_project_id':design['project_id'],'new_project_id':policy.project_id,
        'changed_request_fields':['project_id'],'unchanged':'Prompt, model/provider, temperature, schema, source, role, collaboration, selection and scoring.',
        'credential_file':'create-ai_api-key_mas.text','credential_policy':'Read afresh immediately before every authenticated HTTP transmission; never saved in requests, logs or environment variables.',
        'guard':dataclasses.asdict(policy),'quota_source':'service_bootstrap_20261201.json',
        'model_bound_source':'https://developers.openai.com/api/docs/models/gpt-4.1',
        'budget_policy_source':'https://docs.aiml.asu.edu/limits.md',
        'frozen_design_sha256':file_hash(study.EXPERIMENT/'design.json'),'selection_sha256':file_hash(study.EXPERIMENT/'selection.json'),
        'wrapper_sha256':file_hash(Path(__file__)),'guard_sha256':file_hash(study.ROOT/'coding/asu_guarded.py'),
        'previous_round_records':[str(p.relative_to(study.ROOT)) for p in sorted((root/'rounds').glob('round_*_protocol.json'))],
        'preserved_artifact_count':len(snapshot),'effective_HTTP_concurrency':1,'automatic_HTTP_retries':0,
        'warning':'Project routing changed for service recovery. Existing test remains exploratory; no model-quality retries or post-test selection.'}
    write_json(str(root/'protocol.json'),protocol)
    gate=threading.Lock();stopped=threading.Event();counts={'sent':0,'reused_transport_checkpoints':0}
    original=study.post_query
    def post(request,endpoint,timeout):
        with gate:
            if stopped.is_set():raise GuardStop('Recovery circuit is open')
            wire=copy.deepcopy(request);wire['project_id']=policy.project_id
            before=copy.deepcopy(request);after=copy.deepcopy(wire)
            before.pop('project_id');after.pop('project_id')
            if before!=after:raise GuardStop('Recovery attempted an inference change')
            key=digest(wire);cache=wire_dir/(key+'_response.json');receipt=wire_dir/(key+'_receipt.json')
            if cache.exists():
                counts['reused_transport_checkpoints']+=1
                return study.read(cache)
            write_json(str(wire_dir/(key+'_request.json')),wire)
            note={'started_at_utc':now(),'requested_payload_sha256':digest(request),'wire_payload_sha256':key,
                'only_routing_changed':True,'project_id':policy.project_id}
            try:
                response=guard.post(wire,endpoint,timeout)
            except GuardStop as error:
                stopped.set();note.update(status='stopped_before_completion',reason=str(error),ended_at_utc=now())
                write_json(str(receipt),note);raise
            counts['sent']+=1
            write_json(str(cache),response)
            wrapper=response.get('response');meta=wrapper.get('metadata',{}) if isinstance(wrapper,dict) and 'response' in wrapper else response.get('metadata',{})
            note.update(status='response_saved',ended_at_utc=now(),usage=meta.get('usage_metric',{}),model_details=meta.get('model_details'))
            write_json(str(receipt),note)
            if counts['sent']%5==0:print('GUARDED_HTTP',counts['sent'],'project_recorded_usd',round(note['usage'].get('cost_per_month_used',0)+note['usage'].get('total_token_cost',0),6),flush=True)
            return response
    study.post_query=post;started=time.monotonic();status='running';reason=None
    try:
        study.run('test');status='complete'
    except GuardStop as error:
        stopped.set();status='stopped_by_guard';reason=str(error)
        print('GUARDED_RECOVERY_STOP',reason,flush=True)
    finally:
        study.post_query=original
        changed=[p for p,h in snapshot.items() if not (study.ROOT/p).exists() or file_hash(study.ROOT/p)!=h]
        audit={'status':status,'reason':reason,'ended_at_utc':now(),'wall_seconds':time.monotonic()-started,
               'counts':counts,'cumulative_response_receipts':sum(study.read(p).get('status')=='response_saved' for p in wire_dir.glob('*_receipt.json')),
               'preserved_checkpoint_changes':changed,'guard_ledger':study.read(guard.state_path) if guard.state_path.exists() else None}
        write_json(str(root/'completion.json'),audit)
        if changed:raise RuntimeError('A preserved checkpoint changed')
    if status!='complete':raise SystemExit(2)
    print('GUARDED_RECOVERY_COMPLETE',json.dumps(counts),flush=True)


if __name__=='__main__':main()
