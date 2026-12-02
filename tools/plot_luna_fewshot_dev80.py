"""English primary-outcome figure for the completed Luna few-shot development study."""
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/luna-fewshot-dev80-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[1]


def main():
    s=json.loads((ROOT/'deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.json').read_text())
    arms=['single','MAS','vote3'];x=np.arange(3);width=.34
    panels=[('category','kappa','Category agreement (kappa)'),('category','balanced_accuracy','Category balanced accuracy'),
            ('hook_phase.consent','kappa','Consent agreement (kappa)'),('hook_phase.consent','balanced_accuracy','Consent balanced accuracy'),
            ('hook_phase.consent','false_positives','Consent false positives (77 negatives)'),('hook_phase.consent','false_negatives','Consent false negatives (3 positives)')]
    fig,axes=plt.subplots(2,3,figsize=(15,8.2))
    for ax,(field,metric,title) in zip(axes.flat,panels):
        for offset,condition,label,colour in [(-width/2,'no_examples','No examples','#64748b'),(width/2,'shared_8_examples','Same eight examples','#2563eb')]:
            if metric in ['false_positives','false_negatives']:
                values=[s['primary'][condition][a][field]['distribution'][metric] for a in arms];errors=None
            else:
                data=[s['primary'][condition][a][field]['metrics'][metric] for a in arms];values=[d['value'] for d in data]
                errors=np.array([[max(0,v-d['ci95'][0]) for v,d in zip(values,data)],[max(0,d['ci95'][1]-v) for v,d in zip(values,data)]])
            bars=ax.bar(x+offset,values,width,label=label,color=colour,yerr=errors,capsize=3)
            for b,v in zip(bars,values):ax.annotate(str(v) if isinstance(v,int) else f'{v:.3f}',(b.get_x()+b.get_width()/2,b.get_height()),xytext=(0,5),textcoords='offset points',ha='center',va='bottom',fontsize=9)
        ax.set_title(title,loc='left',fontweight='bold',fontsize=11);ax.set_xticks(x,['Single','MAS','Vote 3'])
        if metric in ['kappa','balanced_accuracy']:ax.set_ylim(min(-.08,ax.get_ylim()[0]),1.13)
        elif metric=='false_negatives':ax.set_ylim(0,3.65);ax.set_yticks([0,1,2,3])
        else:ax.set_ylim(0,max(1,ax.get_ylim()[1])*1.2)
        for side in ['top','right']:ax.spines[side].set_visible(False)
    fig.suptitle('Luna medium: matched few-shot comparison on 80 development calls',x=.06,ha='left',fontsize=16,fontweight='bold')
    fig.legend(*axes.flat[0].get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,.065))
    fig.text(.06,.035,'Same fixed fitting examples for every role/target; no test run or new human labels. Kappa/balanced-accuracy bars show whole-call bootstrap intervals on defined draws.',fontsize=9,color='#475569')
    fig.text(.06,.014,'Only 3 consent-positive calls; recall estimates and intervals are unstable. Evaluation categories: 68 telemarketing, 12 vishing_gov. Raw counts accompany kappa.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.06,right=.97,top=.87,bottom=.19,wspace=.25,hspace=.4)
    p=ROOT/'deliverables/LUNA_FEWSHOT_DEV80_2026-12-01.png';fig.savefig(p,dpi=180,bbox_inches='tight');plt.close(fig);print(p)


if __name__=='__main__':main()
