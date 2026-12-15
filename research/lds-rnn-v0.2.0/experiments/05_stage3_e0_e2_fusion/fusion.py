import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import sys,contextlib,io,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'compression'))
from train import *
from sklearn.linear_model import LogisticRegression
from scipy.linalg import block_diag
ctx={};nb=json.load(open(OUT/'source/R4_EI_integrated_rerun.ipynb'))
with contextlib.redirect_stdout(io.StringIO()):
 for i in [2,4,6,9]:exec(''.join(nb['cells'][i]['source']),ctx)
p=np.load(OUT/'students.npz');wc,bc,biasc=[p[k] for k in ['Dale_J','B','Dale_b']];d=np.load(OUT/'source/decompression_weights.npz')['A_C'];wd,bd=d[:,:136],d[:,136]
W0=block_diag(wc,wd);bias=np.r_[biasc,bd];ta=np.r_[TAU,ctx['tau']];ga=np.r_[GAIN,ctx['gain']];th=np.r_[TH,ctx['theta']];rho=np.r_[np.ones(56),ctx['rho']]
J0=np.zeros((136,56));J0[np.r_[0:6,132:136],np.arange(10)]=22

def rhs(x,h):return (-x+(1-rho*x)*expit(ga*(h-th)))/ta

def rk(x,f,dt):return ctx['rk'](x,f,dt)

def comp(seed,repeat=1,jit=False,noise=0.,delay=40):
 t,u,ids,_,_=inputs(seed,repeat=repeat,jitter=jit,noise=noise,delay=delay);X=simulate(wc,bc,u,biasc);return X[:,-1],ids

def joint(z,dt=.4,duration=16,end=120,interface=J0,wd1=wd,live=True):
 t=np.arange(0,end+dt/2,dt);x=np.c_[z,np.zeros((len(z),136))];X=np.empty((len(z),len(t),192));X[:,0]=x
 for k,tt in enumerate(t[:-1]):
  q=tt<duration
  def f(a):
   hc=a[:,:56]@wc.T+biasc;hd=a[:,56:]@wd1.T+bd
   if q:hd=hd+(a[:,:56] if live else z)@interface.T
   return rhs(a,np.c_[hc,hd])
  x=rk(x,f,dt);X[:,k+1]=x
 return t,X

def evaluate(t,X,ids,readout=None):
 y,ev=ctx['decode'](X);out={'n':len(ids),'original_decode':int((y==SEQ[ids]).all(1).sum()),'position':int((y==SEQ[ids]).sum()),'event_times_median':np.median(t[ev],0).tolist()}
 if readout is not None:
  pred=readout(X).argmax(-1);seq=[];times=[]
  for p in pred:
   es=[];tt=[];last=6
   for k,j in enumerate(p):
    if j!=6 and j!=last:es.append(int(j));tt.append(float(t[k]))
    last=j
   seq.append(es);times.append(tt)
  out['shared_exact']=sum(a==list(b) for a,b in zip(seq,SEQ[ids]));out['shared_sequences']=seq;out['shared_times']=times
  causal=[]
  for i,ts in enumerate(times):
   causal.append(len(ts)==4 and all(ts[k]>=t[ev[i,k]]-1e-7 and (k==3 or ts[k]<t[ev[i,k+1]]-1e-7) for k in range(4)))
  out['causal_time_exact']=sum(a and b==list(c) for a,b,c in zip(causal,seq,SEQ[ids]))
 return out

def short(m):return {k:v for k,v in m.items() if k not in ['shared_sequences','shared_times']}
if __name__=='__main__':
 z,ids=comp(902);t,ref=joint(z,live=False);t,X=joint(z);e0={'compression':int(good(z,ids).sum()),'sample_hold':evaluate(t,ref[:,:,56:],ids),'block':evaluate(t,X[:,:,56:],ids),'max_diff':float(np.max(abs(X[:,:,56:]-ref[:,:,56:])))};print('E0',e0,flush=True)
 np.savez(HERE/'E0.npz',W0=W0,bias=bias,tau=ta,gain=ga,theta=th,rho=rho,interface=J0)
 ztr,itr=comp(715,4,True,.025,12);t,A=joint(ztr,end=48);A=A[:,:,56:];p,ev=ctx['decode'](A);print('train E1',np.sum((p==SEQ[itr]).all(1)),len(itr),np.min(ev,0),np.max(ev,0),flush=True)
 zva,iva=comp(716,2,True,.025,18);t,V=joint(zva,end=48);V=V[:,:,56:]
 np.savez(HERE/'train_val.npz',A=A,V=V,p=p,ev=ev,itr=itr,iva=iva,t=t)
 json.dump(e0,open(HERE/'e0.json','w'),indent=2)
