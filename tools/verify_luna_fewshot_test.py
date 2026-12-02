"""Verify published few-shot test point results offline, with no credentials or raw checkpoints."""
import csv
import gzip
import hashlib
import json
import sys
import tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,read_ids,record_hash
from coding.labels import normalize_codes,CATEGORIES
from coding.fewshot_call_examples import bank_hash
from coding.mas import get_path
from coding.qual_kit import read_sheet
from tools.evaluate_reviewed_results import qualification
from tools.summarize_luna_fewshot_dev80 import categorical_statistic,distribution
from tools.verify_published_experiments import read,close,check_bundle,check_scores
from tools.summarize_luna_fewshot_test import PREFIX,text_overlap
ROOT=Path(ROOT)


def main():
    dest=ROOT/'deliverables';bundle=dest/'luna_fewshot_test_v6';dev=dest/'luna_fewshot_dev80_v5'
    d=read(bundle/'design.json');m=read(bundle/'manifest.json');s=read(dest/(PREFIX+'.json'));bank=read(bundle/'examples.json');plan=read(bundle/'analysis_plan.json');ids=d['call_ids']
    if ids!=read_ids(ROOT/'splits/test_ids.txt') or len(ids)!=583 or len(set(ids))!=583 or d['reasoning_effort']!='medium' or m['status']!='complete':raise ValueError('Frozen complete test scope differs')
    for name,h in [('design.json',m['design_sha256']),('design.json',s['audit']['design_sha256']),('analysis_plan.json',s['audit']['analysis_plan_sha256']),('examples.json',d['development_examples_file_sha256'])]:
        if hashlib.sha256((bundle/name).read_bytes()).hexdigest()!=h:raise ValueError('Frozen hash differs: '+name)
    if (bundle/'examples.json').read_bytes()!=(dev/'examples.json').read_bytes() or hashlib.sha256((dev/'design.json').read_bytes()).hexdigest()!=d['development_design_sha256']:raise ValueError('Development examples/design differ')
    profile=read(ROOT/'runs/agent/reviewed_20261126/profile_v4.json')
    if len(bank['examples'])!=8 or bank_hash(bank['examples'])!=d['examples_sha256'] or d['examples_sha256']!=s['demonstration_bank_sha256'] or set(bank['call_ids'])&set(ids) or not set(bank['call_ids'])<=set(profile['fit_call_ids']):raise ValueError('Demonstration scope/hash differs')
    snapshot=read(bundle/'inference_source_snapshot.json')
    if hashlib.sha256((bundle/'inference_source_snapshot.tar.gz').read_bytes()).hexdigest()!=snapshot['archive_sha256']:raise ValueError('Source archive differs')
    with tarfile.open(bundle/'inference_source_snapshot.tar.gz','r:gz') as archive:
        if set(archive.getnames())!=set(snapshot['files']):raise ValueError('Snapshot file set differs')
        for member in archive:
            if not member.isfile() or member.name not in d['source_hashes'] or hashlib.sha256(archive.extractfile(member).read()).hexdigest()!=d['source_hashes'][member.name]:raise ValueError('Archived source differs')
    archives=check_bundle(bundle);records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    for e in bank['examples']:
        cid=e['demonstration_id'];g=normalize_codes(cid,records[cid]['codes'])
        if e['input']!={'call_id':cid,'conversation':records[cid]['conversation']} or e['released_labels']!={'category':g['category'],'consent':g['hook_phase']['consent']}:raise ValueError('Source examples differ')
    if text_overlap(bank,records,ids)!=s['demonstration_text_overlap_audit']:raise ValueError('Overlap audit differs')
    base={p['call_id']:p for p in read(ROOT/'runs/agent/refined_v2_20261126/test_ablations/gaps_only_predictions.json.gz')['predictions']}
    rows={};by={};points=0;primary_functions={}
    for arm in ['single','MAS','vote3']:
        rows['historical_'+arm]=read(dest/'medium_test_v4/luna'/(arm+'_predictions.json.gz'))['predictions']
        rows['fewshot_'+arm]=read(bundle/(arm+'_predictions.json.gz'))['predictions']
    human=read_sheet(ROOT/plan['human_sheet'])
    if hashlib.sha256((ROOT/plan['human_sheet']).read_bytes()).hexdigest()!=plan['human_sheet_sha256']:raise ValueError('Human reference differs')
    for system,rr in rows.items():
        points+=check_scores(rr,ids,records,s['scores'][system],system);by[system]={p['call_id']:p for p in rr};primary_functions[system]={}
        for p in rr:
            cid=p['call_id']
            if p['input_hash']!=record_hash(records[cid]) or any(get_path(p,k)!=get_path(base[cid],k) for k in d['locked_paths']):raise ValueError('Source/locked field differs')
            if system.startswith('fewshot_'):
                meta=p['fewshot_test_provenance']
                if meta['model']!=d['model'] or meta['reasoning_effort']!='medium' or meta['demonstration_count']!=8 or meta['examples_sha256']!=d['examples_sha256'] or meta['arm']!=system.removeprefix('fewshot_'):raise ValueError('New-arm metadata differs')
        for field,data in s['primary'][system].items():
            pairs={c:(get_path(gold[c],field),get_path(by[system][c],field)) for c in ids};classes=sorted({g for g,p in pairs.values() if g is not None});primary_functions[system][field]={}
            if distribution(pairs,CATEGORIES if field=='category' else ['yes','no'])!=data['distribution']:raise ValueError('Primary confusion counts differ')
            for metric,r in data['metrics'].items():
                fn=categorical_statistic(pairs,classes,metric);primary_functions[system][field][metric]=fn;close(fn(ids),r['value'],system+'/'+field+'/'+metric);points+=1
        q=qualification(rr,human)
        for metric in ['calls','accuracy','kappa','coverage','model_abstentions','answered_accuracy']:close(q[metric],s['human_qualification'][system][metric],system+'/human/'+metric);points+=1
        if q['confusion_rows_human_columns_model']!=s['human_qualification'][system]['confusion_rows_human_columns_model']:raise ValueError('Human confusion differs')
    with (dest/(PREFIX+'_PAIRED.csv')).open() as f:paired=list(csv.DictReader(f))
    expected_rows=len(plan['pairs'])*(sum(len(mm) for mm in plan['primary'].values())+len(plan['secondary_fields'])+1)
    if len(paired)!=expected_rows:raise ValueError('Paired denominator differs')
    for row in paired:
        a,b=row['comparison'].split('_minus_');field,metric=row['field'],row['metric']
        if field=='human_qualification_accuracy':x=s['human_qualification'][a]['accuracy'];y=s['human_qualification'][b]['accuracy']
        elif metric=='existing_contract_score':x=s['scores'][a][field];y=s['scores'][b][field]
        else:x=primary_functions[a][field][metric](ids);y=primary_functions[b][field][metric](ids)
        value=None if x is None or y is None else x-y
        close(float(row['difference']) if row['difference'] else None,value,'paired CSV');close(s['paired_contrasts'][row['comparison']][field][metric]['value'],value,'paired JSON')
    for suffix,field_key,reference_key in [('CONFUSION','field','reference_label'),('HUMAN_CONFUSION',None,'human_label')]:
        with (dest/(PREFIX+'_'+suffix+'.csv')).open() as f:cc=list(csv.DictReader(f))
        for row in cc:
            matrix=s['primary'][row['system']][row['field']]['distribution']['confusion_rows_reference_columns_model'] if field_key else s['human_qualification'][row['system']]['confusion_rows_human_columns_model']
            if int(row['calls'])!=matrix[row[reference_key]][row['model_label']]:raise ValueError('Confusion CSV differs')
    close(s['usage']['study']['recorded_usd'],s['actual_unique_study_usd'],'unique study cost');close(s['actual_unique_study_usd']+s['preflight_usd'],s['total_new_recorded_usd'],'total study cost')
    print('FEWSHOT_TEST_VERIFIED',json.dumps({'archives':archives,'point_scores_including_primary_and_human':points,'paired_rows':len(paired),'calls_per_system':583,'demonstrations':8,'API_requests':0}))


if __name__=='__main__':main()
