from core import *
from scipy.optimize import minimize
from scipy.special import logsumexp
gray=np.array([[1,0,0],[1,1,0],[0,1,0],[0,1,1],[0,0,1],[1,0,1]],float)
def spatial(y):
 if y.shape[-1]==6:return y
 a,b,c=y[...,0],y[...,1],y[...,2]
 return np.stack([a*(a-b-c)**2,a*b*(a+b)/2,b*(b-a-c)**2,b*c*(b+c)/2,c*(c-a-b)**2,a*c*(a+c)/2],-1)
def shift(z,k):return np.concatenate([z[...,-k:],z[...,:-k]],axis=-1)
def teacher_project(X):
 z=X[...,56:104].reshape(*X.shape[:-1],8,6)
 return np.stack([z[...,0,:],z[...,1:3,:].sum(-2),z[...,3:7,:].sum(-2),z[...,7,:]],-2)
def fitlog(a,q,ridge):
 a=a.reshape(-1,a.shape[-1]);q=q.ravel()
 def f(w):
  z=a@w
  return (np.logaddexp(0,z)-q*z).sum()+ridge*w@w/2,a.T@(expit(z)-q)+ridge*w
 return minimize(f,np.zeros(a.shape[-1]),jac=True,method='BFGS').x
class Student:
 def __init__(self,h=6,k=6,dm=2,sm=2):
  self.h=h;self.k=k;self.dm=dm;self.sm=sm
  self.M=np.eye(6) if h==6 else gray
  self.P=np.eye(6) if k==6 else gray
  self.r=h+dm+sm;self.n=self.r+4*k
  self.tau=np.r_[np.ones(self.r)*5,np.repeat([10.5]*4,k)]
  self.rho=np.r_[np.ones(self.r),np.repeat(d['rho'][[0,6,18,42]],k)]
  self.scale=1+self.rho
  self.W=np.zeros((4,5));self.A=np.zeros((3,4));self.O=np.r_[np.ones(4),np.zeros(4),.50]
 def mem(self,x):
  y=x[:,:self.r]*2
  L=spatial(y[:,:self.h]);D=y[:,self.h:-self.sm]
  if self.dm==1:D=np.c_[1-D,D]
  S=y[:,-self.sm:]
  if self.sm==1:S=np.c_[S,1-S]
  return .5*np.concatenate([L,D,S],1)
 def mfeat(self,y,u):
  a=y[:,:self.h];b=y[:,self.h:-self.sm];c=y[:,-self.sm:]
  if u is None:u=np.zeros((len(y),6))
  L=spatial(a)
  def detect(k):return (shift(L,k)*u).sum(1)
  dl=np.stack([detect(-1),detect(1)],1)[:,2-self.dm:]
  ds=np.stack([detect(-2)+detect(2),detect(3)],1)
  if self.sm==1:ds=((1-b[:,-1])*detect(-2)+b[:,-1]*detect(2))[:,None]
  # Dendritic sensory terms, lateral competition and recurrent excitation.
  ans=[]
  for i,(z,U) in enumerate([(a,u@self.M),(b,dl),(c,ds)]):
   other=z.sum(1,keepdims=True)-z
   if i==0 and self.h==3:
    U=U*np.prod(1-a,1,keepdims=True)
    other=other*0
   ans.append(np.stack([np.ones_like(z),z,U,other],-1))
  return ans
 def features(self,x,go):
  R=x[:,self.r:].reshape(-1,4,self.k)
  Y=R*self.sc
  L=self.mem(x)*2;D=L[:,6:8];S=L[:,8:]
  Q=spatial(Y)
  minus=shift(Q[:,:3],-1);plus=shift(Q[:,:3],1)
  wave=minus*D[:,0,None,None]+plus*D[:,1,None,None]
  wave[:,1]=wave[:,1]*S[:,0,None]+(shift(minus[:,1],-1)*D[:,0,None]+shift(plus[:,1],1)*D[:,1,None])*S[:,1,None]
  H=np.empty_like(Y);H[:,0]=L[:,:6]@self.P if go else 0;H[:,1:]=wave@self.P
  nxt=np.zeros_like(Y);nxt[:,:3]=Q[:,1:].sum(2,keepdims=True)
  end=np.broadcast_to(Q[:,3:].sum(2,keepdims=True),Y.shape)
  return np.stack([np.ones_like(Y),Y,H,nxt,end],-1)
 def prep(self):
  self.sc=self.scale[self.r:].reshape(4,self.k)
 def field(self,x,u,go):
  y=x[:,:self.r]*2
  if u is not None:
   a=np.concatenate([v@w for v,w in zip(self.mfeat(y,u),self.A)],1)
  else:
   a=np.empty_like(y)
   for w,z,j in zip(self.A,[y[:,:self.h],y[:,self.h:-self.sm],y[:,-self.sm:]],[0,self.h,self.r-self.sm]):
    a[:,j:j+z.shape[1]]=w[0]+z*w[1]+(z.sum(1,keepdims=True)-z)*w[3]
  b=np.einsum('nski,si->nsk',self.features(x,go),self.W)
  return (-x+(1-self.rho*x)*expit(np.concatenate([a,b.reshape(len(x),-1)],1)))/self.tau
 def motor(self,x):return spatial(x[...,self.r:].reshape(*x.shape[:-1],4,self.k)*self.sc)
 def read(self,x):
  z=self.motor(x)
  return np.c_[np.einsum('isk,s->ik',z,self.O[:4]),z.sum(2)@self.O[4:8]+self.O[8]]
 def fit(self,X,reg=.02):
  self.prep()
  L=X[:,:,:6]@self.M
  M=np.concatenate([L,X[:,:,8-self.dm:8+self.sm]],2)
  T=teacher_project(X)@self.P
  Z=np.concatenate([M,T.reshape(len(X),24,-1)],2)
  # Regularized moment matching with projected finite differences.
  # Teacher currents are neither thresholded nor fed back at inference.
  def target(y,ta,rho):
   q=(y+ta*np.gradient(y,.2,axis=0))/(1-rho*y)
   return q
  u=inputs()[0];u=np.pad(u,((0,len(X)-len(u)),(0,0),(0,0)))
  Q=target(M,5,1).reshape(-1,self.r)
  for i,(a,q) in enumerate(zip(self.mfeat(2*M.reshape(-1,self.r),u.reshape(-1,6)),[Q[:,:self.h],Q[:,self.h:-self.sm],Q[:,-self.sm:]])):
   self.A[i]=fitlog(a,q,reg)
  self.A[abs(self.A)<1e-8]=0
  a=self.features(Z[680:].reshape(-1,self.n),False)
  a[:80*24,0,:,2]=(M[680:760,:,:self.h]*2).reshape(-1,self.h) if self.k==self.h else self.mem(Z[680:760].reshape(-1,self.n))[:,:6]*2@self.P
  q=target(T,10.5,self.sc-1)[680:].reshape(-1,4,self.k)
  for j in range(4):self.W[j]=fitlog(a[:,j],q[:,j],reg)
  return self
