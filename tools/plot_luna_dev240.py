"""English development ablation chart from complete saved results; no API calls."""
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/luna-dev240-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'deliverables/luna_dev240_2026-12-02'


def main():
    s=json.loads((DEST/'results.json').read_text());conditions=s['conditions'];x=np.arange(len(conditions));labels=['None','Old 8','Pairs','Evidence','Reorder','Bank 2'];colors=['#64748b','#2563eb','#0d9488','#7c3aed','#a78bfa','#db2777']
    fig,axes=plt.subplots(2,4,figsize=(16.5,8.8))
    for row,subset in enumerate(['full240','validation120']):
        for col,(field,metric,title) in enumerate([('category','accuracy','Category accuracy'),('category','balanced_accuracy','Category balanced accuracy'),('consent',None,'Consent false positives'),('consent','FN','Consent false negatives')]):
            ax=axes[row,col];data=s['scores'][subset]
            if col<2:
                values=[data[c]['primary'][field]['metrics'][metric] for c in conditions];ci=[s['own_bootstrap_intervals'][subset][c][field][metric]['ci95'] for c in conditions];errors=np.array([[max(0,v-r[0]) for v,r in zip(values,ci)],[max(0,r[1]-v) for v,r in zip(values,ci)]])
            else:values=[data[c]['consent_FP' if col==2 else 'consent_FN'] for c in conditions];errors=None
            bars=ax.bar(x,values,color=colors,width=.7,yerr=errors,capsize=2)
            for i,(bar,v) in enumerate(zip(bars,values)):
                top=v+errors[1,i] if errors is not None else v;lab=f'{v:.3f}' if col<2 else str(v)
                ax.annotate(lab,(bar.get_x()+bar.get_width()/2,top),xytext=(0,5+(i%2)*5),textcoords='offset points',ha='center',fontsize=8)
            ax.set_title(('Full 240: ' if row==0 else 'Validation 120: ')+title,loc='left',fontsize=10,fontweight='bold');ax.set_xticks(x,labels,rotation=28,ha='right',fontsize=8)
            if col<2:ax.set_ylim(0,1.15)
            else:ax.set_ylim(0,max(1,ax.get_ylim()[1])*1.3)
            ax.spines[['top','right']].set_visible(False)
    fig.suptitle('Luna medium single: fixed development ablations and internal validation',x=.06,ha='left',fontsize=16,fontweight='bold')
    fig.text(.06,.065,'None: no examples; Old 8: original bank; Pairs: field-specific contrastive banks; Evidence: observations before labels.',fontsize=10)
    fig.text(.06,.04,f'Reorder / Bank 2 use selection-only parent: {s["selection"]["parent"]}. Parent fixed before stability/validation analysis; no validation reselection.',fontsize=10)
    fig.text(.06,.015,'No test / new human labels. Evidence: 9 final failures (3 in validation), retained as errors. Consent: only 11 positives total / 6 validation; no FN in any arm.',fontsize=9,color='#475569')
    fig.text(.06,-.008,'Accuracy bars: 95% whole-call bootstrap intervals; raw error counts. Neither new package passed the selection-only primary-improvement guard.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.06,right=.97,top=.87,bottom=.18,wspace=.32,hspace=.48);p=DEST/'comparison.png';fig.savefig(p,dpi=180,bbox_inches='tight');plt.close(fig);print(p)


if __name__=='__main__':main()
