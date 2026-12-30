"""Rate network as scalar operations. One set of trainable leaves, no dummy weights."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import numpy as np
from pathlib import Path
import sys,hashlib,json,math
ROOT=Path(__file__).resolve().parent
MINI=ROOT.parent/'WM_Mini_E5'
sys.path.insert(0,str(MINI))
from core import d,seq,E5,step
from trace import teacher
from student import Transient,gray
# Codes map to the backend. Costs count scalar arithmetic including adjoint accumulation.
OPS=['add','sub','mul','div','sigmoid']
def active(n):return [i for i in range(36) if not (n==8 and i in (23,26))]
def capacity(n):return len(active(n))+5*max(n-17,0)
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
class V:
 def __init__(self,g,i):self.g=g;self.i=i
 def __add__(self,y):return self.g.op(0,self,y)
 def __radd__(self,y):return self+y
 def __sub__(self,y):return self.g.op(1,self,y)
 def __rsub__(self,y):return self.g.op(1,y,self)
 def __mul__(self,y):return self.g.op(2,self,y)
 def __rmul__(self,y):return self*y
 def __truediv__(self,y):return self.g.op(3,self,y)
 def sig(self):return self.g.op(4,self,self)
def ring(y):
 a,b,c=y
 def one(x,u,v):
  z=x-u-v
  return x*z*z
 def two(x,u):return .5*x*u*(x+u)
 return [one(a,b,c),two(a,b),one(b,a,c),two(b,c),one(c,a,b),two(a,c)]
def turn(x,k):return x[-k:]+x[:-k]
def gray3(x):return [sum(x[j] for j in range(6) if gray[j,i]) for i in range(3)]
def plane(i):return [i*3+j for j in range(3)]
class Graph:
 def const(self,x):
  if isinstance(x,V):return x
  x=float(x)
  if x not in self.fixed:self.fixed[x]=self.new(x)
  return self.fixed[x]
 def new(self,x=0):
  self.c.append(float(x));return V(self,len(self.c)-1)
 def op(self,k,a,b):
  a,b=self.const(a),self.const(b)
  z=self.new();self.ins.append((k,a.i,b.i,z.i));return z
 def __init__(self,n,arm,seed=1,dense=False):
  assert n>=8 and arm in 'ABCDST' and (not dense or arm in 'AB')
  self.n=n;self.arm=arm;self.c=[];self.ins=[];self.fixed={}
  self.p=n*n+14*n+6 if dense else capacity(n)
  self.rng=np.random.default_rng(seed)
  x=[self.new() for _ in range(n)];u=[self.new() for _ in range(7)]
  w=[self.new() for _ in range(self.p)]
  self.inputs=n+7+self.p
  self.dense=dense
  if arm in 'AB':I,O=self.simple(x,u,w)
  else:I,O=self.bio(x,u,w,arm in 'ST')
  # Ordinary controls have no module-specific time constants.
  if arm in 'AB':ta=[7.5]*n;rho=[1.]*n
  else:
   model=Transient(3,3,1,1)
   ta=list(model.tau[:n])+[7.5]*max(n-17,0)
   rho=list(model.rho[:n])+[1.]*max(n-17,0)
  dx=[((1-r*xj)*a.sig()-xj)/float(t) for r,xj,a,t in zip(rho,x,I,ta)]
  self.out=np.array([v.i for v in dx+O],np.int32)
  self.c=np.array(self.c,float);self.ins=np.ascontiguousarray(self.ins,dtype=np.int32)
  self.count=np.bincount(self.ins[:,0],minlength=5)
  self.work=int(self.count@np.array([3,3,5,6,5])) # add/sub cost=1+2, mul=1+4, div=1+5, sigmoid=2+3 plus exp
  self.exp=int(self.count[-1])
  self.graph_sha=hashlib.sha256(self.c.tobytes()+self.ins.tobytes()+self.out.tobytes()).hexdigest()
 def simple(self,x,u,w):
  n=self.n;g=self.rng
  # Untied dense alternative or a signed, balanced weight-sharing map without spatial roles.
  q=(n*n,7*n,n,6*(n+1)) if self.dense else (self.p-24,7,3,14)
  sizes=(n*n,7*n,n,6*(n+1))
  pools=[];pos=0
  for count,k in zip(sizes,q):
   weights=w[pos:pos+k];pos+=k
   ids=np.arange(count)%k;g.shuffle(ids)
   signs=g.choice([-1.,1.],count)
   pools.append([weights[j] if self.dense else s*weights[j] for s,j in zip(signs,ids)])
  assert pos==len(w)
  rec,inp,bias,out=pools
  I=[sum(rec[i*n+j]*x[j] for j in range(n))/math.sqrt(n)+sum(inp[i*7+j]*u[j] for j in range(7))+bias[i] for i in range(n)]
  O=[sum(out[i*(n+1)+j]*x[j] for j in range(n))/math.sqrt(n)+out[i*(n+1)+n] for i in range(6)]+[self.const(0)]
  return I,O
 def bio(self,x,u,w,sham):
  n=self.n
  # Fixed non-dihedral permutation of sensory AND motor channels, preserving identity recall.
  perm=[0,2,5,1,4,3] if sham else list(range(6))
  raw=u;u=[raw[j] for j in perm]+[raw[6]]
  # Below 17, share only propagation states. Keep five independent memory states.
  # Keep the four phases distinct when possible, fold within a bank.
  if n<17:
   widths=[(n-5+j)//4 for j in (3,2,1,0)]
   mp=list(range(5));idx=5
   for k in widths:
    mp += [idx+j%k if k else 5+j%(n-5) for j in range(3)]
    idx+=k
  else:mp=list(range(17))
  self.mapping=mp
  z=[x[j] for j in mp]
  if n<17:
   # Heterogeneous gains prevent identical folded spatial channels.
   # Below 17 these are projected models, not equivalent native S17T.
   z[:5]=x[:5]
   for i in range(5,17):z[i]=z[i]*(.65+.35*((7*i)%13)/12)
   if n==8:w=w[:23]+[w[9]]+w[23:25]+[w[13]]+w[25:]
  a,b,c,D,S=[2*y for y in z[:5]]
  L=ring([a,b,c]);r=a*b*c;good=a+b+c-a*b-a*c-b*c
  mem=[a-r,b-r,c-r,D*good,S*good]
  def detect(k):return sum(p*q for p,q in zip(turn(L,k),u[:6]))
  unc=(1-a)*(1-b)*(1-c)
  sens=[s*unc for s in gray3(u)]+[detect(1),(1-D)*detect(-2)+D*detect(2)]
  I=[]
  for j in range(5):
   i=3*max(j-2,0);I.append(w[i]+mem[j]*w[i+1]+sens[j]*w[i+2])
  model=Transient(3,3,1,1);Y=[[z[5+j]*float(model.scale[5+j]) for j in plane(i)] for i in range(4)]
  Q=[ring(y) for y in Y]
  def mix(q,k):return [(1-D)*i+D*j for i,j in zip(turn(q,-k),turn(q,k))]
  H=[[v*u[6] for v in gray3(L)],gray3(mix(Q[0],1)),
     gray3([S*i+(1-S)*j for i,j in zip(mix(Q[1],1),mix(Q[1],2))]),gray3(mix(Q[2],1))]
  total=[sum(q) for q in Q]
  # A 9 independent, W 5+5+4+4 independent, O 9. No zero columns.
  for k,beg in enumerate((9,14,19,23)):
   for j,h in enumerate(H[k]):
    cur=w[beg]+w[beg+1]*(Y[k][j]*h/(.001+h))+w[beg+2]*h
    cur=cur+w[beg+3]*total[min(3,k+1)]
    if k<2:cur=cur+w[beg+4]*total[3]
    I.append(cur)
  O=[sum(w[27+k]*Q[k][j] for k in range(4)) for j in range(6)]
  blank=w[35]+sum(w[31+k]*total[k] for k in range(4))
  O=[O[perm.index(j)] for j in range(6)]+[blank]
  if n<17:I=[sum(I[l] for l in range(17) if mp[l]==j)/mp.count(j) for j in range(n)]
  # Additional active units: incoming sensory, self, core-to-unit, unit-to-core and unit-to-output.
  for j in range(17,n):
   a,b,c,d,e=w[36+5*(j-17):41+5*(j-17)]
   source,target,stim,read=self.rng.integers([17,17,7,6])
   I.append(a*raw[stim]+b*x[j]+c*x[source])
   I[target]=I[target]+d*x[j]/math.sqrt(1+(n-17)/17)
   O[read]=O[read]+e*x[j]/math.sqrt(1+(n-17)/6)
  return I,O
 def start(self,seed,gain):
  g=np.random.default_rng(seed+91000);p=g.normal(size=self.p)
  if self.arm in 'AB':
   b=self.n**2 if self.dense else self.p-24
   p[:b]*=gain;p[b:]*=1.5
  else:
   if self.n==8:p=np.insert(np.insert(p,23,0.),26,0.)
   # Generic sign/role initialization. No fitted E5 or student coefficients.
   p[:36]=.5*p[:36]
   for i in (0,3,6):
    p[i:i+3]+=np.array([-4.,gain*2,6.])
   for i in (9,14,19,23):
    p[i:i+4]+=np.array([-4.,.6*gain,7.,-5.])
   p[13]-=2;p[18]-=2
   p[27:31]+=3;p[35]+=1
   if gain>=8.:
    # Higher-threshold option defined after pilot01. No fitted arrays used.
    for i in (0,3,6):
     p[i:i+3]=.2*g.normal(size=3)+np.array([-gain,2.5*gain,1.55*gain])
    for i in (9,14,19,23):
     p[i:i+4]=.2*g.normal(size=4)+np.array([-gain,1.*gain,1.8*gain,-3*gain])
    p[13]=-gain/2+.2*g.normal();p[18]=-gain/2+.2*g.normal()
   p[36:]*=.45
   if self.n==8:p=np.delete(p,[23,26])
  return p
 def forward(self,x,u,p):
  # Pure NumPy reference implementation also used by the portable audit.
  val=list(x.T)+list(u.T)+list(p)+list(self.c[self.inputs:])
  for op,i,j,k in self.ins:
   a,b=val[i],val[j]
   if op==0:y=a+b
   elif op==1:y=a-b
   elif op==2:y=a*b
   elif op==3:y=a/b
   else:y=1/(1+np.exp(-a))
   val[k]=y
  y=np.array([np.broadcast_to(val[j],(len(x),)) for j in self.out]).T
  return y[:,:self.n],y[:,self.n:]
def pack(m):
 return np.r_[m.A[:,:3].ravel(),m.W[:2].ravel(),m.W[2,:3],m.W[2,3:].sum(),m.W[3,:3],m.W[3,4],m.O]
def anchor():
 z=np.load(MINI/'data/S17T.npz');m=Transient(*z['design']);m.prep();m.W=z['W'];m.O=z['O'];m.A=z['A']
 return m
def audit():
 rng=np.random.default_rng(719);m=anchor();g=Graph(17,'D');p=pack(m);err=[]
 for go in (0,1):
  x=rng.uniform(size=(24,17))/m.scale;u=rng.random((24,7));u[:,6]=go
  dx,y=g.forward(x,u,p)
  err.append(float(np.max(abs(m.field(x,u[:,:6],go)-dx))))
  err.append(float(np.max(abs(m.read(x)-y))))
 assert max(err)<1e-10
 return max(err)
if __name__=='__main__':
 print('anchor',audit())
 for n in (8,12,16,17,20,24,32,48,64,96,128):
  for a in 'AC':
   g=Graph(n,a);print(n,a,g.p,len(g.ins),g.work)
