from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'WM_ABCD_Scale'))
from train import *
from scipy.optimize import minimize
from core import events
class Ordinary(Graph):
 """Affine synapses with a permutation-equivariant parameter tying across input symbols."""
 def __init__(self,seed=1,times=(70.,2.5),rho=1.):
  self.n=17;self.p=36;self.arm='A';self.dense=False
  self.c=[];self.ins=[];self.fixed={};self.inputs=60
  a=[self.new() for i in range(6)];b=[self.new() for i in range(6)];z=[self.new() for i in range(5)]
  u=[self.new() for i in range(7)];w=[self.new() for i in range(36)]
  # Two six-dimensional populations and five additional scalar rates, no LDS operations.
  aa=sum(a)/6;bb=sum(b)/6
  def group(j,x,h):
   common=w[j+2]*aa+w[j+3]*bb+w[j+5]*u[6]+w[j+6]+sum(w[j+7+i]*z[i] for i in range(h))
   return [a[i]*w[j]+b[i]*w[j+1]+w[j+4]*u[i]+common for i in range(6)]
  pooled=w[31]*aa+w[32]*bb
  I=group(0,a,2)+group(9,b,5)+[pooled+w[21+i]*u[6]+w[26+i] for i in range(5)]
  O=[w[33]*a[i]+w[34]*b[i]+w[35] for i in range(6)]+[self.const(0)]
  self.times=times
  tau=[times[0]]*6+[times[1]]*6+[2.,4.,8.,16.,32.]
  dx=[((1-rho*x)*v.sig()-x)/t for v,x,t in zip(I,a+b+z,tau)]
  self.out=np.array([v.i for v in dx+O],np.int32)
  self.c=np.array(self.c,float);self.ins=np.ascontiguousarray(self.ins,dtype=np.int32)
  self.count=np.bincount(self.ins[:,0],minlength=5);self.exp=17
  self.graph_sha=hashlib.sha256(self.c.tobytes()+self.ins.tobytes()+self.out.tobytes()).hexdigest()
 def init(self,seed,kind=0):
  rng=np.random.default_rng(seed)
  p=rng.normal(size=36)
  if kind==0:return p*2
  p*=.35
  p[:7]+=np.array([3,0,0,0,10,0,-6])
  p[9:16]+=np.array([-25,1,0,0,0,4,-5])
  p[16:21]+=np.array([0,0,5,6,4])
  p[21:26]+=6;p[26:31]-=3
  p[33:]+=[42,12,-7]
  if kind==2:
   p[:7]+=[0,0,0,0,-2,0,1]
   p[9:16]+=[-25,1,0,0,0,0,0]
   p[33:]+=[22,0,-1]
  if kind==3:
   p[9:16]+=[55,-1,0,0,0,-9,7]
   p[33:]+=[-84,0,-1]
  return p
def scales(p):
 return np.r_[[3,2,1,1,2,2,2,2,2],[18,3,3,3,2,4,2],np.full(5,6.),np.full(5,3.),np.full(5,2.),[2,2,45,15,5]]
def data(d=40,split=True,one=False):
 U,t,y,mask=trial(d)
 if split:
  z=np.zeros(len(y));z[:t]=.15/t
  for j,a in enumerate((6,12,20,26)):
   ix=slice(t+a,t+a+(4 if j<3 else 20));z[ix]=.15/len(z[ix])
  ix=(y[:,0]==6)&(np.arange(len(y))>=t);z[ix]=.25/ix.sum()
  mask=z[:,None,None]/24
 if one:U=U[:,:,:1].copy();y=y[:,:1];mask=mask*24
 return U,t,y,mask
def quick(g,p,d=40,dt=1):
 U,t,y,mask=trial(d,dt)
 X,Z=run(g,p,U[:,:,:1].copy(),dt);a=Z[t:,:,0].argmax(1)
 ix=np.where((a!=6)&(a!=np.r_[6,a[:-1]]))[0]
 return [int((Z[round(96/dt):t,:,0].argmax(1)!=6).sum()),a[ix].tolist(),(ix*dt).tolist()]
