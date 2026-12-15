"""CSV columns: group, value; optional pair_id. Only genuine matched pairs should be connected."""
import argparse,pandas as pd,matplotlib.pyplot as plt
from common import setup,export
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('csv');p.add_argument('output');p.add_argument('--ylabel',required=True);a=p.parse_args();setup();d=pd.read_csv(a.csv);groups=list(d.group.unique());pos={v:i for i,v in enumerate(groups)};fig,ax=plt.subplots(figsize=(4.6,3));
 if 'pair_id' in d:
  for _,v in d.groupby('pair_id'):
   if v.group.duplicated().any():raise ValueError('Duplicate pair/group; aggregate explicitly before plotting')
   v=v.assign(x=v.group.map(pos)).sort_values('x');ax.plot(v.x,v.value,color='0.65',alpha=.6)
 for k,v in d.groupby('group'):ax.scatter([pos[k]]*len(v),v.value,alpha=.6)
 ax.set_xticks(range(len(groups)),groups);ax.set_ylabel(a.ylabel);export(fig,a.output)
