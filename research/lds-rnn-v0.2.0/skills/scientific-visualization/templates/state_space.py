"""NPZ: states (samples x features), optional labels. PCA descriptive only, no attractor claims."""
import argparse,numpy as np,matplotlib.pyplot as plt
from common import setup,export
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('npz');p.add_argument('output');a=p.parse_args();setup();d=np.load(a.npz,allow_pickle=False);x=d['states'];x=x-x.mean(0);_,s,v=np.linalg.svd(x,full_matrices=False)
 if len(s)<2 or np.sum(s*s)==0:raise ValueError('PCA requires at least two dimensions and nonzero variance')
 z=x@v[:2].T;fig,ax=plt.subplots(figsize=(4.6,3));labels=d['labels'] if 'labels' in d else np.full(len(x),'observed')
 for k in np.unique(labels):m=labels==k;ax.scatter(z[m,0],z[m,1],label=str(k),alpha=.7)
 ax.set(xlabel=f'PC1 ({s[0]**2/np.sum(s*s):.1%})',ylabel=f'PC2 ({s[1]**2/np.sum(s*s):.1%})');ax.legend();export(fig,a.output)
