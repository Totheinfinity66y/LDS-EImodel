import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fusion import *
P=Path(__file__).resolve().parent
p=np.load(HERE/'E2_candidate.npz');wd=p['wd'];cross=p['interface']
def model(parts,iparts=[]):
 g=np.arange(136)
 for part,offsets in [(parts,[0,66]),(iparts,[66])]:
  for ks in part:
   for o in offsets:
    for j in range(6):g[[6*k+j+o for k in ks]]=6*ks[0]+j+o
 rep,inv=np.unique(g,return_inverse=True); W=np.zeros((len(rep),len(rep)))
 for i in range(136):
  for j in range(136):
   a,b=inv[i],inv[j]
   if abs(wd[i,j])>abs(W[a,b]):W[a,b]=wd[i,j]
 return inv,rep,W,cross[rep],bd[rep],*[ctx[k][rep] for k in ['tau','gain','theta','rho']]
def trial(m,seed=1,rep=1,jit=False,noise=0,delay=40,ind=False,pert=False,lesion=None,end=48):
 inv,ix,W,B,b,ta,ga,th,rho=m;dt=.2
 def f(x,h):return (-x+(1-rho*x)*expit(ga*(h-th)))/ta
 z,ids=comp(seed,rep,jit,noise,delay);ok=int(good(z,ids).sum());d=np.zeros((1,len(ix)))
 for k in range(600):d=rk(d,lambda a:f(a,a@W.T+b),dt)
 d=np.repeat(d,len(ids),axis=0)
 if pert:
  rng=np.random.default_rng(seed);a=np.tile([.1,.15,.2,.25],len(z)//4+1)[:len(z),None];z=(1-a)*z+a*z[rng.permutation(len(z))]
 if ind:
  v=np.zeros((len(ids),136));v[np.arange(len(ids)),TARGET[ids,0]]=11;v[np.arange(len(ids)),132+TARGET[ids,1]]=11;v[np.arange(len(ids)),134+TARGET[ids,2]]=11;v=v[:,ix]
 t=np.arange(0,end+dt/2,dt);X=np.empty((len(ids),len(t),len(ix)));X[:,0]=d
 for k,tt in enumerate(t[:-1]):
  if lesion is not None:d[:,lesion]=0
  def ff(a):
   c=a[:,:56];dd=a[:,56:];u=(v if ind else c@B.T) if tt<16 else 0.;ddf=f(dd,dd@W.T+b+u)
   if lesion is not None:ddf[:,lesion]=0
   return np.c_[field(c,c@wc.T+biasc),ddf]
  x=rk(np.c_[z,d],ff,dt);z,d=x[:,:56],x[:,56:];X[:,k+1]=d
 return t,X,ids,ok,int(good(z,ids).sum())
def staged(t,X,m):
 inv=m[0];ev=np.full((len(X),4),-1,int);ys=ev.copy()
 for k,ks in enumerate(ctx['stages']):
  aa=np.array([np.unique([inv[6*j+p] for j in ks]) for p in range(6)]);a=X[:,:,aa].sum(-1);peak=a.max(-1);margin=peak-np.partition(a,-2,axis=-1)[:,:,-2];nxt=X[:,:,np.unique([inv[6*j+p] for j in ctx['stages'][k+1] for p in range(6)])].max(-1) if k<3 else np.zeros_like(peak)
  for i in range(len(X)):
   h=np.flatnonzero((np.arange(len(t))>(ev[i,k-1] if k else -1))&(peak[i]>.32)&(margin[i]>.08)&(nxt[i]<.2))
   if len(h):ev[i,k]=h[0];ys[i,k]=a[i,h[0]].argmax()
 return ys,ev
def score(t,X,ids,m,coef,inter):
 y,e=staged(t,X,m);pred=(X@coef.T+inter).argmax(-1);exact=timing=early=0
 for i,p in enumerate(pred):
  ix=np.flatnonzero((p!=6)&(p!=np.r_[6,p[:-1]]));ok=p[ix].tolist()==SEQ[ids[i]].tolist();exact+=ok
  if ok:
   timing+=bool(np.all(e[i]>=0) and np.all(ix>=e[i]) and np.all(ix[:3]<e[i,1:]));hits=[]
   for ks in ctx['stages'][1:]:
    h=np.flatnonzero(X[i][:,np.unique([m[0][6*j+l] for j in ks for l in range(6)])].max(-1)>=.2);hits.append(h[0] if len(h) else -1)
   early+=bool(np.all(ix[:3]<hits))
 return dict(n=len(ids),staged=int((y==SEQ[ids]).all(1).sum()),exact=int(exact),timing=int(timing),early=int(early))
def fit(m,train=None):
 t,A,ids,_,_=trial(m,3001,2,True,.025,12,end=40);y,e=staged(t,A,m);valid=(y==SEQ[ids]).all(1);t,V,iv,_,_=trial(m,3002,1,True,.025,18,end=40);use=np.ones(len(iv),bool)
 if train is not None:valid &= np.isin(ids,train);use &= np.isin(iv,train)
 best=None
 for shift,width,C in [(2,10,100),(3,10,1000),(4,14,1000),(2,14,1000),(1,8,1000)]:
  Y=np.full(A.shape[:2],6)
  for i in np.flatnonzero(valid):
   for k,ee in enumerate(e[i]):
    st=ee+shift;en=min(st+width,e[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,st:en]=y[i,k]
  mod=LogisticRegression(C=C,max_iter=350,class_weight='balanced',random_state=42).fit(A[valid].reshape(-1,A.shape[-1]),Y[valid].ravel());s=score(t,V[use],iv[use],m,mod.coef_,mod.intercept_);ss=(s['exact'],s['timing'],s['early'])
  if best is None or ss>best[0]:best=ss,mod.coef_,mod.intercept_
  if ss==(int(use.sum()),)*3:break
 return best
def save(m,b,name):np.savez(P/(name+'.npz'),**dict(zip(['inv','rep','W','cross','bias','tau','gain','theta','rho'],m)),coef=b[1],inter=b[2])
def assess(m,b,quick=True):
 out={}
 for name,seed,rep,jit,noise,delay,ind,pert in [('standard',3101,1,False,0,40,False,False),('jitter',3102,2 if quick else 10,True,.025,100,False,False),('long',3103,1,False,0,400,False,False),('ind',3104,1,False,0,40,True,False),('pert',3105,4,True,.025,40,False,True)]:
  t,X,ids,c,c2=trial(m,seed,rep,jit,noise,delay,ind,pert);s=score(t,X,ids,m,*b[1:]);s.update(comp=c,comp_after=c2);out[name]=s
  if quick and (s['exact']!=s['n'] or s['staged']!=s['n'] or c!=s['n'] or c2!=s['n']):break
 return out
if __name__=='__main__':
 out={};best=None
 for name,parts,ip in [('180',[[7,8]],[]),('168',[[7,8],[9,10]],[]),('156',[[7,8,9,10]],[]),('144',[[7,8,9,10]],[[3,4],[5,6]]),('138',[[7,8,9,10]],[[1,2],[3,4],[5,6]]),('132',[[7,8,9,10]],[[1,2],[3,4,5,6]])]:
  m=model(parts,ip);t,X,ids,c,c2=trial(m);y,e=staged(t,X,m);n=int((y==SEQ[ids]).all(1).sum());print(name,'initial',n,flush=True);res={'initial':n};out[name]=res
  if n==24:
   b=fit(m);res['validation']=b[0];a=assess(m,b);res['quick']=a;save(m,b,'candidate_'+name);print(name,b[0],a,flush=True)
   if len(a)==5 and all(v['exact']==v['n']==v['staged']==v['comp']==v['comp_after']==v['timing'] for v in a.values()) and a['standard']['early']==24:best=(name,m,b);save(m,b,'best');out['best']=name
  json.dump(out,open(P/'results.json','w'),indent=2)
 if best:
  name,m,b=best;out['final']=assess(m,b,False);json.dump(out,open(P/'results.json','w'),indent=2);print('FINAL',out['final'],flush=True)
