"""Nonsecret technical progress only; intentionally does not calculate accuracy."""
import datetime
import json
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.run_medium_test import EXPERIMENT,read


def main():
    manifest=read(EXPERIMENT/'manifest.json');ledger=read(EXPERIMENT/'quota_ledger.json')
    counts={m:len(list((EXPERIMENT/'models'/m/'calls').glob('*/arms.json'))) for m in ['luna','sol']}
    elapsed=manifest.get('wall_seconds') if manifest['status']=='complete' else time.time()-datetime.datetime.fromisoformat(manifest['started_utc']).timestamp()
    report={'status':manifest['status'],'complete_calls_by_model':counts,'call_model_pairs_total':1166,'model_responses':ledger['completed'],
        'new_recorded_study_usd':round(ledger['recorded_request_cost'],6),'elapsed_seconds':round(elapsed,1),
        'current_concurrency_cap':ledger['concurrency'],'peak_inflight':ledger['peak_inflight'],'peak_provider_TPM':ledger['peak_provider_tokens'],
        'TPM_allowance':ledger['tpm'],'HTTP_errors':ledger['HTTP_errors'],'blocked':ledger['blocked']}
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
