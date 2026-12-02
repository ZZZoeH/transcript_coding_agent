"""Deduplicate checkpoint replays by provider query ID without changing any score."""
import copy
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import write_json,file_hash
from tools.run_mas_study import EXPERIMENT,STAGES,read,usage


def unique_usage(folder,stages=None):
    original=usage(folder,stages);out=copy.deepcopy(original);seen={};duplicates=[]
    for p in sorted(folder.glob('calls/*/*/response_*.json')):
        if stages is not None and p.parent.name not in stages:continue
        raw=read(p);wrapper=raw.get('response')
        meta=wrapper.get('metadata',{}) if isinstance(wrapper,dict) and 'response' in wrapper else raw.get('metadata',{})
        key=meta.get('query_id')
        # Missing provider IDs do not justify assuming that two paid requests are duplicates.
        key=('provider',key) if key else ('file',str(p))
        if key in seen:
            if raw!=seen[key][1]:raise ValueError('Same provider query ID has conflicting saved envelopes')
            duplicates.append({'copy':str(p.relative_to(EXPERIMENT)),'first':str(seen[key][0].relative_to(EXPERIMENT)),
                'cost_usd':meta.get('usage_metric',{}).get('total_token_cost',0)})
        else:seen[key]=(p,raw,meta.get('usage_metric',{}))
    out.update(recorded_usd=sum(item[2].get('total_token_cost',0) for item in seen.values()),
               recorded_responses=len(seen),tokens=sum(item[2].get('total_token_count',0) for item in seen.values()),
               raw_saved_response_files=original['recorded_responses'],checkpoint_replay_copies_removed=len(duplicates))
    return out,duplicates


def main():
    path=EXPERIMENT/'test_summary.json';d=read(path);before=copy.deepcopy(d['metrics'])
    original=EXPERIMENT/'test_summary_before_usage_dedup_20261201.json'
    if not original.exists():write_json(str(original),d)
    total,duplicates=unique_usage(EXPERIMENT/'test_run');d['study_usage']=total
    for arm in d['arm_usage']:d['arm_usage'][arm]=unique_usage(EXPERIMENT/'test_run',STAGES[arm])[0]
    d['usage_accounting']='Provider query IDs identify transport checkpoint replays; each recorded paid response is counted once. Logical arm costs still share requests and must not be summed.'
    assert d['metrics']==before
    write_json(str(path),d)
    audit={'all_scores_unchanged':True,'duplicate_envelopes':duplicates,'unique_test_usage':total,
           'correction_script_sha256':file_hash(Path(__file__)),'scope':'Saved returned usage, not a provider invoice; no inference or credential access.'}
    write_json(str(EXPERIMENT/'usage_deduplication_audit_20261201.json'),audit)
    print('USAGE_AUDIT',json.dumps(total),'duplicate_usd_removed',sum(x['cost_usd'] for x in duplicates))


if __name__=='__main__':main()
