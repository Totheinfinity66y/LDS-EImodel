"""Additional LDS probes. All are explicitly labelled as transfers."""
import json,sys,logging
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
logging.disable(logging.WARNING)
plt.rcParams.update({'font.family':'sans-serif','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
def save(d,k,f):
 for ext in ['png','pdf','svg']:f.savefig(d/(k+'.'+ext),dpi=300,bbox_inches='tight',pad_inches=.09)
 plt.close(f)
def unit(a):return a/np.linalg.norm(a)
def triad(ax,x,y,names,dirs):
 for name,(dx,dy) in zip(names,dirs):
  ax.plot([x,x+dx],[y,y+dy],lw=1.35,color='k',transform=ax.transAxes,clip_on=False)
  ax.text(x+dx*1.15,y+dy*1.15,name,ha='center' if dx==0 else 'left',va='bottom',transform=ax.transAxes,fontsize=10,clip_on=False)
def main(src,dest):
 runs=json.loads((src/'final.json').read_text())
 for k in runs:
  with np.load(src/(k+'.npz')) as z:d=dict(z)
  with np.load(Path(runs[k]['analyze_fixed_points'])/'arrays.npz') as z:a=dict(z)
  def folder(n):
   p=dest/n/'LDS'/k;p.mkdir(exist_ok=True,parents=True);return p
  p=folder('03_Sussillo')
  fig,ax=plt.subplots(figsize=(5.9,3.8))
  # parallel projection of shared PC coordinates
  pr=np.array([[0,1],[.66,.66],[1,0]])
  for v in a['paths']:ax.plot(*(v@pr).T,c='#3f72d5',lw=.57,alpha=.68)
  for v in a.get('unstable_paths',[]):
   ax.plot(*(v@pr).T,c='#ee2531',lw=.72)
   ax.plot(*(v[:3]@pr).T,c='#ee2531',lw=1.6)
  mask=a['point_type']=='fixed'
  for z,ud,ok in zip(a['projected'],a['unstable_dim'],mask):
   if ok:ax.scatter(*(z@pr),c='black' if ud==0 else '#69b631' if ud==1 else '#ce5089',s=34,marker='x',lw=1.8,zorder=10)
  ax.set_aspect('equal',adjustable='datalim');ax.axis('off')
  triad(ax,-.155,.045,['PC1','PC2','PC3'],[(0,.16),(.07,.1),(.1,0)])
  save(p,'F3_left',fig)
  np.savez_compressed(p/'F3_left.npz',projection=pr,paths=a['paths'],fixed=a['projected'][mask],unstable_dim=a['unstable_dim'][mask],unstable_paths=a.get('unstable_paths',[]))
  if 'U' not in d:continue
  W,U,b,alpha=d['W'],d['U'],d['b'],d['alpha']
  if int(d['go'])>=0:
   g=int(d['go']);direction=d['stimuli'][0,g]@U
   inp=unit(direction);pc=a['basis'][:,2];pc=unit(pc-inp*(inp@pc))
   T=np.stack([inp,pc],axis=1)
   amp=np.linspace(0,1,11);h=np.repeat(d['states'][0,g][None,:],11,axis=0);s=[h]
   for t in range(g,d['stimuli'].shape[1]):
    h=h+alpha*(np.tanh(h@W.T+b+amp[:,None]*(d['stimuli'][0,t]@U))-h);s.append(h)
   s=np.array(s);err=np.max(abs(s[:,-1]-d['states'][0,g:]))
   assert err<1e-4,err
   fig,ax=plt.subplots(figsize=(4.2,4.6))
   for i,y in enumerate(((s-s[0,0])@T).transpose(1,0,2)):
    ax.plot(*y.T,color='#2971cc' if i==10 else '#65d3ea',lw=1.1 if i==10 else .7)
   ax.set_aspect('equal',adjustable='datalim');ax.axis('off')
   triad(ax,-.16,-.06,['Input','PC3'],[(.1,0),(0,.11)])
   save(p,'F3_right',fig)
   np.savez_compressed(p/'F3_right.npz',state=s,projection=T,amplitude=amp,replay_error=err)
  # Equal trial weight, PCA on the time series of the average, center over time.
  p=folder('04_Mastro')
  X=d['states'].mean(0);X-=X.mean(0)
  _,s,V=np.linalg.svd(X,full_matrices=False)
  ratio=s/s.sum()
  fig,ax=plt.subplots(figsize=(3.2,2.7))
  ax.bar(np.arange(6)+.4,ratio[:6],width=.8,color='#2185ab')
  ax.set(xlim=(0,6),ylim=(0,1),xticks=[0,2,4,6],yticks=[0,.5,1],xlabel='PC number',ylabel='Explained std')
  save(p,'F2C_std',fig)
  np.savez_compressed(p/'F2C_std.npz',ratio=ratio,average=X,pcs=V)
  # Leading two modes of trained update alone. Sign convention fixes both vectors of each pair.
  M,S,N=np.linalg.svd(d['update'],full_matrices=False)
  ids=np.argmax(abs(M[:,:2]),axis=0)
  signs=np.sign(M[ids,np.arange(2)])
  M=M[:,:2]*signs*np.sqrt(len(W));N=N[:2].T*signs*S[:2]*np.sqrt(len(W))
  Q=N.T@M/len(W)
  p=folder('02_Beiran')
  fig,ax=plt.subplots(figsize=(2.1,2.1))
  extent=max(1.6,abs(Q).max());ax.imshow(Q,cmap='coolwarm',vmin=-extent,vmax=extent)
  ax.set(xticks=[0,1],yticks=[0,1],xticklabels=[r'$m_i^{(1)}$',r'$m_i^{(2)}$'],yticklabels=[r'$n_i^{(1)}$',r'$n_i^{(2)}$'])
  ax.yaxis.tick_right();ax.xaxis.tick_top();ax.tick_params(length=0,pad=5)
  for sp in ax.spines.values():sp.set_visible(False)
  for i,j in np.ndindex(2,2):ax.text(j,i,f'{Q[i,j]:.2f}',ha='center',va='center',fontsize=11)
  ax.text(-.07,.5,r'$\sigma_{mn}=$',transform=ax.transAxes,ha='right',va='center')
  save(p,'Fig3B_matrix',fig)
  np.savez_compressed(p/'modes.npz',m=M,n=N,overlap=Q,fraction=(S[:2]@S[:2])/(S@S))
  fig=plt.figure(figsize=(4.7,4.7))
  for i in range(2):
   for j in range(2):
    ax=fig.add_axes([.17+.335*j,.495-.335*i,.286,.286])
    x,y=M[:,j],N[:,i]
    ax.scatter(x,y,s=9,c='#e3442a',alpha=.58,edgecolors='none')
    line=np.array([-1,1])*np.max(abs(x))*1.05
    ax.plot(line,line*Q[i,j],'k--',lw=.9)
    ax.set(xlim=(-abs(line[0]),abs(line[0])),ylim=(-1.08*abs(y).max(),1.08*abs(y).max()))
    if not j:ax.set_ylabel(r'$n_i^{('+str(i+1)+')}$')
    else:ax.tick_params(labelleft=False)
    if i:ax.set_xlabel(r'$m_i^{('+str(j+1)+')}$')
    else:ax.tick_params(labelbottom=False)
    if not i or not j:
     for vertical in [False,True]:
      if (vertical and j) or (not vertical and i):continue
      t=N[:,i] if vertical else M[:,j]
      a2=fig.add_axes([.849,.495-.335*i,.073,.286] if vertical else [.17+.335*j,.83,.286,.073])
      a2.hist(t,bins=16,orientation='horizontal' if vertical else 'vertical',density=True,color='#eb715b',alpha=.7)
      val=np.linspace(-np.max(abs(t))*1.1,np.max(abs(t))*1.1,150)
      density=np.exp(-.5*((val-t.mean())/t.std())**2)/(np.sqrt(2*np.pi)*t.std())
      a2.plot(*((density,val) if vertical else (val,density)),lw=.85,c='k')
      if vertical:a2.set_ylim(ax.get_ylim())
      else:a2.set_xlim(ax.get_xlim())
      a2.set(xticks=[],yticks=[]);a2.spines['bottom' if vertical else 'left'].set_visible(False)
  save(p,'Fig3A',fig)
  print(k,ratio[:2],Q)
if __name__=='__main__':main(Path('runs/audit'),Path('runs/panels'))
