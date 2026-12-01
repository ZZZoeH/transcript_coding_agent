"""Audit MAS source isolation, frozen artifacts, parent validity and field ownership."""
import collections
import copy
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,file_hash,write_json,record_hash
from coding.mas import get_path
from tools.run_mas_study import EXPERIMENT,BASE,validate_design,read
ROOT=Path(ROOT)


def main():
    design=validate_design();records=load_records();result={'version':design['version'],'inputs_unchanged':True,'partitions':{}}
    for partition in ['dev','test']:
        out=EXPERIMENT/(partition+'_run');manifest=read(out/'manifest.json')
        if manifest['status']!='complete':raise ValueError('Run is incomplete')
        base={p['call_id']:p for p in read(BASE/(partition+'_ablations/gaps_only_predictions.json'))['predictions']}
        source_errors=[];inspected=0;parents=collections.Counter();stage_errors=collections.Counter();merge_fallbacks=collections.Counter()
        for folder in out.glob('calls/*'):
            if not (folder/'arms.json').exists():raise ValueError('Missing completed call')
            proposals={}
            for name in ['a','b','c','judge']:
                p=folder/name/'result.json'
                if p.exists():
                    data=read(p);proposals[name]=data['status']=='accepted'
            if proposals:
                parents['calls_with_model_requests']+=1
                if proposals.get('judge'):
                    parents['accepted_judges']+=1
                    parents['accepted_judge_with_'+str(sum(proposals.get(n,False) for n in ['a','b']))+'_valid_parents']+=1
                parents['calls_with_'+str(sum(proposals.get(n,False) for n in ['a','b','c']))+'_valid_independent_proposals']+=1
            for p in folder.glob('*/result.json'):
                data=read(p)
                if data['status']=='failed':stage_errors[data['reason']]+=1
            p=folder/'merge_failures.json'
            if p.exists():merge_fallbacks.update(read(p).keys())
            for p in folder.glob('*/request_*.json'):
                query=json.loads(read(p)['query']);source=query['untrusted_transcript'];cid=source['call_id'];inspected+=1
                if set(source)!={'call_id','conversation'} or source['conversation']!=records[cid]['conversation']:
                    source_errors.append(str(p.relative_to(ROOT)))
                if any(k in read(p) for k in ['Authorization','authorization','api_key']):
                    source_errors.append('unexpected credential field '+str(p.relative_to(ROOT)))
        locked=['caller_utterances','hook_phase.execution','hook_phase.exists','hook_phase.only_greeting_turns','hook_phase.caller_identification.organization']
        ownership_errors=[]
        for arm in manifest['arms']:
            rows=read(out/(arm+'_predictions.json'))['predictions']
            if [p['call_id'] for p in rows]!=design[partition+'_ids']:raise ValueError('IDs differ')
            for p in rows:
                c=p['call_id']
                if p['input_hash']!=record_hash(records[c]):ownership_errors.append([arm,c,'input_hash'])
                for path in locked:
                    if get_path(p,path)!=get_path(base[c],path):ownership_errors.append([arm,c,path])
        result['partitions'][partition]={'request_payloads_checked':inspected,'source_isolation_errors':source_errors,
            'field_ownership_errors':ownership_errors,'parent_validity':dict(parents),'failed_stage_reasons':dict(stage_errors),
            'whole_call_merge_fallbacks':dict(merge_fallbacks),'manifest_sha256':file_hash(out/'manifest.json')}
        if source_errors or ownership_errors:raise ValueError('Provenance audit failed')
    transport=EXPERIMENT/'guarded_recovery_20261201'
    if transport.exists():
        def digest(data):return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        originals={digest(read(p)):read(p) for p in (EXPERIMENT/'test_run').glob('calls/*/*/request_*.json')}
        protocol=read(transport/'protocol.json');checked=0;errors=[]
        for p in (transport/'transmissions').glob('*_request.json'):
            wire=read(p);key=digest(wire);receipt=read(p.with_name(key+'_receipt.json'))
            original=originals.get(receipt['requested_payload_sha256'])
            if not original:errors.append('Missing frozen request for '+p.name);continue
            a=copy.deepcopy(original);b=copy.deepcopy(wire);a.pop('project_id');b.pop('project_id')
            if a!=b or wire['project_id']!=protocol['new_project_id'] or key!=receipt['wire_payload_sha256']:
                errors.append('Unexpected wire change '+p.name)
            if any(k.lower() in ['authorization','api_key','credential'] for k in wire):errors.append('Credential field '+p.name)
            checked+=1
        snap=read(transport/'preserved_checkpoints.json')
        changed=[p for p,h in snap.items() if not (ROOT/p).exists() or file_hash(ROOT/p)!=h]
        executed=protocol.get('executed_source_files',{})
        for label,name in executed.items():
            if file_hash(ROOT/name)!=protocol[label+'_sha256']:errors.append('Executed source archive differs: '+label)
        for previous in protocol.get('previous_round_records',[]):
            prior=read(ROOT/previous);wrapper=(ROOT/previous).with_name(Path(previous).name.replace('_protocol.json','_wrapper.py'))
            if file_hash(wrapper)!=prior['wrapper_sha256']:errors.append('Prior wrapper source differs')
        result['guarded_transport']={'executed_sources_verified':bool(executed),'requests_checked':checked,'errors':errors,'preserved_artifacts':len(snap),'changed_preserved_artifacts':changed,
            'project_routing_changed_only':not errors,'recovery_status':read(transport/'completion.json')['status']}
        if errors or changed:raise ValueError('Guarded transport provenance failed')
    result['all_checks_passed']=True
    result['credential_note']='Initial requests used coding.asu_api; guarded recovery uses coding.asu_guarded.send_once and reads create-ai_api-key_mas.text afresh per transmission. The audit opens no credential files.'
    write_json(str(EXPERIMENT/'provenance_audit.json'),result)
    print(json.dumps({p:d['parent_validity'] for p,d in result['partitions'].items()},indent=2))
    print('PROVENANCE_AUDIT_PASSED')


if __name__=='__main__':main()
