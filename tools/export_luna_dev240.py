"""Publication-only scope and source snapshot for the completed development study."""
import hashlib
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import write_json,file_hash
from tools.run_luna_dev240 import ROOT,EXPERIMENT,design,read
from tools.export_luna_fewshot_test import source_snapshot


def main():
    d=design();m=read(EXPERIMENT/'manifest.json');dest=ROOT/'deliverables/luna_dev240_2026-12-02';s=read(dest/'results.json');bundle=dest/'evidence'
    if m['status']!='complete' or not s['audit']['all_checks_passed']:raise ValueError('Completed audited development results required')
    if file_hash(ROOT/'tools/summarize_luna_dev240.py')!=s['audit']['analysis_script_sha256']:raise ValueError('Completed analysis source changed')
    manifest=read(bundle/'publication_manifest.json')
    manifest['scope']='Authorized English development-only publication to a personal branch and new PR. No raw HTTP envelopes, credentials, report drafts or private handoffs. Historical test artifacts remain unchanged.'
    manifest['original_analysis_export_scope']='The analysis bundle was first produced locally before publication was requested; prediction bytes and metrics are unchanged.'
    write_json(str(bundle/'publication_manifest.json'),manifest);source_snapshot(bundle,d)
    write_json(str(bundle/'analysis_source_integrity.json'),{'path':'tools/summarize_luna_dev240.py','sha256':s['audit']['analysis_script_sha256'],'scope':'The exact analysis source is committed at this path; publication-only scope/snapshot changes do not rewrite completed metrics.'})
    print('DEV240_PUBLICATION_SNAPSHOT_EXPORTED',len(manifest['files']),'development output archives; no API requests')


if __name__=='__main__':main()
