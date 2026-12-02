"""Recover upstream-only failures without changing frozen MAS prompts or selection."""
import argparse
import datetime
import json
import sys
import threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import write_json,file_hash
import tools.run_mas_study as study


class UpstreamUnavailable(BaseException):
    """Abort the batch rather than treating an upstream outage as model abstention."""


def is_upstream(reason):return 'ASU HTTP' in reason or 'ASU network' in reason


def prepare():
    study.validate_design();out=study.EXPERIMENT/'test_run'
    round_id=len(list(study.EXPERIMENT.glob('recovery_event_*.json')))+1
    changes=[]
    def archive(path):
        if not path.exists():return
        name=path.stem;first,sep,rest=name.partition('_')
        target=path.with_name(f'{first}_history_{round_id:03d}'+('_'+rest if sep else '')+'.json')
        if target.exists():raise ValueError('Archive collision')
        path.rename(target);changes.append(str(target.relative_to(study.ROOT)))
    for folder in out.glob('calls/*'):
        refresh=set()
        for stage in folder.iterdir():
            if not stage.is_dir():continue
            result=stage/'result.json'
            if result.exists():
                d=study.read(result)
                if d['status']=='failed' and is_upstream(d.get('reason','')):refresh.add(stage.name)
            elif any('_history_' not in p.name for p in stage.glob('request_*.json')):
                refresh.add(stage.name)
        if refresh & {'a','b'} and (folder/'judge').exists():refresh.add('judge')
        if not refresh:continue
        for stage in refresh:
            for p in list((folder/stage).glob('*.json')):
                if '_history_' not in p.name:archive(p)
        archive(folder/'arms.json');archive(folder/'merge_failures.json')
    event={'round':round_id,'time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'reason':'Sustained upstream HTTP 500. Retry only upstream/interrupted stages and dependent judge outputs.',
       'archived_files':changes,'archival_cost_rule':'response_history_*.json remains included by response_*.json usage scans.',
       'frozen_inference_sources_unchanged':True,'wrapper_sha256':file_hash(Path(__file__)),
       'transport':'One in-flight authenticated request; circuit break after existing client retries exhaust. No prompt, schema, model or selection changes.'}
    write_json(str(study.EXPERIMENT/f'recovery_event_{round_id:03d}.json'),event)
    manifest=study.read(out/'manifest.json');manifest.update(status='interrupted_upstream_http500',recovery_prepared_round=round_id)
    write_json(str(out/'manifest.json'),manifest)
    print('RECOVERY_PREPARED',round_id,'archived_files',len(changes),flush=True)


def run():
    semaphore=threading.Semaphore(1);stopped=threading.Event();original=study.post_query
    def guarded(request,endpoint,timeout):
        if stopped.is_set():raise UpstreamUnavailable('Upstream circuit is open')
        with semaphore:
            if stopped.is_set():raise UpstreamUnavailable('Upstream circuit is open')
            try:return original(request,endpoint,timeout)
            except RuntimeError as error:
                if is_upstream(str(error)):
                    stopped.set();write_json(str(study.EXPERIMENT/'latest_upstream_interruption.json'),
                        {'time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'reason':str(error)})
                    raise UpstreamUnavailable(str(error)) from None
                raise
    study.post_query=guarded
    try:study.run('test')
    except UpstreamUnavailable as error:
        print('UPSTREAM_CIRCUIT_OPEN',str(error),flush=True);return 2
    return 0


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');a=p.parse_args()
    prepare()
    if a.run:sys.exit(run())
