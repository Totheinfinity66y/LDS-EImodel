import os
for key in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[key]='1'
from pathlib import Path
import numpy as np,hashlib,json,itertools,csv
from scipy.special import expit
from scipy.optimize import root
from scipy.spatial.distance import pdist
home=Path(__file__).resolve().parents[2]/'06_stage3_e3_e5_fusion'
def load(p,sha):
 f=home/p
 assert hashlib.sha256(f.read_bytes()).hexdigest()==sha
 return dict(np.load(f,allow_pickle=False))
c=load('compression/students.npz','499382708e765a04f4ba2154f1b4eb3afb7e94c6c105613ac3ff054354280873')
d=load('E3/final128_tied.npz','c17eea0538f5d3d2d3c3d827edfcac5c8ced5ac8af156cb03d9dbb9b3239bf0b')
g=load('E3/shared128_gate.npz','895b72d22404cf6f087b802fa9142eb0dbb854787fcca9f46f2a9a0d0159ab7f')
w=load('E3/final128_tied_weights.npz','863182d4ac91f063c03cdfdc78be8a39d16bbaa3524d78c64186d0c17231c362')['w']
l,v,s=np.array(list(itertools.product(range(6),[-1,1],[1,2]))).T
seq=np.stack([l,l+v,l+v*(1+s),l+v*(2+s)],1)%6
def inputs(dt=.2,jitter=False):
 r=np.random.default_rng(9802);ids=np.tile(np.arange(24),10 if jitter else 1); n=len(ids)
 lens=r.integers(12,23,(n,4)) if jitter else np.full((n,4),18)
 gaps=r.integers(3,14,(n,4)) if jitter else np.full((n,4),8)
 starts=np.c_[np.zeros(n,int),np.cumsum(lens[:,:3]+gaps[:,:3],1)]
 ends=starts+lens
 t=np.arange(0,ends.max(),dt);u=np.zeros((n,len(t),6))
 for i in range(n):
  for j in range(4):u[i,(t>=starts[i,j])&(t<ends[i,j]),seq[ids[i],j]]=r.uniform(.85,1.15) if jitter else 1
 if jitter:u+=.025*r.random(u.shape)*(t[None,:,None]<ends[:,-1,None,None])
 return u.transpose(1,0,2).copy(),ids
def step(m,x,u,go,dt):
 f=m.field
 k=f(x,u,go);b=f(x+dt*.5*k,u,go);a=f(x+dt*.5*b,u,go);e=f(x+dt*a,u,go)
 return x+dt/6*(k+2*b+2*a+e)
def encode(m,dt=.2,jitter=False):
 inp,ids=inputs(dt,jitter)
 x=np.zeros((len(ids),m.n))
 for u in inp:x=step(m,x,u,False,dt)
 return x,ids
def delay(m,x,T,dt=.2):
 quiet=np.ones(len(x),bool)
 for i in range(round(T/dt)):
  quiet&=m.read(x).argmax(1)==6
  x=step(m,x,None,False,dt)
 return x,quiet
def recall(m,x,dt=.2):
 Z=[m.read(x)]
 for i in range(round(120/dt)):
  x=step(m,x,None,i*dt<16,dt)
  Z.append(m.read(x))
 return np.array(Z)
def events(z,ids):
 out=[];times=[]
 for a,i in zip(z.argmax(2).T,ids):
  j=np.where((a!=6)&(a!=np.r_[6,a[:-1]]))[0]
  out.append(np.array_equal(a[j],seq[i]));times.append(j)
 return np.array(out),times
def memory(x,ids):
 ok=np.ones(len(x),bool)
 for y,lab in zip([x[:,:6],x[:,6:8],x[:,8:10]],[l,(v+1)//2,s-1]):
  ok&=(np.argmax(y,1)==lab[ids])&(y.max(1)>.32)&(np.sort(y,axis=1)[:,-2]<.08)
 return ok
class E5:
 def __init__(self,t=0,drop=()):
  self.ix=i=np.setdiff1d(np.arange(128),np.array(drop,int));self.n=len(i)
  self.ga,self.ta,self.th,self.rho=[np.r_[p,d[k]][i] for k,p in zip(['gain','tau','theta','rho'],[c['gain'],c['tau'],c['theta'],np.ones(56)])]
  J=np.block([[c['Dale_J'],np.zeros((56,72))],[g['scale']*g['G'],d['W']]])
  B=np.zeros_like(J);B[56:,:56]=d['cross']
  self.b=np.r_[c['Dale_b'],d['bias']][i].copy()
  self.A=J[np.ix_(i,i)].T.copy();self.G=B[np.ix_(i,i)].T.copy()
  self.U=np.c_[c['B'].T,np.zeros((6,72))][:,i].copy()
  for a in [self.b,self.A,self.G,self.U]:a[abs(a)<t]=0
  self.on=self.A+self.G
  self.O=np.vstack([np.zeros((56,7)),d['coef'].T])[i];self.mask=np.array([np.count_nonzero(x) for x in (self.A,self.G,self.U,self.b)])
  self.p=int(self.mask.sum()+17)
 def field(self,x,u,go):
  h=x@(self.on if go else self.A)+self.b
  if u is not None:h+=u@self.U
  return (-x+(1-self.rho*x)*expit(self.ga*(h-self.th)))/self.ta
 def read(self,x):return x@self.O+d['inter']
 def mem(self,x):return x[:,:10]
def quick(m,dt=.5):
 x,ids=encode(m,dt);x,q=delay(m,x,40,dt);z=recall(m,x,dt)
 return [int(memory(m.mem(x),ids).sum()),int(q.sum()),int(events(z,ids)[0].sum()),int(events(z[::round(2/dt)],ids)[0].sum())]
