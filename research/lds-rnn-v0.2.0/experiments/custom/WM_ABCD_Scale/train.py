from graph import *
from scipy.special import log_softmax
import ctypes as ct,subprocess,tempfile,time
LIB=None
def build():
 global LIB
 if LIB:return LIB
 tmp=tempfile.TemporaryDirectory()
 f=Path(tmp.name)/'ops.so'
 subprocess.run([os.environ.get('CXX','g++'),'-std=c++11','-O3','-ffp-contract=off','-fPIC','-shared',str(ROOT/'tape.cpp'),'-o',str(f)],check=True)
 fn=ct.CDLL(str(f)).tape;fn.tmp=tmp
 fn.argtypes=[ct.c_int]*7+[ct.c_void_p]*10+[ct.c_double];fn.restype=None
 LIB=fn;return fn
def trial(delay=40,dt=1):
 t=round((96+delay)/dt);B=24;T=t+round(120/dt)+1
 U=np.zeros((T,7,B));u=U.transpose(0,2,1)
 for i in range(4):u[round(26*i/dt):round((26*i+18)/dt)]=np.eye(7)[seq[:,i]]
 U[t:t+round(16/dt),6]=1
 y=np.full((T,B),6)
 mask=np.zeros(T);mask[round(96/dt):t]=.1/(t-round(96/dt))
 for j,a in enumerate([6,12,20,26]):
  sl=slice(t+round(a/dt),t+round((a+(4 if j<3 else 20))/dt))
  y[sl]=seq[:,j];mask[sl]=.17/len(mask[sl])
 blank=np.where((np.arange(T)>=t)&(y[:,0]==6))[0];mask[blank]=.22/len(blank)
 assert abs(mask.sum()-1)<1e-8
 return U,t,y,mask[:,None,None]/B
def run(g,p,U,dt=1,back=None):
 T,_,B=U.shape;fn=build()
 if back is None:
  X=np.zeros((T+1,g.n,B));Z=np.zeros((T,7,B));DX=X;DZ=Z
 else:X,Z,DX,DZ=back
 grad=np.zeros(g.p)
 args=[g.ins,g.out,g.c,p,U,X,Z,DX,DZ,grad]
 assert all(a.flags.c_contiguous and a.dtype==np.float64 for a in args[2:])
 assert p.shape==(g.p,) and U.shape==(T,7,B) and X.shape==(T+1,g.n,B) and X.shape==DX.shape and Z.shape==DZ.shape==(T,7,B)
 fn(int(back is not None),g.n,g.p,B,T,len(g.c),len(g.ins),*[a.ctypes.data for a in args],float(dt))
 if not (np.isfinite(X).all() and np.isfinite(Z).all() and np.isfinite(grad).all()):raise FloatingPointError()
 return (X,Z) if back is None else grad
def gram(h):
 h=h-h.mean(2,keepdims=True);k=h.transpose(0,2,1)@h
 scale=(h*h).sum((1,2),keepdims=True)+1e-4
 return k/scale,h,scale
IX=2*np.array([48,56,67,71,74,78,81,88,94])
def teach():
 X=teacher()
 return gram(X[IX*5].transpose(0,2,1))[0]
def fg(g,p,data,target,lam,only=False):
 U,t,y,mask=data
 X,Z=run(g,p,U);lp=log_softmax(Z,axis=1)
 one=np.eye(7)[y].transpose(0,2,1)
 ce=-float((lp*one*mask).sum());DX=np.zeros_like(X);dist=0.
 if lam:
  R,h,s=gram(X[IX])
  E=R-target;dist=float((E*E).sum()/len(IX))
  if not only:
   dh=4*lam/len(IX)*((h@E)-(E*R).sum((1,2),keepdims=True)*h)/s
   DX[IX]=dh-dh.mean(2,keepdims=True)
 if only:return ce+lam*dist
 grad=run(g,p,U,back=(X,Z,DX,np.ascontiguousarray((np.exp(lp)-one)*mask)))
 return ce+lam*dist,grad,ce,dist
def score(g,p,delay,dt=1):
 U,t,_,_=trial(delay,dt);X,Z=run(g,p,U,dt)
 pred=Z.argmax(1);quiet=(pred[round(96/dt):t]==6).all(0)
 rows=[]
 for i,a in enumerate(pred[t:].T):
  b=np.where((a!=6)&(a!=np.r_[6,a[:-1]]))[0]
  ok=np.array_equal(a[b],seq[i])
  rows.append(dict(delay=delay,trial=i,dt=dt,strict=int(quiet[i] and ok),event=int(ok),quiet=int(quiet[i]),four=int(len(b)==4),pred=' '.join(map(str,a[b])),onset=' '.join(str(j*dt) for j in b)))
 return rows
def cost(g,distill):
 # Reference arithmetic ledger, includes forward recomputation, reverse, Euler, gradient reduction.
 B=24;T=257;n=g.n
 per=int(g.count@np.array([4,4,6,6,8])) # exp is tracked separately below
 # Two forwards + reverse. sigmoid: 2 neg, 2 add, 2 divide, 3 reverse; exp counted separately.
 per+=int(g.count[4])
 # Shared convention for CE, Adam, reduction and Gram proxy, no load/store or comparisons.
 core=T*B*(per+5*n+g.p)
 common=T*B*(7*7+2)+18*g.p
 extra=len(IX)*(4*n*B*B+14*n*B+8*B*B) if distill else 0
 exp=T*B*(2*g.exp+14)
 return dict(core=core,common=common,aux=extra,exp=exp,work=core+common+extra+exp)
def checks():
 err=audit();data=trial();target=teach()
 for n,a,dense in [(17,'A',False),(17,'B',False),(17,'C',False),(17,'D',False),(17,'T',False),(8,'D',False),(20,'D',False),(17,'B',True)]:
  g=Graph(n,a,131,dense);p=g.start(301,5.)
  if a in 'DT' and n==17:p=pack(anchor())*.65
  lam=1. if a in 'BDT' else 0.
  obj,gr,*_=fg(g,p,data,target,lam)
  v=np.random.default_rng(161).normal(size=len(p));v/=np.linalg.norm(v);h=1e-5
  fd=(fg(g,p+h*v,data,target,lam,True)-fg(g,p-h*v,data,target,lam,True))/(2*h)
  e=abs(fd-v@gr)/max(1,abs(fd),abs(v@gr))
  print(n,a,g.p,round(obj,5),np.count_nonzero(gr),e,flush=True)
  assert e<2e-5
  err=max(err,e)
 print('checks',err)
if __name__=='__main__':checks()
