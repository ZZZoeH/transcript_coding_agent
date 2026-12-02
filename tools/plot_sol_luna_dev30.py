"""Matched model differences and observed compute cost/latency; no API calls."""
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/sol-luna-dev30-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[1]


def main():
    d=json.loads((ROOT/'deliverables/SOL_VS_LUNA_DEV30_2026-12-01.json').read_text())
    fields=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent',
        'hook_phase.transfer.success','hook_phase.caller_identification.name','hook_phase.qualification.question']
    labels=[];values=[]
    for effort in ['medium','high']:
        for arm in ['single','MAS','vote3']:
            labels.append(arm+' / '+effort)
            values.append([d['differences'][effort][arm][f]['sol_minus_luna'] for f in fields])
    a=np.array(values,dtype=float);bound=max(.1,float(np.nanmax(np.abs(a))))
    fig=plt.figure(figsize=(15,7));grid=fig.add_gridspec(2,2,width_ratios=[2.4,1],wspace=.35,hspace=.55)
    ax=fig.add_subplot(grid[:,0]);bx=fig.add_subplot(grid[0,1]);cx=fig.add_subplot(grid[1,1])
    im=ax.imshow(a,vmin=-bound,vmax=bound,cmap='RdBu',aspect='auto')
    ax.set_xticks(range(7),['Category','Topic','Consent','Transfer intent','Transfer success','Name disclosure','Question set F1'],rotation=25,ha='right')
    ax.set_yticks(range(6),labels)
    for i in range(6):
        for j in range(7):
            value=a[i,j];ax.text(j,i,'undefined' if np.isnan(value) else f'{value:+.3f}',ha='center',va='center',fontsize=9,color='white' if abs(value)>bound*.65 else '#172554')
    ax.set_title('Sol minus Luna: matched field agreement',loc='left',fontweight='bold')
    bar=fig.colorbar(im,ax=ax,fraction=.035,pad=.025);bar.set_label('Difference in kappa or question-set F1')
    x=np.arange(2);width=.34
    for offset,model,color in [(-width/2,'luna','#2563eb'),(width/2,'sol','#8c1d40')]:
        us=[d['summaries'][model]['usage'][e]['study'] for e in ['medium','high']]
        bars=bx.bar(x+offset,[u['recorded_usd'] for u in us],width,label=model.title(),color=color)
        for b in bars:bx.text(b.get_x()+b.get_width()/2,b.get_height(),f'${b.get_height():.2f}',ha='center',va='bottom',fontsize=9)
        cx.bar(x+offset,[u['provider_seconds_per_response']['mean'] for u in us],width,label=model.title(),color=color)
    bx.set_xticks(x,['Medium','High']);cx.set_xticks(x,['Medium','High'])
    bx.set_ylabel('USD');cx.set_ylabel('Seconds per response')
    bx.set_title('Actual unique study charge',loc='left',fontweight='bold');cx.set_title('Mean provider processing time',loc='left',fontweight='bold')
    bx.set_ylim(0,bx.get_ylim()[1]*1.16);bx.legend(frameon=False,ncol=2)
    for p in [bx,cx]:
        for side in ['top','right']:p.spines[side].set_visible(False)
    fig.suptitle('GPT-6 Sol versus Luna on the same 30 development calls',x=.07,ha='left',fontsize=16,fontweight='bold')
    fig.text(.07,.035,'Blue favors Sol; red favors Luna. Point differences are exploratory; paired intervals are in the CSV. Transfer success has 13 annotated references.',fontsize=9,color='#475569')
    fig.text(.07,.013,'Costs exclude configuration probes. Shared stages are counted once. Models ran in separate service windows; latency is descriptive. No new test inference.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.14,right=.97,top=.86,bottom=.2)
    out=ROOT/'deliverables/SOL_VS_LUNA_DEV30_2026-12-01.png';fig.savefig(out,dpi=180,bbox_inches='tight');plt.close(fig);print(out)


if __name__=='__main__':main()
