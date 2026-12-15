import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd,json
from scipy.special import expit
from scipy.optimize import root,lsq_linear
from scipy.linalg import eigvals
from itertools import product
from pathlib import Path
OUT=Path(__file__).resolve().parent
CONDS=np.array(list(product(range(6),[-1,1],[1,2])))
SEQ=np.array([[l,(l+d)%6,(l+d+d*s)%6,(l+2*d+d*s)%6] for l,d,s in CONDS]);TARGET=np.c_[CONDS[:,0],(CONDS[:,1]+1)//2,CONDS[:,2]-1]
G=[np.arange(6),np.arange(6,8),np.arange(8,10)];N=56;GAIN=np.ones(N)*3;TAU=np.r_[np.full(10,5.),np.full(10,2.5),np.full(36,1.5)];TH=np.r_[np.full(10,4.),np.full(10,2.),np.full(12,7.5),np.full(24,12.5)];I=np.arange(10,20);E=np.r_[0:10,20:N];DT=.5

def build(selfw,lat,write,sens):
 W=np.zeros((N,N));B=np.zeros((N,6))
 for g in G:
  W[np.ix_(g,g)]=selfw*np.eye(len(g));W[np.ix_(g,g+10)]=-lat*(1-np.eye(len(g)))-2*np.eye(len(g));W[g+10,g]=12
 B[:6]=sens*np.eye(6)
 for k,(l,d) in enumerate(product(range(6),[-1,1])):
  ix=20+k;W[ix,l]=10;B[ix,(l+d)%6]=5;W[6+(d+1)//2,ix]=write
 for k,(l,d,s) in enumerate(CONDS):
  ix=32+k;W[ix,l]=10;W[ix,6+(d+1)//2]=10;B[ix,(l+d+d*s)%6]=5;W[8+s-1,ix]=write
 return W,B

def field(x,h):return (-x+(1-x)*expit(GAIN*(h-TH)))/TAU

def simulate(W,B,u,b=None,x0=None,dt=DT,hint=None,save=True):
 ns,nt,_=u.shape;b=np.zeros(N) if b is None else b;x=np.zeros((ns,N)) if x0 is None else x0.copy();X=np.empty((ns,nt,N)) if save else None
 for k in range(nt):
  if save:X[:,k]=x
  if k==nt-1:break
  h=u[:,k]@B.T+b
  if hint is not None:h=h+hint[:,k]
  f=lambda z:field(z,z@W.T+h)
  a=f(x);c=f(x+dt*a/2);d=f(x+dt*c/2);e=f(x+dt*d);x=x+dt*(a+2*c+2*d+e)/6
 return X if save else x

def inputs(seed=0,repeat=1,events=4,jitter=False,delay=40,noise=0.,dt=DT):
 rg=np.random.default_rng(seed);ids=np.tile(np.arange(24),repeat);ns=len(ids);lengths=rg.integers(12,23,(ns,events)) if jitter else np.full((ns,events),18);gaps=rg.integers(3,14,(ns,events)) if jitter else np.full((ns,events),8);starts=np.c_[np.zeros(ns,int),np.cumsum(lengths[:,:-1]+gaps[:,:-1],axis=1)];ends=starts+lengths;t=np.arange(0,ends.max()+delay+dt,dt);u=np.zeros((ns,len(t),6))
 for a in range(ns):
  for k in range(events):u[a,(t>=starts[a,k])&(t<ends[a,k]),SEQ[ids[a],k]]=rg.uniform(.85,1.15) if jitter else 1
 if noise:u+=noise*rg.random(u.shape)*(t[None,:,None]<ends[:,-1,None,None])
 return t,u,ids,starts,ends

def good(z,ids,groups=3):
 r=np.ones(len(z),bool)
 for k,g in enumerate(G[:groups]):
  a=z[:,g];ix=TARGET[ids,k];r&=(a.argmax(1)==ix)&(a[np.arange(len(a)),ix]>.32)&(np.where(np.arange(len(g))==ix[:,None],0,a).max(1)<.08)
 return r

def causal(X,t,ids,starts,ends,events=4):
 ok=[];prem=[]
 for k in range(min(events,3)):
  z=X[np.arange(len(X)),np.searchsorted(t,ends[:,k])];ok.append(int(good(z,ids,k+1).sum()));pre=t[None,:]<starts[:,k,None];a=X[:,:,G[k]].max(2);prem.append(int(np.any((a>.08)&pre,axis=1).sum()))
 return ok,prem

def jac(z,W,b):
 q=expit(GAIN*(W@z+b-TH));return (((1-z)*GAIN*q*(1-q))/TAU)[:,None]*W-np.diag((1+q)/TAU)
def roots_for(W,b,z):
 roots=[];info=[]
 for q in z:
  f=lambda x:field(x,W@x+b);rr=root(f,q,jac=lambda x:jac(x,W,b),tol=1e-10);x=rr.x;roots.append(x);info.append([np.max(np.abs(f(x))),eigvals(jac(x,W,b)).real.max(),float(np.all((x>=-1e-8)&(x<=.5+1e-8)))])
 return np.array(roots),np.array(info)

def search():
 t,u,ids,st,en=inputs(events=2);rec=[]
 for a in product([20,24,28,32],[18,24,30,36],[12,16,20],[6,8]):
  W,B=build(*a);X=simulate(W,B,u);c,p=causal(X,t,ids,st,en,2);rec.append([*a,int(good(X[:,-1],ids,2).sum()),*c,*p])
 df=pd.DataFrame(rec,columns=['self','lat','write','sens','LD','L_at1','LD_at2','earlyL','earlyD']);df.to_csv(OUT/'search_LD.csv',index=False);passing=df[(df.LD==24)&(df.L_at1==24)&(df.LD_at2==24)&(df.earlyD==0)];print('LD grid',len(df),'passing',len(passing),flush=True)
 t,u,ids,st,en=inputs();tj,uj,ij,sj,ej=inputs(91,repeat=2,jitter=True,noise=.015);rec2=[]
 for row in passing.itertuples():
  a=[row.self,row.lat,row.write,row.sens];W,B=build(*a);X=simulate(W,B,u);c,p=causal(X,t,ids,st,en);q=int(good(X[:,-1],ids).sum());jq=0;cj=[0]*3;pj=[-1]*3
  if q==24 and c==[24]*3 and p==[0]*3:
   Xj=simulate(W,B,uj);cj,pj=causal(Xj,tj,ij,sj,ej);jq=int(good(Xj[:,-1],ij).sum())
  rec2.append([*a,q,*c,*p,jq,*cj,*pj])
 df2=pd.DataFrame(rec2,columns=['self','lat','write','sens','LDS','L_at1','LD_at2','LDS_at3','earlyL','earlyD','earlyS','jitter','jL','jLD','jLDS','jearlyL','jearlyD','jearlyS']);df2.to_csv(OUT/'search_LDS.csv',index=False);print('LDS grid',len(df2),'passing',len(df2[(df2.LDS==24)&(df2.LDS_at3==24)&(df2.earlyS==0)]),flush=True)
 row=df2.sort_values(['jitter','jLDS','jearlyS','LDS','LDS_at3'],ascending=[False,False,True,False,False]).iloc[0];print('chosen',row.to_dict(),flush=True);W,B=build(*row[['self','lat','write','sens']]);X=simulate(W,B,u);np.savez(OUT/'teacher.npz',W=W,B=B,X=X,u=u,t=t,st=st,en=en,ids=ids,params=row[['self','lat','write','sens']].to_numpy(),theta=TH,tau=TAU,gain=GAIN)
if __name__=='__main__':search()
