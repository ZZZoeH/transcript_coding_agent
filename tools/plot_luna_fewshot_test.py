"""Render English few-shot test comparisons from saved summaries; no API access."""
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/luna-fewshot-test-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[1];PREFIX='LUNA_FEWSHOT_TEST_2026-12-01'
ARMS=['single','MAS','vote3']
CONDITIONS=[('historical_','Historical no examples','#64748b'),('fewshot_','Same eight examples','#2563eb')]


def annotate(ax,bars,values,percent=False,offset=5,heights=None):
    heights=values if heights is None else heights
    for b,v,h in zip(bars,values,heights):
        label=f'{v:.0%}' if percent else (str(v) if isinstance(v,int) else f'{v:.3f}')
        ax.annotate(label,(b.get_x()+b.get_width()/2,h),xytext=(0,offset),textcoords='offset points',ha='center',va='bottom',fontsize=9)


def finish(fig,axes,title,footer,path):
    fig.suptitle(title,x=.065,ha='left',fontsize=16,fontweight='bold')
    fig.legend(*axes.flat[0].get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,.06))
    fig.text(.065,.031,'583 previously inspected test calls; exact development bank retained. Historical controls differ in service window/common example-contract wording.',fontsize=9,color='#475569')
    fig.text(.065,.009,footer,fontsize=9,color='#475569')
    fig.subplots_adjust(left=.065,right=.97,top=.87,bottom=.19,wspace=.28,hspace=.4)
    fig.savefig(path,dpi=180,bbox_inches='tight');plt.close(fig);print(path)


def main():
    s=json.loads((ROOT/'deliverables'/(PREFIX+'.json')).read_text());x=np.arange(3);width=.34
    pos=s['primary']['fewshot_single']['hook_phase.consent']['distribution']['per_class']['yes']['reference_calls'];neg=s['primary']['fewshot_single']['hook_phase.consent']['distribution']['per_class']['no']['reference_calls']
    panels=[('category','kappa','Category agreement (kappa)'),('category','balanced_accuracy','Category balanced accuracy'),('hook_phase.consent','kappa','Consent agreement (kappa)'),('hook_phase.consent','balanced_accuracy','Consent balanced accuracy'),('hook_phase.consent','false_positives',f'Consent false positives ({neg} negatives)'),('hook_phase.consent','false_negatives',f'Consent false negatives ({pos} positives)')]
    fig,axes=plt.subplots(2,3,figsize=(15,8.2))
    for ax,(field,metric,title) in zip(axes.flat,panels):
        for i,(prefix,label,color) in enumerate(CONDITIONS):
            if metric in ['false_positives','false_negatives']:
                values=[s['primary'][prefix+a][field]['distribution'][metric] for a in ARMS];errors=None
            else:
                data=[s['primary'][prefix+a][field]['metrics'][metric] for a in ARMS];values=[d['value'] for d in data]
                errors=np.array([[max(0,v-d['ci95'][0]) for v,d in zip(values,data)],[max(0,d['ci95'][1]-v) for v,d in zip(values,data)]])
            bars=ax.bar(x+(i-.5)*width,values,width,label=label,color=color,yerr=errors,capsize=3);annotate(ax,bars,values,offset=5+6*i,heights=[v+errors[1,j] for j,v in enumerate(values)] if errors is not None else values)
        ax.set_title(title,loc='left',fontweight='bold',fontsize=11);ax.set_xticks(x,['Single','MAS','Vote 3'])
        if metric in ['kappa','balanced_accuracy']:ax.set_ylim(min(-.08,ax.get_ylim()[0]),1.13)
        else:ax.set_ylim(0,max(1,ax.get_ylim()[1])*1.2)
        for side in ['top','right']:ax.spines[side].set_visible(False)
    finish(fig,axes,'Luna medium: fixed few-shot comparison on the existing test split','Kappa/balanced-accuracy bars: 95% whole-call bootstrap intervals on defined draws. Raw errors accompany agreement; exploratory, unadjusted comparisons.',ROOT/'deliverables'/(PREFIX+'_PRIMARY.png'))
    panels=[('category','Category kappa'),('subcategory','Topic kappa'),('hook_phase.consent','Consent kappa'),('hook_phase.transfer.intent','Transfer-intent kappa'),('hook_phase.transfer.success','Transfer-success kappa'),('hook_phase.caller_identification.name','Name-disclosure kappa'),('hook_phase.qualification.question','Question-set F1'),('human','Human qualification accuracy (50)')]
    fig,axes=plt.subplots(2,4,figsize=(16,8.2))
    for ax,(field,title) in zip(axes.flat,panels):
        for i,(prefix,label,color) in enumerate(CONDITIONS):
            values=[s['human_qualification'][prefix+a]['accuracy'] if field=='human' else s['scores'][prefix+a][field] for a in ARMS]
            bars=ax.bar(x+(i-.5)*width,values,width,label=label,color=color);annotate(ax,bars,values,percent=field=='human',offset=5+13*i)
        ax.set_title(title,loc='left',fontweight='bold',fontsize=10);ax.set_xticks(x,['Single','MAS','Vote 3']);ax.set_ylim(-.03,1.14)
        for side in ['top','right']:ax.spines[side].set_visible(False)
    finish(fig,axes,'Luna medium: all bounded field scores and existing human outcomes','Point estimates only; paired intervals are in the CSV/JSON. Measures use different reference labels/denominators. Locked fields inherit the saved base.',ROOT/'deliverables'/(PREFIX+'_FIELDS.png'))


if __name__=='__main__':main()
