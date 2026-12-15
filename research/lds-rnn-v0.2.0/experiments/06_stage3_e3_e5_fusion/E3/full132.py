from run import *
from scipy.linalg import block_diag,eigvals
from scipy.optimize import root
p=np.load(P/'best.npz');m=tuple(p[k] for k in ['inv','rep','W','cross','bias','tau','gain','theta','rho']);inv,ix,W,B,b,ta,ga,th,rho=m;coef,inter=p['coef'],p['inter'];n=len(ix);A=block_diag(wc,W);bb=np.r_[biasc,b];ta=np.r_[TAU,ta];ga=np.r_[GAIN,ga];th=np.r_[TH,th];rho=np.r_[np.ones(56),rho]
def f(x,h=0):return (-x+(1-rho*x)*expit(ga*(x@A.T+bb+h-th)))/ta
def jacfull(x):
 q=expit(ga*(A@x+bb-th));return (((1-rho*x)*ga*q*(1-q))/ta)[:,None]*A-np.diag((1+rho*q)/ta)
def sim(seed,rep,jit,noise,delay,ind=False,pert=False):
 dt=.2;tc,u,ids,_,_=inputs(seed,repeat=rep,jitter=jit,noise=noise,delay=delay,dt=dt);x=np.zeros((len(ids),56+n));pre=0
 for k in range(len(tc)-1):
  v=np.c_[u[:,k]@bc.T,np.zeros((len(ids),n))];x=rk(x,lambda a:f(a,v),dt);pre=max(pre,float(x[:,56:][:,ix<66].max()))
 c=int(good(x[:,:56],ids).sum())
 if pert:
  rng=np.random.default_rng(seed);z=x[:,:56].copy();a=np.tile([.1,.15,.2,.25],len(z)//4+1)[:len(z),None];x[:,:56]=(1-a)*z+a*z[rng.permutation(len(z))]
 if ind:
  v=np.zeros((len(ids),136));v[np.arange(len(ids)),TARGET[ids,0]]=11;v[np.arange(len(ids)),132+TARGET[ids,1]]=11;v[np.arange(len(ids)),134+TARGET[ids,2]]=11;v=v[:,ix]
 t=np.arange(0,120.01,dt);X=np.empty((len(ids),len(t),n));X[:,0]=x[:,56:]
 for k,tt in enumerate(t[:-1]):
  def ff(a):return f(a,np.c_[np.zeros((len(ids),56)),(v if ind else a[:,:56]@B.T)] if tt<16 else 0)
  x=rk(x,ff,dt);X[:,k+1]=x[:,56:]
 s=score(t,X,ids,m,coef,inter);s.update(comp=c,comp_after=int(good(x[:,:56],ids).sum()),pre=pre);return s
out={'tests':{}}
for name,seed,rep,jit,noise,delay,ind,pert in [('standard',9011,1,False,0,40,False,False),('jitter',9012,10,True,.025,100,False,False),('long',9013,1,False,0,400,False,False),('ind',9014,1,False,0,40,True,False),('pert',9015,4,True,.025,40,False,True)]:
 s=sim(seed,rep,jit,noise,delay,ind,pert);out['tests'][name]=s;print(name,s,flush=True)
z,ids=comp(9020);rc,ic=roots_for(wc,biasc,z);rs=[];stats=[]
for i in range(24):
 rr=root(f,np.r_[rc[i],np.zeros(n)],jac=jacfull,tol=1e-10);x=rr.x;rs.append(x);stats.append([float(np.max(abs(f(x)))),float(eigvals(jacfull(x)).real.max()),float(np.all(x>=-1e-8) and np.all(x<=1/(1+rho)+1e-8))])
rs=np.array(rs);st=np.array(stats);dist=np.linalg.norm(rs[:,None]-rs[None,:],axis=-1);valid=(st[:,0]<1e-8)&(st[:,1]<0)&(st[:,2]>0)&good(rs[:,:56],ids);out['roots']={'correct_stable':int(valid.sum()),'max_residual':float(st[:,0].max()),'max_real_eigenvalue':float(st[:,1].max()),'min_distance':float(dist[~np.eye(24,dtype=bool)].min())};print('roots',out['roots'],flush=True)
x=.9*np.repeat(rs,24,axis=0)+.1*np.tile(rs,(24,1));lab=np.repeat(ids,24)
for _ in range(400):x=rk(x,f,.2)
out['recovery']={'correct':int(good(x[:,:56],lab).sum()),'total':576,'within_1e-3':int((np.linalg.norm(x-np.repeat(rs,24,axis=0),axis=1)<1e-3).sum())};print('recovery',out['recovery'],flush=True)
json.dump(out,open(P/'diagnostics132.json','w'),indent=2)
