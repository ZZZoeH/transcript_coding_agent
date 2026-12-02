"""Matched Sol-minus-Luna development differences; no inference or test scoring."""
import csv
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import ROOT,load_records,write_json
from coding.labels import normalize_codes
from coding.agreement import bootstrap_ci
from tools.evaluate_reviewed_results import prepared_statistics

ROOT=Path(ROOT)
FIELDS=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent',
        'hook_phase.transfer.success','hook_phase.caller_identification.name','hook_phase.qualification.question']


def read(path):return json.loads(Path(path).read_text())


def main():
    experiments={m:ROOT/('runs/agent/'+m+'_effort_dev30_20261201') for m in ['luna','sol']}
    designs={m:read(p/'design.json') for m,p in experiments.items()}
    ids=designs['luna']['call_ids']
    if ids!=designs['sol']['call_ids']:raise ValueError('Models do not use the same ordered sample')
    for m,p in experiments.items():
        if read(p/'manifest.json')['status']!='complete':raise ValueError('Incomplete model study: '+m)
        if designs[m]['partition']!='development_only':raise ValueError('Development scope changed')
    records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids}
    stats={};rows=[];contrasts={}
    for m,p in experiments.items():
        stats[m]={}
        for effort in ['medium','high']:
            stats[m][effort]={}
            for arm in ['single','MAS','vote3']:
                predictions=read(p/'conditions'/effort/(arm+'_predictions.json'))['predictions']
                if [r['call_id'] for r in predictions]!=ids:raise ValueError('Output denominator/order differs')
                stats[m][effort][arm]=prepared_statistics(ids,gold,{r['call_id']:r for r in predictions})
    for effort in ['medium','high']:
        contrasts[effort]={}
        for arm in ['single','MAS','vote3']:
            contrasts[effort][arm]={}
            for field in FIELDS:
                def difference(sample,effort=effort,arm=arm,field=field):
                    a=stats['sol'][effort][arm][field](sample);b=stats['luna'][effort][arm][field](sample)
                    return None if a is None or b is None else a-b
                ci=bootstrap_ci(ids,difference);point=difference(ids)
                contrasts[effort][arm][field]={'sol_minus_luna':point,'ci95':ci}
                rows.append({'partition':'development','calls':30,'reasoning_effort':effort,'arm':arm,'field':field,
                    'measure':'set_F1' if field.endswith('.question') else 'Cohen_kappa',
                    'sol_score':stats['sol'][effort][arm][field](ids),'luna_score':stats['luna'][effort][arm][field](ids),
                    'sol_minus_luna':point,'paired_ci95_low':(ci or [None,None])[0],'paired_ci95_high':(ci or [None,None])[1]})
    summaries={m:read(p/'summary.json') for m,p in experiments.items()}
    result={'partition':'development_only','calls':30,'models':{m:designs[m]['model'] for m in experiments},
        'bootstrap':{'unit':'paired_whole_call','rounds':1000,'seed':598,'multiplicity_adjustment':False},
        'differences':contrasts,'summaries':{m:{k:summaries[m][k] for k in ['scores','metric_reference_denominators','usage','actual_unique_study_usd','preflight_usd','total_new_recorded_usd','actual_interleaved_study_wall_seconds']} for m in summaries},
        'interpretation':'Matched codebook, sample, role prompts, schemas, merge, repair and output bounds. Independent specialist inputs match; judge hypotheses and any repair feedback derive from each model and may differ. Models were run sequentially in separate study windows; latency may reflect provider conditions as well as model differences. No human-outcome accuracy or new test comparison. Small reused sample; unadjusted intervals are descriptive.'}
    destination=ROOT/'deliverables';write_json(str(destination/'SOL_VS_LUNA_DEV30_2026-12-01.json'),result)
    with (destination/'SOL_VS_LUNA_DEV30_2026-12-01.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    print('MATCHED_MODEL_COMPARISON_COMPLETE',len(rows),'paired field contrasts')


if __name__=='__main__':main()
