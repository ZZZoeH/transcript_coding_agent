"""Verify the Sol development evidence and matched model scores without API calls."""
import csv
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,record_hash,read_ids
from tools.verify_published_experiments import check_bundle,check_scores,close,read
ROOT=Path(ROOT)


def main():
    dest=ROOT/'deliverables';bundle=dest/'sol_dev30_v3';sample=read(bundle/'sample.json');design=read(bundle/'design.json')
    summary=read(dest/'SOL_DEV30_MEDIUM_HIGH_2026-12-01.json');cross=read(dest/'SOL_VS_LUNA_DEV30_2026-12-01.json')
    luna=read(dest/'LUNA_DEV30_MEDIUM_HIGH_2026-12-01.json');luna_sample=read(dest/'luna_dev30_v2/sample.json');ids=sample['calls']
    if len(ids)!=30 or ids!=design['call_ids'] or ids!=luna_sample['calls']:
        raise ValueError('Sol and Luna must use the same 30 ordered calls')
    if set(ids)-set(read_ids(ROOT/sample['parent_pool'])) or set(ids)&set(read_ids(ROOT/'splits/test_ids.txt')):
        raise ValueError('Sol sample is not development-only')
    if design['model']!='openai/gpt6_sol' or not design['test_forbidden']:
        raise ValueError('Frozen Sol model/scope changed')
    if sample['input_hashes']!=luna_sample['input_hashes'] or sample['original_sample_sha256']!=design['sample_sha256']:
        raise ValueError('Matched source provenance differs')
    completion=read(bundle/'manifest.json')
    if completion['status']!='complete' or hashlib.sha256((bundle/'design.json').read_bytes()).hexdigest()!=completion['design_sha256']:
        raise ValueError('Completion/design checksum differs')
    count=check_bundle(bundle);records=load_records();checked=0
    for cid in ids:
        if record_hash(records[cid])!=sample['input_hashes'][cid]:raise ValueError('Source transcript changed')
    for effort in ['medium','high']:
        for arm in ['single','MAS','vote3']:
            predictions=read(bundle/effort/(arm+'_predictions.json.gz'))['predictions']
            checked+=check_scores(predictions,ids,records,summary['scores'][effort][arm],effort+'/'+arm)
    with (dest/'SOL_VS_LUNA_DEV30_2026-12-01.csv').open() as f:rows=list(csv.DictReader(f))
    if len(rows)!=42:raise ValueError('Expected 42 cross-model field contrasts')
    for row in rows:
        effort,arm,field=row['reasoning_effort'],row['arm'],row['field']
        sol=summary['scores'][effort][arm][field];other=luna['scores'][effort][arm][field]
        close(float(row['sol_score']),sol,'Sol CSV score');close(float(row['luna_score']),other,'Luna CSV score')
        close(float(row['sol_minus_luna']),sol-other,'CSV paired difference')
        close(cross['differences'][effort][arm][field]['sol_minus_luna'],sol-other,'JSON paired difference')
    close(sum(summary['usage'][e]['study']['recorded_usd'] for e in ['medium','high']),summary['actual_unique_study_usd'],'study cost')
    close(summary['actual_unique_study_usd']+summary['preflight_usd'],summary['total_new_recorded_usd'],'study plus probes')
    print('SOL_PUBLICATION_VERIFIED',json.dumps({'prediction_archives':count,'point_scores':checked,'matched_cross_model_rows':42,'paired_dev_calls':30,'Sol_test_calls':0,'new_API_requests':0}))


if __name__=='__main__':main()
