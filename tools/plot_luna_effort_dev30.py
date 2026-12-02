"""Development-only Luna reasoning comparison figure from completed results."""
import sys,os,json
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/luna-dev30-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parents[1]


def main():
    d=json.loads((ROOT/'deliverables/LUNA_DEV30_MEDIUM_HIGH_2026-12-01.json').read_text())
    fields=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent','hook_phase.transfer.success','hook_phase.caller_identification.name']
    names=['Category','Topic','Consent','Transfer intent','Transfer success','Name disclosure']
    labels=[];data=[]
    for arm in ['single','MAS','vote3']:
        for e in ['medium','high']:
            labels.append(arm+' / '+e);data.append([d['scores'][e][arm][f] if d['scores'][e][arm][f] is not None else np.nan for f in fields])
    data=np.array(data)
    fig,(ax,bx)=plt.subplots(1,2,figsize=(14,5.4),gridspec_kw={'width_ratios':[2.2,1]})
    im=ax.imshow(data,vmin=0,vmax=1,cmap='Blues',aspect='auto')
    ax.set_xticks(range(6),names,rotation=20,ha='right');ax.set_yticks(range(6),labels)
    for i in range(6):
        for j in range(6):
            v=data[i,j];ax.text(j,i,'undefined' if np.isnan(v) else f'{v:.3f}',ha='center',va='center',fontsize=10,color='white' if v>.62 else '#172554')
    ax.set_title('Release-label agreement on the same 30 development calls',loc='left',fontweight='bold')
    c=fig.colorbar(im,ax=ax,fraction=.035,pad=.025);c.set_label("Cohen's kappa")
    costs=[d['usage'][e]['study']['recorded_usd'] for e in ['medium','high']]
    bars=bx.bar(['Medium','High'],costs,color=['#2563eb','#8c1d40'],width=.55)
    for bar,value in zip(bars,costs):bx.text(bar.get_x()+bar.get_width()/2,value,f'${value:.3f}',ha='center',va='bottom')
    bx.set_ylim(0,max(costs)*1.25);bx.set_ylabel('USD, unique shared study requests');bx.set_title('Actual study cost',loc='left',fontweight='bold')
    for edge in ['top','right']:bx.spines[edge].set_visible(False)
    fig.suptitle('GPT-6 Luna: medium versus high reasoning',x=.08,ha='left',fontsize=16,fontweight='bold')
    fig.text(.08,.025,'Development pilot only. Point estimates; paired whole-call intervals are in the CSV. No test inference or human-outcome test scoring.',fontsize=9,color='#475569')
    fig.subplots_adjust(left=.14,right=.96,top=.83,bottom=.23,wspace=.42)
    path=ROOT/'deliverables/LUNA_DEV30_MEDIUM_HIGH_2026-12-01.png';fig.savefig(path,dpi=180,bbox_inches='tight');plt.close(fig);print(path)


if __name__=='__main__':main()
