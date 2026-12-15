from run import *
import run
from tied import features,matrix,fit_tied
from scipy.linalg import block_diag
# No learned E2/E3 recurrent weight values are carried over. The original rule-coded teacher graph,
# neuron parameters and historical hand-tuned teacher parameter magnitudes are an explicit inductive prior.
p0=np.load(OUT/'students.npz');C0=p0['W'];S0=p0['B'];c0=np.zeros(56)
oldw,oldc=run.wd,run.cross;run.wd=ctx['W'];run.cross=J0
m0=run.model([[7,8,9,10]],[[1,2],[3,4,5,6]]);run.wd,run.cross=oldw,oldc
inv,rep,W,B,b,ta,ga,th,rho=m0;rm=np.flatnonzero(rep>=132);keep=np.flatnonzero(rep<132);rep2=rep[keep];inv2=np.array([np.flatnonzero(rep2==rep[j])[0] if rep[j] in rep2 else -1 for j in inv]);G=np.zeros((len(keep),56));G[:,6:10]=W[np.ix_(keep,rm)]*.45;W=W[np.ix_(keep,keep)];B=B[keep];b=np.zeros(len(keep));ta,ga,th,rho=[a[keep] for a in [ta,ga,th,rho]];m=(inv2,rep2,W,B,b,ta,ga,th,rho);n=len(rep2);N=56+n
A=block_diag(C0,W);A[56:,:56]=G;Bsen=np.r_[S0,np.zeros((n,6))];Bcue=np.r_[np.zeros((56,56)),B];H=np.c_[A,Bsen,Bcue];b0=np.zeros(N);ta=np.r_[TAU,ta];ga=np.r_[GAIN,ga];th=np.r_[TH,th];rho=np.r_[np.ones(56),rho];
# Feature current vector includes r, 6 sensory channels and the cue-gated C activities.
def sim(H,b,seed,pool,rep=1,jit=True,noise=.025,delay=40,end=48,collect=False):
 dt=.2;t,u,ids,_,_=inputs(seed,rep,jitter=jit,noise=noise,delay=delay,dt=dt);mask=np.isin(ids,pool);u=u[mask];ids=ids[mask];x=np.zeros((len(ids),N));data=[];AA=H[:,:N];SS=H[:,N:N+6];BB=H[:,N+6:]
 def f(a,v=0,gate=False):return (-a+(1-rho*a)*expit(ga*(a@AA.T+b+v+(a[:,:56]@BB.T if gate else 0)-th)))/ta
 for k in range(len(t)-1):
  if collect and k%12==0:data.append(np.c_[x,u[:,k],np.zeros((len(x),56))])
  v=u[:,k]@SS.T;x=rk(x,lambda a:f(a,v),dt)
 c=int(good(x[:,:56],ids).sum());t=np.arange(0,end+dt/2,dt);Y=np.empty((len(ids),len(t),n));Y[:,0]=x[:,56:]
 for k,tt in enumerate(t[:-1]):
  if collect and k%4==0:data.append(np.c_[x,np.zeros((len(x),6)),x[:,:56] if tt<16 else np.zeros((len(x),56))])
  x=rk(x,lambda a:f(a,gate=tt<16),dt);Y[:,k+1]=x[:,56:]
 return t,Y,ids,c,np.concatenate(data) if collect else None
# Training uses only teacher trajectories for train combinations; augment each with independent local convex perturbations.
# Exact teacher currents at these perturbed train states are the supervision. No teacher trajectories from holdout IDs.
results=json.load(open(P/'prior_holdout.json')) if (P/'prior_holdout.json').exists() else []
for fold in range(len(results),6):
 hold=np.array([4*((fold+j)%6)+j for j in range(4)]);train=np.flatnonzero(~np.isin(np.arange(24),hold));t,X,ids,c,data=sim(H,b0,9000+fold,train,rep=2,delay=16,end=40,collect=True);rng=np.random.default_rng(9100+fold);take=rng.choice(len(data),size=min(10000,len(data)),replace=False);z=data[take].copy();z[:,:N]=.95*z[:,:N]+.05*rng.random((len(z),N))/(1+rho);gate=np.any(z[:,N+6:]!=0,axis=1);z[:,N+6:]=z[:,:56]*gate[:,None];data=np.r_[data,z];Y=data@H.T;new=np.zeros_like(H);bias=np.zeros(N)
 # All magnitudes fitted anew by local ridge, using only known connectivity masks; no inherited fitted values.
 for i in range(N):
  idx=np.flatnonzero(abs(H[i])>1e-10);F=np.c_[data[:,idx],np.ones(len(data))];a=np.linalg.solve(F.T@F+1e-7*np.eye(len(idx)+1),F.T@Y[:,i]);new[i,idx]=a[:-1];bias[i]=a[-1]
 # No clipping: check whether signs agree with known teacher graph.
 signs=bool(np.all(np.sign(new[H!=0])==np.sign(H[H!=0])));t,X,ids,c,_=sim(new,bias,9200+fold,train,rep=3,delay=12,end=40);ys,e=staged(t,X,m);F=features(X,m);t,V,iv,cv,_=sim(new,bias,9300+fold,train,delay=18,end=40);best=None
 for shift,width,reg in [(2,10,1e-5),(3,10,1e-6),(4,14,1e-6),(1,8,1e-6)]:
  valid=(ys==SEQ[ids]).all(1);Y=np.full(X.shape[:2],6)
  for i in np.flatnonzero(valid):
   for k,ee in enumerate(e[i]):
    st=ee+shift;en=min(st+width,e[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,st:en]=ys[i,k]
  w=fit_tied(F[valid],Y[valid],reg);coef,inter=matrix(w,m);s=score(np.arange(V.shape[1])*.2,V,iv,m,coef,inter);ss=(s['exact'],s['timing'],s['early'])
  if best is None or ss>best[0]:best=ss,coef,inter,w
  if ss==(20,20,20):break
 t,T,it,ct,_=sim(new,bias,9400+fold,hold,rep=5,delay=100,end=120);s=score(t,T,it,m,*best[1:3]);r=dict(fold=fold,hold=hold.tolist(),teacher_train_n=len(data),train_comp=c,validation=best[0],test_comp=ct,test=s,max_current_weight_error=float(abs(new-H).max()),signs=signs);results.append(r);print(r,flush=True);np.savez(P/f'prior_fold{fold}.npz',H=new,bias=bias,coef=best[1],inter=best[2],hold=hold);json.dump(results,open(P/'prior_holdout.json','w'),indent=2)
