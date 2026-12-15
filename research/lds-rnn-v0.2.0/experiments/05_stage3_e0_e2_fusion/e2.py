from full import *
from scipy.optimize import lsq_linear
interface=np.load(HERE/'E1_interface.npz')['interface'];q=np.load(HERE/'E1_continuous_readout.npz');read=lambda x:x@q['coef'].T+q['intercept']
t,X,ids=full(1801,interface=interface,end=42,return_trace=True)
rc,ic=roots_for(wc,biasc,X[:,0,:56]);rd,_,_,_=ctx['solve'](X[0,0,56:],wd,bd)
rng=np.random.default_rng(112);N=6000;i=rng.integers(24,size=N);j=rng.integers(24,size=N);k=rng.integers(0,len(t),size=N);qcue=t[k]<16
# Convex perturbations around the original states preserve physical bounds without clipping.
alpha=rng.choice([0.,0.,.05,.1,.2],size=N);beta=rng.choice([0.,0.,.03,.06],size=N)
cs=(1-alpha[:,None])*X[i,k,:56]+alpha[:,None]*rc[j];ds=(1-beta[:,None])*X[i,k,56:]+beta[:,None]*X[j,k,56:]
# Teacher current is evaluated at perturbed D state, but with intact memory cue.
true=ds@wd.T+bd+(X[i,k,:56]@interface.T)*qcue[:,None]
# Cue connections allowed from original C E/I memory pairs only. Preserve legacy decoder signs, including its existing exceptions.
rows=np.r_[0:6,132:136];cols=np.arange(20);sign=np.r_[np.ones(10),-np.ones(10)];weights=np.where(alpha==0,2.,1.)
new=wd.copy();cross=interface.copy();history=[]
for row in rows:
 idx=np.flatnonzero(abs(wd[row])>1e-9);base=np.r_[wd[row,idx],interface[row,cols]];feat=np.c_[ds[:,idx],cs[:,cols]*qcue[:,None]];y=true[:,row]-bd[row]
 # Regularization around original core (stronger), and previous cue mapping.
 penalty=np.r_[np.full(len(idx),500.),np.full(len(cols),10.)];aw=feat*weights[:,None]**.5;yw=y*weights**.5
 A=np.r_[aw,np.diag(penalty**.5)];b=np.r_[yw,penalty**.5*base]
 lo=np.r_[np.where(base[:len(idx)]>0,0.,-np.inf),np.where(sign>0,0.,-np.inf)];hi=np.r_[np.where(base[:len(idx)]>0,np.inf,0.),np.where(sign>0,np.inf,0.)]
 # Trust region on old recurrent edges: no more than 5% relative change.
 lo[:len(idx)]=np.maximum(lo[:len(idx)],base[:len(idx)]-.05*abs(base[:len(idx)]));hi[:len(idx)]=np.minimum(hi[:len(idx)],base[:len(idx)]+.05*abs(base[:len(idx)]))
 sol=lsq_linear(A,b,bounds=(lo,hi),tol=1e-10,max_iter=300);new[row,idx]=sol.x[:len(idx)];cross[row,cols]=sol.x[len(idx):];history.append({'row':int(row),'train_mse_before':float(np.mean((feat@base-y)**2)),'train_mse_after':float(np.mean((feat@sol.x-y)**2)),'success':bool(sol.success)})
print('fit',history,flush=True);print('core delta',np.max(abs(new-wd)),'cross delta',np.max(abs(cross-interface)),flush=True)
np.savez(HERE/'E2_candidate.npz',wd=new,interface=cross)
# Validate on actual noisy retrieval initial states, unseen pair / amplitude draws, before touching final normal test.
def perturb_eval(w,c,seed):
 rng=np.random.default_rng(seed);ids=np.repeat(np.arange(24),4);j=rng.integers(24,size=len(ids));a=np.tile([.1,.15,.2,.25],24);z=(1-a[:,None])*rc[ids]+a[:,None]*rc[j];dt=.2;t=np.arange(0,48.01,dt);x=np.c_[z,np.repeat(rd[None],len(ids),axis=0)];X=np.empty((len(ids),len(t),136));X[:,0]=x[:,56:]
 for k,tt in enumerate(t[:-1]):
  def f(a):return rhs(a,np.c_[a[:,:56]@wc.T+biasc,a[:,56:]@w.T+bd+(a[:,:56]@c.T if tt<16 else 0.)])
  x=rk(x,f,dt);X[:,k+1]=x[:,56:]
 m=evaluate(t,X,ids,read);m['compression_after']=int(good(x[:,:56],ids).sum());return short(m)
val={'E1':perturb_eval(wd,interface,1802),'E2':perturb_eval(new,cross,1802)};print('val perturb',val,flush=True)
# Full continuous candidate evaluation, independent seeds, fixed readout.
full.__globals__['wd']=new
out={'fit':history,'max_core_delta':float(np.max(abs(new-wd))),'max_cross_delta':float(np.max(abs(cross-interface))),'perturb_validation':val,'test':{}}
for name,seed,rep,jit,noise,delay in [('standard',1901,1,False,0,40),('jitter',1902,10,True,.025,100),('long',1903,1,False,0,400)]:
 m=full(seed,rep,jit,noise,delay,interface=cross,readout=read);out['test'][name]=m;print(name,short(m),flush=True)
out['perturb_test']={'E1':perturb_eval(wd,interface,1904),'E2':perturb_eval(new,cross,1904)};print('perturb test',out['perturb_test'],flush=True)
json.dump(out,open(HERE/'E2_results.json','w'),indent=2)
