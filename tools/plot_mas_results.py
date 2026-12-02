"""Create a standalone scientific comparison figure from the frozen MAS test summary."""
import json
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/mas-matplotlib-20261130')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from tools.run_mas_study import EXPERIMENT,ROOT,read


def main():
    public=read(ROOT/'deliverables/MAS_COMPARISON_2026-12-01.json');d=public['test'];sel=public['selection']
    arms=['adopted_baseline','compact_single',sel['compute_control'],sel['mas']]
    labels=['Adopted baseline','Fresh single pass','Independent vote (3)','Specialists + evidence judge']
    colors=['#64748B','#2563EB','#A66B00','#8C1D40']
    fields=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent','hook_phase.transfer.success','hook_phase.caller_identification.name']
    names=['Category','Topic','Consent request','Transfer intent','Transfer success','Name disclosure']
    fig,(ax,bx)=plt.subplots(1,2,figsize=(13.8,6.5),gridspec_kw={'width_ratios':[1.75,1]})
    for j,(arm,label,color) in enumerate(zip(arms,labels,colors)):
        y=np.arange(len(fields))+(j-1.5)*.13
        xs=[d['metrics'][arm][f] for f in fields]
        ax.scatter(xs,y,s=52,color=color,label=label,zorder=3)
        if arm==sel['mas']:
            for x,yy in zip(xs,y):ax.annotate(f'{x:.3f}',(x,yy),xytext=(6,0),textcoords='offset points',fontsize=9,va='center',color=color)
    ax.set_yticks(np.arange(len(fields)),names);ax.invert_yaxis();ax.set_xlim(-.03,1.07)
    ax.set_xlabel("Cohen's kappa",fontsize=11);ax.set_title('Targeted call-level agreement (583 calls)',loc='left',fontweight='bold',pad=15)
    ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True)
    for spine in ['top','right']:ax.spines[spine].set_visible(False)
    values=[d['qualification'][a]['accuracy']*100 for a in arms]
    bars=bx.barh(np.arange(4),values,color=colors,height=.57)
    bx.set_yticks(np.arange(4),['Baseline','Single pass','Vote (3)','Specialists + judge']);bx.invert_yaxis();bx.set_xlim(0,110)
    bx.set_xlabel('Accuracy (%)',fontsize=11);bx.set_title('Qualification outcomes (50 calls)',loc='left',fontweight='bold',pad=15)
    for bar,value,arm in zip(bars,values,arms):
        correct=round(value*.5);bx.text(value+1,bar.get_y()+bar.get_height()/2,f'{value:.0f}% ({correct}/50)',va='center',fontsize=10)
    for spine in ['top','right']:bx.spines[spine].set_visible(False)
    fig.legend(*ax.get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,.045),fontsize=10)
    fig.suptitle('Frozen MAS comparison on the existing exploratory test split',x=.07,ha='left',fontsize=15,fontweight='bold')
    fig.text(.07,.018,'Point estimates. Paired whole-call bootstrap intervals and logical API costs are in the result tables. Turn labels and execution are locked.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.14,right=.975,top=.83,bottom=.23,wspace=.45)
    out=ROOT/'deliverables/MAS_TEST_COMPARISON_2026-12-01.png';fig.savefig(out,dpi=180,bbox_inches='tight');plt.close(fig)
    print('PLOT_SAVED',out)


if __name__=='__main__':main()
