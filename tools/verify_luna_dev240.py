"""Offline local-bundle verification for the 240-call single-agent development study."""
import gzip
import csv
import hashlib
import json
import math
import sys
import tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,read_ids
from coding.labels import normalize_codes
from coding.fewshot_call_examples import bank_hash
from coding.dev240_study import CORE,STABILITY,similarity,script_shingles
from coding.dev240_selection import summary
from tools.summarize_luna_dev240 import secondary_stat
ROOT=Path(ROOT);DEST=ROOT/'deliverables/luna_dev240_2026-12-02'


def read(path):
    p=Path(path);raw=p.read_bytes();return json.loads(gzip.decompress(raw) if p.suffix=='.gz' else raw)


def close(a,b):
    if a is None or b is None:
        if a is not b:raise ValueError('Undefined value differs')
    elif not math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10):raise ValueError('Published point value differs')


def main():
    b=DEST/'evidence';d=read(b/'design.json');split=read(b/'split.json');s=read(DEST/'results.json');m=read(b/'manifest.json');choice=read(b/'selection.json');records=load_records();ids=d['call_ids'];test=set(read_ids(ROOT/'splits/test_ids.txt'));profile=read(ROOT/'runs/agent/reviewed_20261126/profile_v4.json')
    if d['partition']!='development_only' or not d['test_forbidden'] or m['status']!='complete' or len(ids)!=240 or len(set(ids))!=240 or set(ids)&test:raise ValueError('Development-only complete scope differs')
    if set(split['selection'])&set(split['validation']) or set(split['selection']+split['validation'])!=set(ids) or any(len(split[k])!=120 for k in ['selection','validation']):raise ValueError('Frozen split differs')
    if any(set(g)&set(split['selection']) and set(g)&set(split['validation']) for g in split['script_groups']):raise ValueError('Script group leakage')
    if choice['validation_performance_accessed'] or choice['parent'] not in ['contrastive','evidence_first'] or choice!=s['selection']:raise ValueError('Selection contract differs')
    if hashlib.sha256((b/'selection.json').read_bytes()).hexdigest()!=m['selection_sha256'] or hashlib.sha256((b/'design.json').read_bytes()).hexdigest()!=m['design_sha256']:raise ValueError('Frozen hash differs')
    for name in ['legacy8','bank1','bank2']:
        bank=read(b/(name+'.json'))
        if set(bank['call_ids'])&set(ids) or set(bank['call_ids'])&test or not set(bank['call_ids'])<=set(profile['fit_call_ids']):raise ValueError('Demonstration leakage')
        if bank_hash(bank['examples'])!=bank['examples_sha256']:raise ValueError('Example hash differs')
        entries=bank['examples'] if name=='legacy8' else [e for group in bank['examples'].values() for e in group]
        for e in entries:
            c=e['demonstration_id'];g=normalize_codes(c,records[c]['codes'])
            if e['input']!={'call_id':c,'conversation':records[c]['conversation']}:raise ValueError('Demonstration source differs')
            expected={k:g['category'] if k=='category' else g['hook_phase']['consent'] for k in e['released_labels']}
            if e['released_labels']!=expected:raise ValueError('New/changed demonstration labels detected')
        if name!='legacy8':
            if sum(len(t['content'].split()) for e in entries for t in e['input']['conversation'])!=bank['source_words'] or bank['source_words']>1200:raise ValueError('Word budget differs')
            if any(similarity(script_shingles(records[c]),script_shingles(records[t]))>=.8 for c in bank['call_ids'] for t in ids):raise ValueError('New-bank close-script exclusion failed')
    snapshot=read(b/'inference_source_snapshot.json')
    if hashlib.sha256((b/'inference_source_snapshot.tar.gz').read_bytes()).hexdigest()!=snapshot['archive_sha256']:raise ValueError('Source snapshot archive differs')
    with tarfile.open(b/'inference_source_snapshot.tar.gz','r:gz') as archive:
        if set(archive.getnames())!=set(snapshot['files']):raise ValueError('Source snapshot file set differs')
        for member in archive:
            if not member.isfile() or member.name not in d['source_hashes'] or hashlib.sha256(archive.extractfile(member).read()).hexdigest()!=d['source_hashes'][member.name]:raise ValueError('Frozen source snapshot differs')
    if hashlib.sha256((ROOT/'tools/summarize_luna_dev240.py').read_bytes()).hexdigest()!=s['audit']['analysis_script_sha256']:raise ValueError('Completed analysis source differs')
    manifest=read(b/'publication_manifest.json');outputs={};archives=0
    for name,meta in manifest['files'].items():
        raw=(b/name).read_bytes();unpacked=gzip.decompress(raw)
        if hashlib.sha256(raw).hexdigest()!=meta['sha256'] or hashlib.sha256(unpacked).hexdigest()!=meta['uncompressed_sha256']:raise ValueError('Prediction checksum differs')
        rr=json.loads(unpacked)['outputs']
        if [p['call_id'] for p in rr]!=ids:raise ValueError('Prediction coverage differs')
        outputs[name.removesuffix('_outputs.json.gz')]={p['call_id']:p for p in rr};archives+=1
    if set(outputs)!=set(CORE+STABILITY):raise ValueError('Condition set differs')
    gold={c:normalize_codes(c,records[c]['codes']) for c in ids};old80=set(read_ids(ROOT/'runs/agent/refined_v2_20261126/dev_ids.txt'));subsets={'full240':ids,'selection120':split['selection'],'validation120':split['validation'],'original80':[c for c in ids if c in old80],'additional160':[c for c in ids if c not in old80]};checked=0
    for subset,cs in subsets.items():
        for cond in outputs:
            actual=summary(cs,outputs[cond],gold);expected=s['scores'][subset][cond]
            for k in ['category_correct','consent_FN','consent_FP','failed_stages','mean_primary_balanced_accuracy']:close(actual[k],expected[k]);checked+=1
            for field in ['category','consent']:
                if actual['primary'][field]['distribution']!=expected['primary'][field]['distribution']:raise ValueError('Confusion counts differ')
                for metric,v in actual['primary'][field]['metrics'].items():close(v,expected['primary'][field]['metrics'][metric]);checked+=1
    for subset,cs in subsets.items():
        for cond in outputs:
            for field,value in s['secondary_scores'][subset][cond].items():close(secondary_stat(cs,outputs[cond],gold,field)(cs),value);checked+=1
    with (DEST/'paired_comparisons.csv').open() as f:paired=list(csv.DictReader(f))
    if len(paired)!=540:raise ValueError('Expected 540 prespecified paired metric rows')
    for row in paired:
        a,b=row['comparison'].split('_minus_');subset=row['subset'];field,metric=row['field'],row['metric']
        if metric=='score':x=s['secondary_scores'][subset][a][field];y=s['secondary_scores'][subset][b][field]
        else:x=s['scores'][subset][a]['primary'][field]['metrics'][metric];y=s['scores'][subset][b]['primary'][field]['metrics'][metric]
        delta=None if x is None or y is None else x-y
        close(float(row['difference']) if row['difference'] else None,delta);close(s['paired_contrasts'][subset][row['comparison']][field][metric]['value'],delta)
    close(sum(u['recorded_usd'] for u in s['usage'].values()),s['unique_study_usd']);close(s['unique_study_usd']+s['preflight_usd'],s['total_new_recorded_usd'])
    print('DEV240_LOCAL_EVIDENCE_VERIFIED',json.dumps({'prediction_archives':archives,'point_values':checked,'development_calls':240,'test_calls_scored':0,'API_requests':0}))


if __name__=='__main__':main()
