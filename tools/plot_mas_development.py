"""Scientific heatmap of the completed development comparison, not test results."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/mas-matplotlib-20261130')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from tools.run_mas_study import EXPERIMENT,ROOT,read,SELECT_FIELDS

def main():
 d=read(ROOT/'deliverables/MAS_COMPARISON_2026-12-01.json')['dev']
 arms=['adopted_baseline','compact_single','vote3','specialist_judge','debate','self_refine3']
 names=['Adopted baseline (reused)','Fresh single pass (1)','Independent vote (3)','Specialists + judge (3)','One-round debate (6)','Self-revision (3)']
 fields=['Category','Topic','Consent request','Transfer intent','Transfer success','Name disclosure']
 a=np.array([[d['metrics'][arm][f] for f in SELECT_FIELDS] for arm in arms])
 fig,ax=plt.subplots(figsize=(12.2,5.5));im=ax.imshow(a,vmin=0,vmax=1,cmap='Blues',aspect='auto')
 ax.set_xticks(np.arange(6),fields,fontsize=10);ax.set_yticks(np.arange(6),names,fontsize=10)
 for i in range(6):
  for j in range(6):ax.text(j,i,f'{a[i,j]:.3f}',ha='center',va='center',fontsize=11,color='white' if a[i,j]>.62 else '#172554')
 for label in ax.get_yticklabels():
  if label.get_text().startswith('Specialists'):label.set_color('#8C1D40');label.set_fontweight('bold')
 ax.set_title('Call-level agreement on 80 reused development calls',loc='left',pad=18,fontweight='bold',fontsize=15)
 ax.set_xticks(np.arange(-.5,6,1),minor=True);ax.set_yticks(np.arange(-.5,6,1),minor=True);ax.grid(which='minor',color='white',linewidth=2);ax.tick_params(which='minor',bottom=False,left=False)
 cb=fig.colorbar(im,ax=ax,fraction=.035,pad=.025);cb.set_label("Cohen's kappa",fontsize=11)
 fig.text(.02,.035,'Parentheses show logical calls per transcript. Point estimates only; paired intervals are in the saved analysis. Development architecture selection; the separate test comparison is exploratory.',fontsize=9,color='#475569')
 fig.subplots_adjust(left=.24,right=.94,top=.84,bottom=.17)
 path=ROOT/'deliverables/MAS_DEVELOPMENT_COMPARISON_2026-11-30.png';fig.savefig(path,dpi=180,bbox_inches='tight');plt.close(fig);print('FIGURE_SAVED',path)

if __name__=='__main__':main()