def goX(m,x,dt=.2):
 X=[x]
 for i in range(round(120/dt)):
  x=step(m,x,None,i*dt<16,dt);X.append(x)
 return np.array(X)
def readfit(m,X,T,ridge=.001):
 z=m.motor(X).reshape(-1,4,6)
 Y=E5().read(T[680:].reshape(-1,128)).argmax(1)
 if isinstance(m,Transient):
  # Compress sustained final teacher output into a finite event of one teacher replay span.
  V=Y.reshape(len(X),-1)
  for i,a in enumerate(V.T):
   j=np.flatnonzero((a!=6)&(a!=np.r_[6,a[:-1]]))
   assert len(j)==4
   V[2*j[-1]-j[0]:,i]=6
 b=np.zeros((len(z),7,9));b[:,:6,:4]=z.transpose(0,2,1);b[:,6,4:8]=z.sum(2);b[:,6,8]=1
 def f(w):
  a=b@w;lp=a-logsumexp(a,1)[:,None];q=np.exp(lp);q[np.arange(len(Y)),Y]-=1
  return -lp[np.arange(len(Y)),Y].sum()+.5*ridge*w@w,np.einsum('nki,nk->i',b,q)+ridge*w
 m.O=minimize(f,np.zeros(9),jac=True,method='BFGS').x

class Regulated(Student):
 """Local inhibition of triple coactivation; rule feedback requires a position."""
 def mfeat(self,y,u):
  ff=super().mfeat(y,u)
  a,b,c=y[:,:3].T
  ff[0][:,:,1]-=(a*b*c)[:,None]
  for f in ff[1:]:f[:,:,1]*=(a+b+c-a*b-a*c-b*c)[:,None]
  return ff
 def field(self,x,u,go):
  if u is not None:return super().field(x,u,go)
  y=2*x[:,:5];a,b,c=y[:,:3].T
  z=y.copy();z[:,:3]-=(a*b*c)[:,None]
  z[:,3:]*=(a+b+c-a*b-a*c-b*c)[:,None]
  h=np.empty_like(x)
  h[:,:3]=self.A[0,0]+self.A[0,1]*z[:,:3]
  h[:,3:5]=self.A[1:,0]+self.A[1:,1]*z[:,3:]
  h[:,5:]=np.einsum('nski,si->nsk',self.features(x,go),self.W).reshape(len(x),-1)
  return (-x+(1-self.rho*x)*expit(h))/self.tau

class Transient(Regulated):
 """Synapse facilitated locally by incoming propagated activity."""
 def __init__(self,*args,eps=.001):
  super().__init__(*args);self.eps=eps
 def features(self,x,go):
  a=super().features(x,go);h=a[:,:, :,2]
  a[:,:,:,1]*=h/(self.eps+h)
  return a
