"""Dubreuil Fig 4a layout applied to the Fig 4b network. Use after dub_panels.py."""
from pathlib import Path
import numpy as np,sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
root=Path(sys.argv[1])
a=np.load(root/'Fig4.npz',allow_pickle=False)
features=a['source_features'];z=a['groups']
assert features.shape==(4096,7) and set(z)=={0,1}
colors=np.array(['#008447','#582896'])
cm=LinearSegmentedColormap.from_list('cov',['#34778b','#fafafa','#ea2d40'])
rng=np.random.default_rng(42)
perm=rng.permutation(len(z))
keys=['I','n','m','w']
def save(f,k):
 for ext in ('png','pdf','svg'):f.savefig(out/('Fig4a_'+k+'.'+ext),dpi=300,bbox_inches='tight',pad_inches=.075)
 plt.close(f)
for i in range(2):
 out=root/'connectivity'/('input_'+('A','B')[i])
 out.mkdir(exist_ok=True,parents=True)
 x=features[:,[i+2,1,0,6]]
 cv=np.stack([np.cov(x[z==j].T) for j in (0,1)])
 lim=np.ceil(10*np.abs(np.triu(cv,1)).max())/10
 np.savez_compressed(out/'cov.npz',covariance=cv,order=keys,limit=lim)
 for b in range(3):
  for c in range(b+1,4):
   f,ax=plt.subplots(figsize=(2.25,2.25))
   ax.axhline(0,c='.69',lw=.7);ax.axvline(0,c='.69',lw=.7)
   ax.scatter(x[perm,c],x[perm,b],s=2,alpha=.61,c=colors[z[perm]],linewidths=0,zorder=3)
   ax.set(xlim=np.array([-1,1])*1.05*abs(x[:,c]).max(),ylim=np.array([-1,1])*1.05*abs(x[:,b]).max())
   ax.text(.5,1.025,'$'+keys[c]+'_i$',ha='center',transform=ax.transAxes,fontsize=15)
   ax.text(1.055,.5,'$'+keys[b]+'_i$',va='center',transform=ax.transAxes,fontsize=15,rotation=-90)
   ax.axis('off');save(f,keys[c]+'_'+keys[b])
 for j in range(2):
  f,ax=plt.subplots(figsize=(2.9,2.45))
  v=np.where(np.tri(4,dtype=bool),np.nan,cv[j])[:-1,1:]
  im=ax.imshow(v,cmap=cm,vmin=-lim,vmax=lim)
  ax.xaxis.tick_top();ax.yaxis.tick_right();ax.tick_params(length=0,colors=colors[j],labelsize=13)
  ax.set(xticks=range(3),yticks=range(3),xticklabels=['$n$','$m$','$w$'],yticklabels=['$I$','$n$','$m$'])
  ax.spines[:].set_visible(False);ax.set_title('Population '+str(j+1),color=colors[j],pad=13)
  f.colorbar(im,ax=ax,ticks=[-lim,0,lim],fraction=.045,pad=.17).set_label('covariances')
  save(f,'population'+str(j+1))
