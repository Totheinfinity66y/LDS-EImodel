from run import *
# Candidate: remove four D rule states, replace their outgoing currents with C's retained D/S memory cells.
# Direct feedback from D to C is NOT introduced; this candidate may fail original transient gate retirement mechanism.
p=np.load(P/'best.npz');base=tuple(p[k] for k in ['inv','rep','W','cross','bias','tau','gain','theta','rho']);inv,rep,W,B,b,ta,ga,th,rho=base
q=np.flatnonzero(np.isin(rep,np.arange(132,136)));keep=np.flatnonzero(~np.isin(np.arange(len(rep)),q));rep2=rep[keep];inv2=np.array([np.flatnonzero(rep2==rep[j])[0] if rep[j] in rep2 else -1 for j in inv]);W2=W[np.ix_(keep,keep)];B2=B[keep].copy();G=np.zeros_like(B2);G[:,6:10]=W[np.ix_(keep,q)];m=(inv2,rep2,W2,B2,b[keep],ta[keep],ga[keep],th[keep],rho[keep]);
def simulate_shared(scale,seed=1,rep=1,jit=False,noise=0,delay=40,ind=False,end=48,lesion=None,pert=False,swap=None):
 inv,ix,W,B,b,ta,ga,th,rho=m;dt=.2
 def f(x,h):return (-x+(1-rho*x)*expit(ga*(h-th)))/ta
 tc,u,ids,_,_=inputs(seed,repeat=rep,jitter=jit,noise=noise,delay=delay,dt=dt);z=np.zeros((len(ids),56));d=np.zeros((len(ids),len(ix)));pre=0
 if ind:
  # Set C memory from external LDS cue (only known direct-task input); no P sequence.
  v=np.zeros_like(z);v[np.arange(len(ids)),TARGET[ids,0]]=11;v[np.arange(len(ids)),6+TARGET[ids,1]]=11;v[np.arange(len(ids)),8+TARGET[ids,2]]=11
  for k in range(80):
   x=rk(np.c_[z,d],lambda a:np.c_[field(a[:,:56],a[:,:56]@wc.T+biasc+v),f(a[:,56:],a[:,56:]@W.T+b+a[:,:56]@G.T*scale)],dt);z,d=x[:,:56],x[:,56:]
 else:
  for k in range(len(tc)-1):
   v=u[:,k]@bc.T;x=rk(np.c_[z,d],lambda a:np.c_[field(a[:,:56],a[:,:56]@wc.T+biasc+v),f(a[:,56:],a[:,56:]@W.T+b+a[:,:56]@G.T*scale)],dt);z,d=x[:,:56],x[:,56:];pre=max(pre,float(d[:,np.flatnonzero(ix<66)].max()))
 ok=int(good(z,ids).sum())
 if pert:
  rng=np.random.default_rng(seed);a=np.tile([.1,.15,.2,.25],len(z)//4+1)[:len(z),None];z=(1-a)*z+a*z[rng.permutation(len(z))]
 t=np.arange(0,end+dt/2,dt);X=np.empty((len(ids),len(t),len(ix)));X[:,0]=d
 for k,tt in enumerate(t[:-1]):
  def ff(a):
   c=a[:,:56];dd=a[:,56:];eff=c.copy()
   if lesion is not None:eff[:,lesion]=0
   if swap is not None:
    a0,a1=swap;eff[:,[a0,a1]]=eff[:,[a1,a0]]
   return np.c_[field(c,c@wc.T+biasc),f(dd,dd@W.T+b+eff@G.T*scale+(eff@B.T if tt<16 else 0.))]
  x=rk(np.c_[z,d],ff,dt);z,d=x[:,:56],x[:,56:];X[:,k+1]=d
 return t,X,ids,ok,int(good(z,ids).sum()),pre
if __name__=='__main__':
 out={};best=None
 for sc in [.45,.6,.75,.9,1.,1.1,1.2]:
  t,X,ids,c,c2,pre=simulate_shared(sc);y,e=staged(t,X,m);a=(y==SEQ[ids]);n=int(a.all(1).sum());out[str(sc)]={'staged':n,'position':a.sum(0).tolist(),'pre_max':pre,'comp':c,'after':c2};print(sc,out[str(sc)],flush=True)
  if n==24 and pre<.2 and best is None:best=sc
 json.dump(out,open(P/'shared_scan.json','w'),indent=2)
 if best is not None:
  print('selected',best,flush=True)
  t,A,ids,_,_,_=simulate_shared(best,6001,3,True,.025,12,end=40);y,e=staged(t,A,m);valid=(y==SEQ[ids]).all(1);Y=np.full(A.shape[:2],6);t,V,iv,_,_,_=simulate_shared(best,6002,1,True,.025,18,end=40);bb=None
  for shift,width,C in [(2,10,100),(3,10,1000),(4,14,1000),(1,8,1000)]:
   Y[:]=6
   for i in np.flatnonzero(valid):
    for k,ee in enumerate(e[i]):
     st=ee+shift;en=min(st+width,e[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,st:en]=y[i,k]
   mod=LogisticRegression(C=C,max_iter=350,class_weight='balanced',random_state=42).fit(A[valid].reshape(-1,A.shape[-1]),Y[valid].ravel());s=score(t,V,iv,m,mod.coef_,mod.intercept_);ss=(s['exact'],s['timing'],s['early']);print('validation',ss,flush=True)
   if bb is None or ss>bb[0]:bb=(ss,mod.coef_,mod.intercept_)
   if ss==(24,24,24):break
  results={'scale':best,'val':bb[0],'tests':{}}
  for name,seed,rep,jit,noise,delay,ind in [('standard',6011,1,False,0,40,False),('jitter',6012,4,True,.025,100,False),('long',6013,1,False,0,400,False),('ind',6014,1,False,0,40,True)]:
   t,X,ids,c,c2,pre=simulate_shared(best,seed,rep,jit,noise,delay,ind,end=120);s=score(t,X,ids,m,*bb[1:]);s.update(comp=c,comp_after=c2,pre=pre);results['tests'][name]=s;print(name,s,flush=True)
  save(m,bb,'shared128');np.savez(P/'shared128_gate.npz',G=G,scale=best);json.dump(results,open(P/'shared_results.json','w'),indent=2)
