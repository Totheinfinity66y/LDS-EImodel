from train import *
from scipy.linalg import cholesky,solve_triangular
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=np.load(OUT/'teacher.npz');W,B,X,u,t,ids,st,en,roots=[p[k] for k in ['W','B','X','u','t','ids','st','en','roots']];b0=np.zeros(N)
rg=np.random.default_rng(1234)
# Teacher hints only; fixed sensory projection B shared. No student receives hints.
tt,ut,it,stt,ent=inputs(19,repeat=3,jitter=True,noise=.01)
original=simulate(W,B,ut);teacher=simulate(W,B,ut,hint=.02*original)
print('hint teacher',good(teacher[:,-1],it).sum(),'/ ',len(it),flush=True)
aug=lambda z:np.c_[z,np.ones(len(z))]
Z1=aug(teacher[:,::4].reshape(-1,N));F1=Z1[:,:N]@W.T+.02*original[:,::4].reshape(-1,N)
Z2=aug(original[:,::4].reshape(-1,N));F2=Z2[:,:N]@W.T
nom=original[:,::10].reshape(-1,N);base=np.concatenate([nom,roots.repeat(20,axis=0)]);off=np.concatenate([(1-s)*base+s*.5*rg.random(base.shape) for s in [.05,.15,.3]]);Z3=aug(off);F3=off@W.T
# Fit target recurrent currents using equal group weights; row-specific Dale bounds.
def stats(z,f,w=1):return w*z.T@z/len(z),w*f.T@z/len(z)
def fit(parts, constrained=True):
 Gm=1e-8*np.eye(N+1);Hm=np.zeros((N,N+1))
 for z,f,w in parts:
  g,h=stats(z,f,w);Gm+=g;Hm+=h
 if not constrained:return np.linalg.solve(Gm,Hm.T).T
 L=cholesky(Gm,lower=True);a=L.T;ys=solve_triangular(L,Hm.T,lower=True);lo=np.full(N+1,-np.inf);hi=np.full(N+1,np.inf);lo[E]=0;hi[I]=0
 return np.array([lsq_linear(a,ys[:,i],bounds=(lo,hi),tol=1e-10,method='bvls').x for i in range(N)])
parts=[(Z1,F1,1),(Z2,F2,1),(Z3,F3,2)]
models={};logs=[]
for name,ps,const in [('trajectory_only',parts[:1],False),('unconstrained',parts,False),('Dale',parts,True)]:
 A=fit(ps,const);J,b=A[:,:N],A[:,N]
 for ep in range(3):
  S=simulate(J,B,ut,b);loss=np.sqrt(np.mean((S-original)**2));logs.append([name,ep,int(good(S[:,-1],it).sum()),float(loss),float(np.linalg.norm(J-W)/np.linalg.norm(W))]);print(logs[-1],flush=True)
  if ep<2:
   Zs=aug(S[:,::4].reshape(-1,N));A=fit(ps+[(Zs,F1,1)],const);J,b=A[:,:N],A[:,N]
 models[name]=(J,b)
pd.DataFrame(logs,columns=['model','epoch','correct','rmse','rel_weight_error']).to_csv(OUT/'student_training.csv',index=False)
# Independent held-out time/amplitude/noise trials, long persistence, root and basin tests.
test_t,test_u,test_ids,test_st,test_en=inputs(823,repeat=10,jitter=True,noise=.025,delay=100)
noise=.5*np.random.default_rng(792).random((24,20,N));rep=np.repeat(np.arange(24),20)
results={};traces={};test_models={'Teacher':(W,b0),**models};basin_strength=[.05,.15,.3,.5]
for name,(J,b) in test_models.items():
 Y=simulate(J,B,u,b);YT=simulate(J,B,test_u,b);ok,prem=causal(Y,t,ids,st,en);okj,premj=causal(YT,test_t,test_ids,test_st,test_en);r,info=roots_for(J,b,Y[:,-1]);g=good(r,ids);valid=(info[:,0]<1e-8)&(info[:,1]<0)&(info[:,2]>0)&g
 basin=[]
 for s in basin_strength:
  z=((1-s)*r[:,None,:]+s*noise).reshape(-1,N);zz=simulate(J,B,np.zeros((len(z),401,6)),b,x0=z,save=False);basin.append(int(good(zz,rep).sum()))
 zlong=simulate(J,B,np.zeros((24,1281,6)),b,x0=Y[:,-1],save=False)
 results[name]=dict(standard=int(good(Y[:,-1],ids).sum()),causal=ok,premature=prem,jitter=int(good(YT[:,-1],test_ids).sum()),jitter_causal=okj,jitter_premature=premj,stable_roots=int(valid.sum()),max_residual=float(info[:,0].max()),worst_alpha=float(info[:,1].max()),long_delay=int(good(zlong,ids).sum()),basin=basin,weight_error=float(np.linalg.norm(J-W)/np.linalg.norm(W)),dale_violations=int((J[:,E]<-1e-8).sum()+(J[:,I]>1e-8).sum()),extra_edges_01=int(((W==0)&(abs(J)>.1)).sum()),rmse=float(np.sqrt(np.mean((Y-X)**2))))
 traces[name]=Y;print(name,results[name],flush=True)
