from train import *
from itertools import combinations
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=np.load(OUT/'students.npz');W,B,J,b,roots=[p[k] for k in ['W','B','Dale_J','Dale_b','roots']];r=json.load(open(OUT/'results.json'))
# Input removal, independent cue settings of the pre-existing decompression model.
nb=json.load(open(OUT/'source'/'R4_EI_integrated_rerun.ipynb'));ctx={}
for i in [2,4,6,9]:exec(''.join(nb['cells'][i]['source']),ctx)
old=np.load(OUT/'source'/'decompression_weights.npz');A=old['A_C'];ids=np.arange(24)
rec=[];exraw=None;exout=None
for dur,amp in [(16,11),(14,10),(13.6,11.2),(15.2,10.2),(12,12),(18,12)]:
 td,xd=ctx['simulate'](A[:,:136],A[:,136],duration=dur,amp=amp,end=80,dt=.4);raw=xd[:,:,:66].reshape(24,len(td),11,6).sum(2);u=2*raw
 # after removing real activity, autonomous delay is separate from decompression and is part of compression test
 ux=np.concatenate([u,np.zeros((24,501,6))],axis=1);yc=simulate(J,B,ux,b,dt=.4);rr,info=roots_for(J,b,yc[:,-1]);score=int(good(yc[:,-1],ids).sum());ev,ts=ctx['decode'](xd)
 rec.append(dict(duration=dur,amplitude=amp,decomp_correct=int(np.all(ev==SEQ,axis=1).sum()),compression_at_end=int(good(yc[:,len(td)-1],ids).sum()),compression_after_withdrawal=score,stable_correct_roots=int(((info[:,0]<1e-8)&(info[:,1]<0)&good(rr,ids)).sum())))
 if dur==16:exraw=raw;exout=yc;ext=td;exevents=ts;exu=ux
print('raw independent settings',rec,flush=True);r['raw_cue_tests']=rec
# Truncate by source readout event (evaluation only, not an input); test causal sufficiency as source events overlap.
pre=[]
for stage in range(4):
 ux=exu.copy()
 for a in range(24):ux[a,exevents[a,stage]+1:]=0
 y=simulate(J,B,ux,b,dt=.4,save=False);pre.append(dict(stage=stage+1,L=int(good(y,ids,1).sum()),LD=int(good(y,ids,2).sum()),LDS=int(good(y,ids,3).sum()),D_active=int((y[:,G[1]].max(1)>.32).sum()),S_active=int((y[:,G[2]].max(1)>.32).sum())))
r['raw_prefix']=pre;print('raw prefix',pre,flush=True)
# Order sensitivity: fixed same events, swapped first two / reversed. Compare original correct output, and validity of altered sequences.
_,u,ids,st,en=inputs(); shuffle=[]
for name,perm in [('reverse',[3,2,1,0]),('swap12',[1,0,2,3]),('swap23',[0,2,1,3]),('swap34',[0,1,3,2])]:
 alt=u.copy();t=np.arange(u.shape[1])*DT
 for a in range(24):
  for k in range(4):
   mask=(t>=st[a,k])&(t<en[a,k]);alt[a,mask]=0;alt[a,mask,SEQ[a,perm[k]]]=1
 z=simulate(J,B,alt,b,save=False);legal=np.array([any(np.array_equal(v,s) for s in SEQ) for v in SEQ[:,perm]]);altids=np.array([next((j for j,s in enumerate(SEQ) if np.array_equal(v,s)),0) for v in SEQ[:,perm]]);predvalid=int((good(z,altids)&legal).sum());complete=int(np.all(np.column_stack([z[:,g].max(1)>.32 for g in G]),1).sum());shuffle.append(dict(name=name,original_correct=int(good(z,ids).sum()),legal=int(legal.sum()),legal_correct=predvalid,complete=complete))
r['order_tests']=shuffle;print('order',shuffle,flush=True)
# All two-winner starts, root verification and 100-unit autonomous integration.
init=[]
for group in range(3):
 for pair in combinations(G[group],2):
  other=[i for i in range(3) if i!=group]
  for val in product(*[G[i] for i in other]):
   z=np.zeros(N); q=np.array([*pair,*val]);z[q]=.5;z[q+10]=.5;init.append(z)
init=np.array(init);r['mixed_challenge']={}
for name,(w,bb) in [('Teacher',(W,np.zeros(N))),('Dale',(J,b))]:
 zz=simulate(w,B,np.zeros((len(init),401,6)),bb,x0=init,save=False);multi=np.any(np.column_stack([(zz[:,g]>.32).sum(1)>1 for g in G]),axis=1);complete=np.all(np.column_stack([(zz[:,g]>.32).sum(1)==1 for g in G]),axis=1);rr,info=roots_for(w,bb,zz);valid=(info[:,0]<1e-8)&(info[:,1]<0)&(info[:,2]>0);multi_root=np.any(np.column_stack([(rr[:,g]>.32).sum(1)>1 for g in G]),axis=1);r['mixed_challenge'][name]=dict(total=len(init),multi_terminal=int(multi.sum()),complete_terminal=int(complete.sum()),stable_multi_root=int((multi_root&valid).sum()),stable_root=int(valid.sum()));print(name,r['mixed_challenge'][name],flush=True)
# Factor geometry, main effects & residual on 24 target states; only 3 factor groups are needed.
rr,_=roots_for(J,b,roots);arr=rr.reshape(6,2,2,N);mu=arr.mean((0,1,2));a=arr.mean((1,2))-mu;d=arr.mean((0,2))-mu;s=arr.mean((0,1))-mu;fit=mu+a[:,None,None]+d[None,:,None]+s[None,None,:];den=np.sum((arr-mu)**2);r['geometry']={'L_pct':float(100*4*np.sum(a*a)/den),'D_pct':float(100*12*np.sum(d*d)/den),'S_pct':float(100*12*np.sum(s*s)/den),'interaction_pct':float(100*np.sum((arr-fit)**2)/den)};print('geometry',r['geometry'],flush=True)
# Real neural activity trace: actual source events only for plotting, not inputs to compression.
j=np.flatnonzero(np.all(CONDS==[2,1,2],axis=1))[0];fig,axs=plt.subplots(3,1,figsize=(9,8),layout='constrained',sharex=True);tt=np.arange(exout.shape[1])*.4
for k in range(6):axs[0].plot(ext,exraw[j,:,k],label=f'P{k}');axs[0].set_ylabel('Shared source rate')
axs[0].legend(ncol=6,fontsize=8);axs[0].set_xlim(0,120)
for k,g in enumerate(G):
 for q in g:axs[1].plot(tt,exout[j,:,q],label=f'{["L","D","S"][k]}{q-g[0]}')
axs[1].legend(ncol=5,fontsize=8);axs[1].set_ylabel('Compression memory rate');axs[2].imshow(exout[j,:,:10].T,aspect='auto',extent=[0,tt[-1],9.5,-.5],cmap='viridis');axs[2].set(xlabel='Model time',ylabel='L / D / S memory units',xlim=(0,120));
for ax in axs:
 for k in exevents[j]:ax.axvline(ext[k],color='0.6',lw=.8,ls=':')
 ax.axvline(ext[-1],color='k',lw=1,ls='--')
fig.savefig(OUT/'real_neural_input.png',dpi=180);plt.close(fig)
json.dump(r,open(OUT/'results.json','w'),indent=2)
