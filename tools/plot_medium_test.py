"""English field, human-outcome and compute charts from committed test summaries."""
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/medium-test-mpl-20261201')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[1]


def main():
    s=json.loads((ROOT/'deliverables/MEDIUM_TEST_RESULTS_2026-12-01.json').read_text())
    systems=['adopted','gpt41_single','gpt41_MAS','gpt41_vote3','luna_single','luna_MAS','luna_vote3','sol_single','sol_MAS','sol_vote3']
    names=['Adopted gap filling','GPT-4.1 / single','GPT-4.1 / MAS','GPT-4.1 / vote 3','Luna medium / single','Luna medium / MAS','Luna medium / vote 3','Sol medium / single','Sol medium / MAS','Sol medium / vote 3']
    fields=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent','hook_phase.transfer.success','hook_phase.caller_identification.name']
    data=np.array([[s['scores'][a][f] if s['scores'][a][f] is not None else np.nan for f in fields] for a in systems])
    fig,(ax,bx,cx)=plt.subplots(1,3,figsize=(17,8),gridspec_kw={'width_ratios':[2.4,1,1]},sharey=True)
    im=ax.imshow(data,vmin=0,vmax=1,cmap='Blues',aspect='auto')
    ax.set_xticks(range(6),['Category','Topic','Consent','Transfer intent','Transfer success','Name disclosure'],rotation=25,ha='right');ax.set_yticks(range(len(systems)),names)
    for i in range(len(systems)):
        for j in range(6):
            v=data[i,j];ax.text(j,i,'undefined' if np.isnan(v) else f'{v:.3f}',ha='center',va='center',fontsize=9,color='white' if v>.62 else '#172554')
    ax.set_title('Call-level agreement (Cohen\'s kappa)',loc='left',fontweight='bold')
    colours=['#64748b']+['#a66b00']*3+['#2563eb']*3+['#8c1d40']*3
    y=np.arange(len(systems));qf=[s['scores'][a]['hook_phase.qualification.question'] for a in systems];acc=[s['human_qualification'][a]['accuracy'] for a in systems]
    for panel,vals,title in [(bx,qf,'Question-set F1'),(cx,acc,'Human outcome accuracy')]:
        bars=panel.barh(y,vals,color=colours,height=.62);panel.set_xlim(0,1.2);panel.tick_params(axis='y',left=False,labelleft=False)
        panel.set_title(title,loc='left',fontweight='bold')
        for b,v in zip(bars,vals):panel.text(v+.015,b.get_y()+b.get_height()/2,f'{v:.3f}' if panel is bx else f'{round(v*50)}/50',va='center',fontsize=9)
        for side in ['top','right']:panel.spines[side].set_visible(False)
        panel.set_xticks([0,.5,1])
    bx.set_xlabel('583 calls');cx.set_xlabel('50 finalized human labels')
    fig.suptitle('Medium-only model and architecture comparison on the existing test split',x=.06,ha='left',fontsize=17,fontweight='bold')
    fig.text(.06,.035,'Exploratory: the test split was inspected earlier. Point estimates; paired whole-call intervals, reference missingness and technical failures are in the CSV/JSON.',fontsize=9,color='#475569')
    fig.text(.06,.015,'Rare mismatch class: one reference, missed by every system. New passes inherit base fields; historical GPT-4.1 differs in endpoint/temperature.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.2,right=.97,top=.86,bottom=.19,wspace=.18)
    path=ROOT/'deliverables/MEDIUM_TEST_COMPARISON_2026-12-01.png';fig.savefig(path,dpi=180,bbox_inches='tight');plt.close(fig);print(path)
    fig,(ax,bx)=plt.subplots(1,2,figsize=(12,5));models=['luna','sol'];costs=[s['usage'][m]['study']['recorded_usd'] for m in models];lat=[s['usage'][m]['study']['provider_seconds_per_response']['mean'] for m in models]
    for panel,vals,title,unit in [(ax,costs,'Actual unique study charge','USD'),(bx,lat,'Mean provider processing time','Seconds per response')]:
        bars=panel.bar(['Luna medium','Sol medium'],vals,color=['#2563eb','#8c1d40'],width=.55)
        panel.set_title(title,loc='left',fontweight='bold');panel.set_ylabel(unit);panel.set_ylim(0,max(vals)*1.22)
        for b,v in zip(bars,vals):panel.text(b.get_x()+b.get_width()/2,v,f'{v:.3f}',ha='center',va='bottom')
        for side in ['top','right']:panel.spines[side].set_visible(False)
    fig.suptitle('Measured compute for 583 calls per model',x=.08,ha='left',fontweight='bold',fontsize=15)
    fig.text(.08,.035,'Each model uses four unique shared stages per call to support single, MAS and vote controls. Do not sum overlapping logical-arm charges.',fontsize=9,color='#475569')
    fig.text(.08,.012,'The shared interleaved wall time is reported separately. Provider response time is not end-to-end call time or human review time.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.09,right=.97,top=.81,bottom=.19,wspace=.3)
    path=ROOT/'deliverables/MEDIUM_TEST_COST_LATENCY_2026-12-01.png';fig.savefig(path,dpi=180,bbox_inches='tight');plt.close(fig);print(path)


if __name__=='__main__':main()
