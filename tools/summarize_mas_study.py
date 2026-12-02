"""Paired MAS contrasts, transparent usage and subgroup exports; no inference."""
import csv
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,file_hash,write_json
from coding.labels import normalize_codes
from coding.agreement import bootstrap_ci,kappa
from tools.evaluate_reviewed_results import prepared_statistics,FIELDS
from tools.run_mas_study import EXPERIMENT,BASE,SELECT_FIELDS,STAGES,usage,read
ROOT=Path(ROOT)


def main():
    design=read(EXPERIMENT/'design.json');selection=read(EXPERIMENT/'selection.json');records=load_records()
    evidence={};rows=[];subrows=[];usagerows=[]
    for partition in ['dev','test']:
        summary=read(EXPERIMENT/(partition+'_summary.json'));ids=design[partition+'_ids'];folder=EXPERIMENT/(partition+'_run')
        gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
        predictions={'adopted_baseline':read(BASE/(partition+'_ablations/gaps_only_predictions.json'))['predictions']}
        predictions.update({arm:read(folder/(arm+'_predictions.json'))['predictions'] for arm in summary['arm_usage']})
        by={a:{p['call_id']:p for p in ps} for a,ps in predictions.items()}
        stats={a:prepared_statistics(ids,gold,ps) for a,ps in by.items()}
        pairs=[(selection['mas'],selection['compute_control']),(selection['mas'],'compact_single'),(selection['compute_control'],'compact_single')]
        contrasts={}
        for arm,control in pairs:
            out={}
            for field in SELECT_FIELDS+['hook_phase.qualification.question']:
                def diff(cs,arm=arm,control=control,field=field):
                    x=stats[arm][field](cs);y=stats[control][field](cs)
                    return None if x is None or y is None else x-y
                out[field]={'difference':diff(ids),'ci95':bootstrap_ci(ids,diff)}
            contrasts[arm+'_minus_'+control]=out
        if partition=='test':
            from coding.qual_kit import read_sheet
            human=read_sheet(ROOT/'runs/agent/qualification_review/adjudicated_after_C_v1/adjudicated_sheet.csv')
            for arm,control in [(selection['mas'],'adopted_baseline'),(selection['mas'],selection['compute_control'])]:
                def accdiff(cs,arm=arm,control=control):return sum((by[arm][c]['qualification_outcome']['label']==human[c])-(by[control][c]['qualification_outcome']['label']==human[c]) for c in cs)/len(cs)
                contrasts.setdefault(arm+'_minus_'+control,{})['qualification_accuracy']={'difference':accdiff(list(human)),'ci95':bootstrap_ci(list(human),accdiff)}
        for arm,metrics in summary['metrics'].items():
            for field,score in metrics.items():
                paired=summary['paired_minus_adopted'][arm].get(field,{})
                rows.append({'partition':partition,'arm':arm,'field':field,'score':score,'adopted_baseline_score':summary['metrics']['adopted_baseline'][field],
                             'difference_vs_adopted':paired.get('difference',score-summary['metrics']['adopted_baseline'][field] if score is not None and summary['metrics']['adopted_baseline'][field] is not None else None),
                             'paired_ci95_low':(paired.get('ci95') or [None,None])[0],'paired_ci95_high':(paired.get('ci95') or [None,None])[1]})
            for name,slice in summary['slices'][arm].items():
                for field,score in slice['scores'].items():subrows.append({'partition':partition,'arm':arm,'group':name,'calls':slice['calls'],'field':field,'score':score,'interpretation':'Within-release descriptive subgroup; not external validation.'})
        for arm,u in summary['arm_usage'].items():usagerows.append({'partition':partition,'arm':arm,'logical_calls_per_record':len(STAGES[arm]),**u})
        failures={};stages={}
        for arm in summary['arm_usage']:
            failures[arm]=sum(arm in read(p) for p in folder.glob('calls/*/merge_failures.json'))
            stages[arm]=summary['arm_usage'][arm]['failed_stages']
        evidence[partition]={'additional_contrasts':contrasts,'merge_fallback_calls':failures,'failed_logical_stages':stages,
                             'source_sha256':file_hash(EXPERIMENT/(partition+'_summary.json'))}
    probes=ROOT/'runs/agent/mas_20261130/dev_run'
    overhead=usage(probes) if probes.exists() else None
    evidence['engineering_probe_v1_usage']=overhead
    evidence['actual_total_recorded_usd']=sum(read(EXPERIMENT/(p+'_summary.json'))['study_usage']['recorded_usd'] for p in ['dev','test'])+(overhead['recorded_usd'] if overhead else 0)
    bootstrap=EXPERIMENT/'service_bootstrap_20261201.json'
    if bootstrap.exists():
        boot=read(bootstrap)
        evidence['recovery_quota_bootstrap']={'usage':boot.get('usage',{}),'status':boot['status'],
            'scope':'One bounded health/quota request; not included in logical arm costs.'}
        evidence['actual_total_recorded_usd']+=boot.get('usage',{}).get('total_token_cost',0)
    recovery=EXPERIMENT/'guarded_recovery_20261201/completion.json'
    if recovery.exists():
        done=read(recovery)
        evidence['guarded_recovery']={'status':done['status'],'counts':done['counts'],
            'preserved_checkpoint_changes':done['preserved_checkpoint_changes'],
            'note':'New project routing only; frozen inference settings and selection retained.'}
    evidence['source_hashes']={'design':file_hash(EXPERIMENT/'design.json'),'selection':file_hash(EXPERIMENT/'selection.json'),'analysis_script':file_hash(Path(__file__))}
    evidence['guard']='No new annotations or post-test architecture selection. Logical arm costs share some requests and must not be summed as actual expenditure.'
    write_json(str(EXPERIMENT/'additional_analysis.json'),evidence)
    dest=ROOT/'deliverables'
    for filename,data in [('MAS_FIELD_RESULTS_2026-12-01.csv',rows),('MAS_SUBGROUP_RESULTS_2026-12-01.csv',subrows),('MAS_USAGE_2026-12-01.csv',usagerows)]:
        with (dest/filename).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in data for k in row)));w.writeheader();w.writerows(data)
    write_json(str(dest/'MAS_COMPARISON_2026-12-01.json'),{'selection':selection,'dev':read(EXPERIMENT/'dev_summary.json'),'test':read(EXPERIMENT/'test_summary.json'),'additional':evidence})
    print('RESULT_EXPORTS_COMPLETE',evidence['actual_total_recorded_usd'],flush=True)


if __name__=='__main__':main()
