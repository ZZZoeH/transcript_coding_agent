"""Verify compressed publication evidence and point scores without API requests."""
import argparse
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT, load_records, read_ids, record_hash
from coding.labels import normalize_codes
from coding.qual_kit import read_sheet
from tools.evaluate_reviewed_results import prepared_statistics

ROOT = Path(ROOT)
DEST = ROOT / 'deliverables'


def read(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == '.gz' else raw)


def close(actual, expected, label):
    if actual is None or expected is None:
        if actual is not expected:
            raise ValueError('Undefined-score mismatch: ' + label)
    elif not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10):
        raise ValueError('Point-score mismatch: ' + label)


def check_bundle(bundle):
    manifest = read(bundle / 'publication_manifest.json')
    for name, expected in manifest['files'].items():
        path = bundle / name
        if not path.resolve().is_relative_to(bundle.resolve()):
            raise ValueError('Bundle path escapes its directory')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected['sha256']:
            raise ValueError('Compressed checksum mismatch: ' + name)
        raw = gzip.decompress(data)
        if hashlib.sha256(raw).hexdigest() != expected['uncompressed_sha256']:
            raise ValueError('Prediction checksum mismatch: ' + name)
        if len(json.loads(raw)['predictions']) != expected['calls']:
            raise ValueError('Prediction denominator mismatch: ' + name)
    return len(manifest['files'])


def check_scores(rows, ids, records, expected, label):
    if [row['call_id'] for row in rows] != ids or len(set(ids)) != len(ids):
        raise ValueError('ID/order mismatch: ' + label)
    gold = {cid: normalize_codes(cid, records[cid]['codes']) for cid in ids}
    stats = prepared_statistics(ids, gold, {row['call_id']: row for row in rows})
    for field, score in expected.items():
        close(stats[field](ids), score, label + '/' + field)
    return len(expected)


def verify_gpt41():
    bundle = DEST / 'mas_gpt41_v1'
    summary = read(DEST / 'MAS_COMPARISON_2026-12-01.json')
    design = read(bundle / 'design.json')
    count = check_bundle(bundle)
    records = load_records()
    human = read_sheet(ROOT / 'runs/agent/qualification_review/adjudicated_after_C_v1/adjudicated_sheet.csv')
    checked = 0
    for part in ['dev', 'test']:
        ids = design[part + '_ids']
        if len(ids) != summary[part]['calls']:
            raise ValueError('Partition denominator differs')
        for arm, expected in summary[part]['metrics'].items():
            path = (ROOT / 'runs/agent/refined_v2_20261126' / (part + '_ablations') / 'gaps_only_predictions.json.gz'
                    if arm == 'adopted_baseline' else bundle / part / (arm + '_predictions.json.gz'))
            rows = read(path)['predictions']
            checked += check_scores(rows, ids, records, expected, part + '/' + arm)
            if part == 'test':
                by = {row['call_id']: row for row in rows}
                accuracy = sum(by[cid]['qualification_outcome']['label'] == label for cid, label in human.items()) / len(human)
                close(accuracy, summary[part]['qualification'][arm]['accuracy'], arm + '/human_accuracy')
                checked += 1
    print('GPT41_PUBLICATION_VERIFIED', json.dumps({'prediction_archives': count, 'point_scores': checked,
          'dev_calls': len(design['dev_ids']), 'existing_test_calls': len(design['test_ids']), 'new_API_requests': 0}))


def verify_luna():
    bundle = DEST / 'luna_dev30_v2'
    summary = read(DEST / 'LUNA_DEV30_MEDIUM_HIGH_2026-12-01.json')
    sample = read(bundle / 'sample.json')
    design = read(bundle / 'design.json')
    completion = read(bundle / 'manifest.json')
    ids = sample['calls']
    if len(ids) != 30 or ids != design['call_ids'] or summary['calls_per_condition'] != 30:
        raise ValueError('Paired 30-call sample differs')
    if (set(ids) - set(read_ids(ROOT / sample['parent_pool'])) or
            set(ids) & set(read_ids(ROOT / 'splits/test_ids.txt'))):
        raise ValueError('Luna sample is not development-only')
    if (not design['test_forbidden'] or design['partition'] != 'development_only' or
            completion['status'] != 'complete'):
        raise ValueError('Pilot is incomplete or its scope changed')
    if sample['original_sample_sha256'] != design['sample_sha256']:
        raise ValueError('Published sample provenance differs')
    if hashlib.sha256((bundle / 'design.json').read_bytes()).hexdigest() != completion['design_sha256']:
        raise ValueError('Frozen design checksum differs')
    count = check_bundle(bundle)
    records = load_records()
    for cid in ids:
        if record_hash(records[cid]) != sample['input_hashes'][cid]:
            raise ValueError('Source transcript hash differs: ' + cid)
    checked = 0
    for effort in ['medium', 'high']:
        for arm in ['single', 'MAS', 'vote3']:
            rows = read(bundle / effort / (arm + '_predictions.json.gz'))['predictions']
            checked += check_scores(rows, ids, records, summary['scores'][effort][arm], effort + '/' + arm)
    close(sum(summary['usage'][e]['study']['recorded_usd'] for e in ['medium', 'high']),
          summary['actual_unique_study_usd'], 'unique study cost')
    close(summary['actual_unique_study_usd'] + summary['preflight_usd'],
          summary['total_new_recorded_usd'], 'total cost including probes')
    if not summary['audit']['only_sample_call_ids_sent'] or not summary['audit']['old_test_manifest_unchanged']:
        raise ValueError('Saved scope audit did not pass')
    print('LUNA_PUBLICATION_VERIFIED', json.dumps({'prediction_archives': count, 'point_scores': checked,
          'paired_development_calls': len(ids), 'new_API_requests': 0, 'Luna_test_calls': 0}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['gpt41', 'luna', 'all'], required=True)
    args = parser.parse_args()
    if args.version in ['gpt41', 'all']:
        verify_gpt41()
    if args.version in ['luna', 'all']:
        verify_luna()


if __name__ == '__main__':
    main()
