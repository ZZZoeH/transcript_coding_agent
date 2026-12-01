"""Verify compressed publication evidence and point scores without API requests."""
import argparse
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT, load_records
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['gpt41'], required=True)
    parser.parse_args()
    verify_gpt41()


if __name__ == '__main__':
    main()