# Exhaustively challenge partial-factor and two winners, with root and stability verification.
J,b=models['Dale'];partial=[];labels=[]
for a,d,s in product(range(-1,6),range(-1,2),range(-1,2)):
 z=np.zeros(N)
 for k,v in enumerate([a,d,s]):
  if v>=0:z[[G[k][v],G[k][v]+10]]=.5
 partial.append(z);labels.append([a,d,s])
for name,(J,b) in [('Teacher',(W,b0)),('Dale',models['Dale'])]:
 rr,info=roots_for(J,b,np.array(partial));ok=(info[:,0]<1e-8)&(info[:,1]<0)&(info[:,2]>0);uniq=len(np.unique(rr[ok].round(5),axis=0));results[name]['partial_stable_unique']=uniq;print(name,'all partial roots',uniq,flush=True)
# Phase-specific no stimulus: truncate after 1, 2, 3 events, then autonomous delay.
for name,(J,b) in [('Teacher',(W,b0)),('Dale',models['Dale'])]:
 vals=[]
 for k in [1,2,3]:
  _,uk,ik,sk,ek=inputs(events=k,delay=100);y=simulate(J,B,uk,b)[:,-1]; vals.append([int(good(y,ik,k).sum()),int(sum(np.any(y[:,np.concatenate(G[k:])]>.08,axis=1))) if k<3 else 0])
 results[name]['prefix']=vals
# Real decompression output: no stage channels or rule labels, direct summed position activity.
# Execute only the original notebook's exact definition cells; avoid re-running unrelated experiments.
nb=json.load(open(OUT/'source'/'R4_EI_integrated_rerun.ipynb'));ctx={}
for i in [2,4,6,9]:exec(''.join(nb['cells'][i]['source']),ctx)
old=np.load(OUT/'source'/'decompression_weights.npz');A=old['A_C'];td,xd=ctx['simulate'](A[:,:136],A[:,136],end=160,dt=.4);raw=xd[:,:,:66].reshape(24,len(td),11,6).sum(2)
J,b=models['Dale'];raw_records=[]
for stretch,gain in product([1,2,4,8],[1.5,2.,2.5,3.]):
 # time stretch is a disclosed input transformation, not online timing control.
 tc=np.arange(0,td[-1]*stretch+.4,.4);ux=np.array([[np.interp(tc/stretch,td,r[:,i]) for i in range(6)] for r in raw]).transpose(0,2,1)*gain
 zz=simulate(J,B,ux,b,dt=.4,save=False);score=int(good(zz,np.arange(24)).sum());raw_records.append([stretch,gain,score])
print('raw',raw_records,flush=True)
results['raw_direct']=raw_records
# Test event-coded neural input by identifying peaks on shared 6 channels; no labels or stage-specific readout.
# Causal event extraction: winner changes and exceeds threshold, with refractory/debounce; report exact decoded sequence separately.
raw_arg=raw.argmax(2);raw_peak=raw.max(2); ev=[]
for a in range(24):
 lst=[]; last=-1
 for j in range(len(td)):
  if raw_peak[a,j]>.30 and raw_arg[a,j]!=last:
   last=int(raw_arg[a,j]);lst.append(last)
 ev.append(lst)
results['raw_winner_sequences']=ev;results['raw_winner_exact']=int(sum(v==list(q) for v,q in zip(ev,SEQ)));print('winner exact',results['raw_winner_exact'],ev[:4],flush=True)
# Plots from actual data
fig,ax=plt.subplots(3,1,figsize=(9,8),sharex=True,layout='constrained');j=int(np.flatnonzero(np.all(CONDS==[2,1,2],axis=1))[0]);ax[0].imshow(u[j].T,aspect='auto',extent=[t[0],t[-1],5.5,-.5],cmap='Greys');ax[0].set_ylabel('Input position');
for k,g in enumerate(G):
 for q in g:ax[1].plot(t,traces['Dale'][j,:,q],label=f'{["L","D","S"][k]}{q-g[0]}')
ax[1].set_ylabel('Memory E rate');ax[1].legend(ncol=5,fontsize=8);ax[2].imshow(traces['Dale'][j,:,20:].T,aspect='auto',extent=[t[0],t[-1],35.5,-.5],cmap='viridis');ax[2].set(ylabel='Relation detectors',xlabel='Model time');fig.savefig(OUT/'compression_dynamics.png',dpi=180);plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(10,4),layout='constrained');
for name in results.keys():
 if name in test_models:axs[0].plot(np.array(basin_strength)*100,np.array(results[name]['basin'])/480*100,'o-',label=name)
axs[0].set(xlabel='Mixed perturbation (%)',ylabel='Correct recovery (%)',ylim=(-2,102));axs[0].legend(fontsize=8);J,b=models['Dale'];im=axs[1].imshow(J,cmap='RdBu_r',vmin=-28,vmax=28);fig.colorbar(im,ax=axs[1]);axs[1].set(title='Dale student recurrent matrix',xlabel='Presynaptic unit',ylabel='Postsynaptic unit');fig.savefig(OUT/'compression_validation.png',dpi=180);plt.close(fig)
json.dump(results,open(OUT/'results.json','w'),indent=2);np.savez(OUT/'students.npz',W=W,B=B,theta=TH,tau=TAU,gain=GAIN,roots=roots,**{k+'_'+n:x for k,(j,b) in models.items() for n,x in [('J',j),('b',b)]})
