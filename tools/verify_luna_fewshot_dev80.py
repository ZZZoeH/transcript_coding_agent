"""Verify development-only few-shot evidence without model requests or test scoring."""
import csv
import hashlib
import json
import sys
import tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,read_ids,record_hash
from coding.labels import normalize_codes
from coding.fewshot_call_examples import bank_hash
from coding.mas import get_path
from tools.verify_published_experiments import read,check_bundle,check_scores,close
from tools.summarize_luna_fewshot_dev80 import categorical_statistic
ROOT=Path(ROOT)


def main():
    dest=ROOT/'deliverables';bundle=dest/'luna_fewshot_dev80_v5';d=read(bundle/'design.json');s=read(dest/'LUNA_FEWSHOT_DEV80_2026-12-01.json');b=read(bundle/'examples.json');m=read(bundle/'manifest.json')
    ids=d['call_ids'];test=set(read_ids(ROOT/'splits/test_ids.txt'));dev=set(read_ids(ROOT/'splits/dev_ids.txt'));profile=read(ROOT/'runs/agent/reviewed_20261126/profile_v4.json')
    if len(ids)!=80 or len(set(ids))!=80 or not set(ids)<=dev or set(ids)&test:raise ValueError('Evaluation must be the 80 development calls')
    if not d['test_forbidden'] or d['partition']!='development_only' or d['reasoning_effort']!='medium' or m['status']!='complete':raise ValueError('Incomplete or altered development scope')
    if set(b['call_ids'])&set(ids) or set(b['call_ids'])&test or not set(b['call_ids'])<=set(profile['fit_call_ids']):raise ValueError('Demonstration leakage')
    if len(b['examples'])!=8 or bank_hash(b['examples'])!=d['examples_sha256'] or bank_hash(b['examples'])!=s['demonstration_bank_sha256']:raise ValueError('Example bank differs')
    if hashlib.sha256((bundle/'design.json').read_bytes()).hexdigest()!=m['design_sha256']:raise ValueError('Design hash differs')
    snapshot=read(bundle/'inference_source_snapshot.json')
    if hashlib.sha256((bundle/'inference_source_snapshot.tar.gz').read_bytes()).hexdigest()!=snapshot['archive_sha256']:raise ValueError('Development source archive differs')
    with tarfile.open(bundle/'inference_source_snapshot.tar.gz','r:gz') as archive:
        if set(archive.getnames())!=set(snapshot['files']):raise ValueError('Development source snapshot file set differs')
        for member in archive:
            if not member.isfile() or member.name not in d['source_hashes'] or hashlib.sha256(archive.extractfile(member).read()).hexdigest()!=d['source_hashes'][member.name]:raise ValueError('Development source snapshot hash differs')
    archives=check_bundle(bundle);records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    for e in b['examples']:
        cid=e['demonstration_id'];g=normalize_codes(cid,records[cid]['codes'])
        if e['input']!={'call_id':cid,'conversation':records[cid]['conversation']} or e['released_labels']!={'category':g['category'],'consent':g['hook_phase']['consent']}:raise ValueError('Demonstrations are not exact released fitting data')
    by={};points=0
    for condition in ['no_examples','shared_8_examples']:
        by[condition]={}
        for arm in ['single','MAS','vote3']:
            rows=read(bundle/condition/(arm+'_predictions.json.gz'))['predictions'];by[condition][arm]={p['call_id']:p for p in rows}
            points+=check_scores(rows,ids,records,s['secondary_scores'][condition][arm],condition+'/'+arm)
            for p in rows:
                if p['input_hash']!=record_hash(records[p['call_id']]):raise ValueError('Target source changed')
            for field,data in s['primary'][condition][arm].items():
                pairs={c:(get_path(gold[c],field),get_path(by[condition][arm][c],field)) for c in ids};classes=sorted({g for g,p in pairs.values() if g is not None})
                for metric,result in data['metrics'].items():
                    close(categorical_statistic(pairs,classes,metric)(ids),result['value'],'primary '+metric);points+=1
                matrix=data['distribution']['confusion_rows_reference_columns_model']
                if sum(n for row in matrix.values() for n in row.values())!=80:raise ValueError('Confusion denominator differs')
    with (dest/'LUNA_FEWSHOT_DEV80_PAIRED_2026-12-01.csv').open() as f:rows=list(csv.DictReader(f))
    if len(rows)!=63:raise ValueError('Expected 63 predefined paired metric rows')
    for row in rows:
        field,arm,metric=row['field'],row['arm'],row['metric']
        if metric=='existing_contract_score':value=s['secondary_scores']['shared_8_examples'][arm][field]-s['secondary_scores']['no_examples'][arm][field]
        else:
            a=s['primary']['shared_8_examples'][arm][field]['metrics'][metric]['value'];control=s['primary']['no_examples'][arm][field]['metrics'][metric]['value'];value=None if a is None or control is None else a-control
        close(float(row['fewshot_minus_control']) if row['fewshot_minus_control'] else None,value,'paired difference')
    close(sum(s['usage'][c]['study']['recorded_usd'] for c in s['usage']),s['actual_unique_study_usd'],'actual charge')
    print('FEWSHOT_DEV80_VERIFIED',json.dumps({'archives':archives,'point_scores':points,'paired_rows':len(rows),'development_calls':80,'demonstrations':8,'test_calls_scored':0,'API_requests':0}))


if __name__=='__main__':main()
