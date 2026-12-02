"""Verify published medium test scores without credentials or raw checkpoints."""
import csv
import gzip
import hashlib
import json
import math
import sys
import tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,record_hash,read_ids
from coding.labels import normalize_codes
from coding.mas import get_path
from coding.qual_kit import read_sheet
from tools.evaluate_reviewed_results import prepared_statistics,qualification
from tools.verify_published_experiments import check_bundle,check_scores,close,read
ROOT=Path(ROOT)


def main():
    dest=ROOT/'deliverables';bundle=dest/'medium_test_v4'
    d=read(bundle/'design.json');m=read(bundle/'manifest.json');s=read(dest/'MEDIUM_TEST_RESULTS_2026-12-01.json');ids=d['call_ids']
    if len(ids)!=583 or ids!=read_ids(ROOT/'splits/test_ids.txt') or len(set(ids))!=583:
        raise ValueError('Frozen 583 test IDs/order differ')
    if d['reasoning_effort']!='medium' or m['status']!='complete' or m['reasoning_effort']!='medium':
        raise ValueError('Published run is not complete medium-only test')
    h=hashlib.sha256((bundle/'design.json').read_bytes()).hexdigest()
    if h!=m['design_sha256'] or h!=s['audit']['design_sha256']:raise ValueError('Design hashes differ')
    if hashlib.sha256((bundle/'analysis_plan.json').read_bytes()).hexdigest()!=s['audit']['analysis_plan_sha256']:
        raise ValueError('Analysis plan hash differs')
    if d['few_shot']['bounded_pass_demonstrations']!=0:raise ValueError('Bounded-pass demonstration policy changed')
    snapshot=read(bundle/'inference_source_snapshot.json')
    if hashlib.sha256((bundle/'inference_source_snapshot.tar.gz').read_bytes()).hexdigest()!=snapshot['archive_sha256']:
        raise ValueError('Inference source archive hash differs')
    with tarfile.open(bundle/'inference_source_snapshot.tar.gz','r:gz') as archive:
        if set(archive.getnames())!=set(snapshot['files']):raise ValueError('Inference source file set differs')
        for member in archive:
            if not member.isfile() or member.name not in d['source_hashes']:raise ValueError('Unexpected source archive member')
            if hashlib.sha256(archive.extractfile(member).read()).hexdigest()!=d['source_hashes'][member.name]:raise ValueError('Archived inference source hash differs')
    archive_count=check_bundle(bundle);records=load_records();human=read_sheet(ROOT/'runs/agent/qualification_review/adjudicated_after_C_v1/adjudicated_sheet.csv')
    base=read(ROOT/'runs/agent/refined_v2_20261126/test_ablations/gaps_only_predictions.json.gz')['predictions'];predictions={'adopted':base};base_by={p['call_id']:p for p in base}
    for a,old in [('single','compact_single'),('MAS','specialist_judge'),('vote3','vote3')]:
        predictions['gpt41_'+a]=read(dest/'mas_gpt41_v1/test'/(old+'_predictions.json.gz'))['predictions']
    for model in ['luna','sol']:
        for arm in ['single','MAS','vote3']:
            rows=read(bundle/model/(arm+'_predictions.json.gz'))['predictions'];predictions[model+'_'+arm]=rows
            for p in rows:
                cid=p['call_id']
                if p['input_hash']!=record_hash(records[cid]):raise ValueError('Source fingerprint differs')
                if any(get_path(p,path)!=get_path(base_by[cid],path) for path in d['locked_paths']):raise ValueError('Locked label differs')
                if p['medium_test_provenance']['model']!=d['models'][model] or p['medium_test_provenance']['reasoning_effort']!='medium':raise ValueError('Bounded model metadata differs')
    points=0
    for key,rows in predictions.items():
        points+=check_scores(rows,ids,records,s['scores'][key],key)
        q=qualification(rows,human)
        for metric in ['accuracy','kappa','coverage','answered_accuracy']:
            close(q[metric],s['human_qualification'][key][metric],key+'/human_'+metric);points+=1
    with (dest/'MEDIUM_TEST_PAIRED_COMPARISONS_2026-12-01.csv').open() as f:pairs=list(csv.DictReader(f))
    if len(pairs)!=104:raise ValueError('Expected 13 paired contrasts times eight outcomes')
    gold={c:normalize_codes(c,records[c]['codes']) for c in ids};by={a:{p['call_id']:p for p in rows} for a,rows in predictions.items()}
    stats={a:prepared_statistics(ids,gold,rows) for a,rows in by.items()}
    for row in pairs:
        a,b=row['comparison'].split('_minus_');field=row['field']
        point=(s['human_qualification'][a]['accuracy']-s['human_qualification'][b]['accuracy']) if field=='human_qualification_accuracy' else stats[a][field](ids)-stats[b][field](ids)
        close(float(row['difference']),point,'paired CSV difference');close(s['paired_contrasts'][row['comparison']][field]['difference'],point,'paired JSON difference')
    with (dest/'MEDIUM_TEST_HUMAN_CONFUSION_2026-12-01.csv').open() as f:confusion=list(csv.DictReader(f))
    if len(confusion)!=120:raise ValueError('Expected 10 systems times three human labels times four model labels')
    totals={key:0 for key in predictions}
    for row in confusion:
        count=int(row['calls']);system=row['system'];expected=s['human_qualification'][system]['confusion_rows_human_columns_model'][row['human_label']][row['model_label']]
        if count!=expected or count<0:raise ValueError('Human confusion CSV differs')
        totals[system]+=count
    if any(n!=50 for n in totals.values()):raise ValueError('Human confusion denominators differ')
    close(sum(s['usage'][model]['study']['recorded_usd'] for model in ['luna','sol']),s['actual_unique_study_usd'],'unique study charge')
    close(s['actual_unique_study_usd']+s['preflight_usd'],s['total_new_recorded_usd'],'study plus probes')
    print('MEDIUM_TEST_PUBLICATION_VERIFIED',json.dumps({'archives':archive_count,'point_scores_including_human_metrics':points,'paired_rows':len(pairs),'calls_per_system':583,'new_API_requests':0}))


if __name__=='__main__':main()
