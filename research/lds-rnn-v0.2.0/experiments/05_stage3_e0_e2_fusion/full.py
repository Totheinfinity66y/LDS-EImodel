from fusion import *
# Common RK4 grid; full trial evolves continuously from all-zero initial state.
def full(seed,rep=1,jit=False,noise=0.,delay=40,dt=.2,interface=J0,duration=16,end=120,readout=None,return_trace=False):
 tc,u,ids,_,_=inputs(seed,repeat=rep,jitter=jit,noise=noise,delay=delay,dt=dt)
 T=len(tc);x=np.zeros((len(ids),192));pre=np.zeros((len(ids),136));premax=0.
 for k in range(T-1):
  v=u[:,k]@bc.T
  def f(a):return rhs(a,np.c_[a[:,:56]@wc.T+biasc+v,a[:,56:]@wd.T+bd])
  x=rk(x,f,dt);premax=max(premax,float(x[:,56:].max()))
 pre=x[:,56:].copy();z=x[:,:56].copy(); t=np.arange(0,end+dt/2,dt);X=np.empty((len(ids),len(t),192));X[:,0]=x
 for k,tt in enumerate(t[:-1]):
  def f(a):
   hc=a[:,:56]@wc.T+biasc;hd=a[:,56:]@wd.T+bd
   if tt<duration:hd=hd+a[:,:56]@interface.T
   return rhs(a,np.c_[hc,hd])
  x=rk(x,f,dt);X[:,k+1]=x
 if return_trace:return t,X,ids
 m=evaluate(t,X[:,:,56:],ids,readout);m['compression']=int(good(z,ids).sum());m['compression_after_retrieval']=int(good(x[:,:56],ids).sum());m['pre_max']=premax;m['pre_readout_nonblank']=int(np.sum(readout(pre[:,None,:]).argmax(-1)!=6)) if readout is not None else None
 return m
if __name__=='__main__':
 p=np.load(HERE/'E1_refined_readout.npz');read=lambda x:x@p['coef'].T+p['intercept']
 # Learn 10 positive diagonal interface gains against the teacher's original 11-unit cue currents. Fit from train states only.
 z,ids=comp(715,4,True,.025,12);target=np.zeros((len(ids),10));target[np.arange(len(ids)),TARGET[ids,0]]=11;target[np.arange(len(ids)),6+TARGET[ids,1]]=11;target[np.arange(len(ids)),8+TARGET[ids,2]]=11
 gains=(z[:,:10]*target).sum(0)/(z[:,:10]**2).sum(0);interface=np.zeros_like(J0);interface[np.r_[0:6,132:136],np.arange(10)]=gains
 print('learned gains',gains,flush=True);np.savez(HERE/'E1_interface.npz',interface=interface,gains=gains)
 out={}
 for name,seed,rep,jit,noise,delay in [('standard',913,1,False,0,40),('jitter',914,10,True,.025,100),('long',915,1,False,0,400)]:
  z,ids=comp(seed,rep,jit,noise,delay);t,X=joint(z,interface=interface);m=evaluate(t,X[:,:,56:],ids,read);m['compression']=int(good(z,ids).sum());out[name]={'native_grid':m};print(name,'native',short(m),flush=True)
  # common .2 grid from beginning, no reset of decoder at retrieval
  m=full(seed,rep,jit,noise,delay,interface=interface,readout=read);out[name]['continuous']=m;print(name,'continuous',short(m),flush=True)
 json.dump(out,open(HERE/'full_results.json','w'),indent=2)
