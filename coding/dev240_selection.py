"""Prespecified selection-only metrics; validation outcomes never select the parent."""
import json
from pathlib import Path
from .io_utils import ROOT,load_records,write_json,file_hash
from .labels import normalize_codes,CATEGORIES
from .mas import PATHS,get_path
from .dev240_study import CANDIDATES,CORE
from tools.summarize_luna_fewshot_dev80 import categorical_statistic,distribution
ROOT=Path(ROOT)
PRIMARY={'category':['kappa','accuracy','balanced_accuracy']+[m+':'+c for m in ['precision','recall'] for c in CATEGORIES],
 'consent':['kappa','accuracy','balanced_accuracy','precision:yes','recall:yes','precision:no','recall:no','false_positive_rate','false_negative_rate']}
SECONDARY=['subcategory','transfer_intent','transfer_success','name_disclosure','qualification_questions']


def read(path):return json.loads(Path(path).read_text())
def pairs_for(ids,outputs,gold,field):
    return {c:(get_path(gold[c],PATHS[field]),outputs[c]['output']['labels'][field] if outputs[c]['output'] else None) for c in ids}


def summary(ids,outputs,gold):
    primary={}
    for field in PRIMARY:
        pairs=pairs_for(ids,outputs,gold,field);classes=sorted({g for g,p in pairs.values() if g is not None});labels=CATEGORIES if field=='category' else ['yes','no'];d=distribution(pairs,labels)
        primary[field]={'distribution':d,'metrics':{m:categorical_statistic(pairs,classes,m)(ids) for m in PRIMARY[field]}}
    c=primary['category'];y=primary['consent'];cm=c['metrics'];ym=y['metrics']
    return {'calls':len(ids),'primary':primary,'category_correct':sum(g==p for g,p in pairs_for(ids,outputs,gold,'category').values()),'consent_FN':y['distribution']['false_negatives'],'consent_FP':y['distribution']['false_positives'],'failed_stages':sum(outputs[c]['status']=='failed' for c in ids),'mean_primary_balanced_accuracy':(cm['balanced_accuracy']+ym['balanced_accuracy'])/2}


def choose_parent(experiment):
    e=Path(experiment);d=read(e/'design.json');m=read(e/'manifest.json');split=read(e/'split.json')
    if m['status'] not in ['core_complete','running_stability','complete']:raise ValueError('Finish core inference before selection')
    ids=split['selection'];records=load_records();gold={c:normalize_codes(c,records[c]['codes']) for c in ids};metrics={}
    for condition in CORE:
        rows=read(e/'conditions'/condition/'outputs.json')['outputs']
        if [p['call_id'] for p in rows]!=d['call_ids']:raise ValueError('Core coverage/order differs')
        metrics[condition]=summary(ids,{p['call_id']:p for p in rows},gold)
    base=metrics['no_examples'];eligible=[]
    for c in CANDIDATES:
        q=metrics[c]
        if q['category_correct']>=base['category_correct'] and q['consent_FN']<=base['consent_FN'] and q['failed_stages']<=base['failed_stages'] and (q['consent_FP']<base['consent_FP'] or q['mean_primary_balanced_accuracy']>base['mean_primary_balanced_accuracy']):eligible.append(c)
    if eligible:parent=min(eligible,key=lambda c:(-metrics[c]['mean_primary_balanced_accuracy'],metrics[c]['consent_FP'],CANDIDATES.index(c)))
    else:parent=min(CANDIDATES,key=lambda c:(max(0,metrics[c]['consent_FN']-base['consent_FN']),max(0,base['category_correct']-metrics[c]['category_correct']),-metrics[c]['mean_primary_balanced_accuracy'],CANDIDATES.index(c)))
    result={'parent':parent,'eligible_improvement':parent in eligible,'eligible_candidates':eligible,'selection_call_ids':ids,'selection_metrics':metrics,'validation_performance_accessed':False,'selection_rule':d['selection_rule'],'design_sha256':file_hash(e/'design.json'),'note':'Primary-field eligibility and a prespecified ranking statistic, not a universal performance score. If no candidate qualifies, the parent is diagnostic only. Stability variants do not replace this parent after validation.'}
    path=e/'selection.json'
    if path.exists():
        if read(path)!=result:raise ValueError('Frozen parent selection changed')
    else:write_json(str(path),result)
    return result
