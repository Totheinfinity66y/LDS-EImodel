"""CSV columns: group, value. ECDF displays actual samples without density assumptions."""
import argparse,numpy as np,pandas as pd,matplotlib.pyplot as plt
from common import setup,export
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('csv');p.add_argument('output');p.add_argument('--xlabel',required=True);a=p.parse_args();setup();d=pd.read_csv(a.csv);fig,ax=plt.subplots(figsize=(4.6,3));
 for k,v in d.groupby('group'):
  x=np.sort(v.value.dropna().to_numpy());
  if len(x):ax.step(x,np.arange(1,len(x)+1)/len(x),where='post',label=f'{k} (n={len(x)})')
 ax.set(xlabel=a.xlabel,ylabel='ECDF');ax.legend();export(fig,a.output)
