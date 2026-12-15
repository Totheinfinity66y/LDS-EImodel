from run import *
from shared import simulate_shared,m
from scipy.optimize import minimize
from scipy.special import logsumexp
sc=float(np.load(P/'shared128_gate.npz')['scale']);
# Tied linear position readout: same weights for each position, across four E/I stage pools.
# The fixed stage/location pooling is derived from the known circuit topology, not trial labels.
def features(X,m):
 inv=m[0];F=[]
 for ks in ctx['stages']:
  for o in [0,66]:
   aa=np.array([np.unique([inv[6*j+l+o] for j in ks]) for l in range(6)]);F.append(X[:,:,aa].sum(-1))
 return np.stack(F,-1)
def matrix(w,m):
 inv=m[0];coef=np.zeros((7,len(m[1])));inter=np.zeros(7);inter[6]=w[-1]
 for k,ks in enumerate(ctx['stages']):
  for a,o in enumerate([0,66]):
   for l in range(6):
    ii=np.unique([inv[6*j+l+o] for j in ks]);coef[l,ii]+=w[2*k+a];coef[6,ii]+=w[8+2*k+a]
 return coef,inter
def fit_tied(F,Y,reg=.00001):
 F=F.reshape(-1,6,8);Y=Y.ravel();S=F.sum(1);counts=np.bincount(Y,minlength=7);wt=1/counts[Y];wt/=wt.sum();one=np.eye(7)[Y]
 def loss(w):
  logits=np.c_[F@w[:8],S@w[8:16]+w[16]];l=logsumexp(logits,axis=1);p=np.exp(logits-l[:,None]);err=(p-one)*wt[:,None];v=np.dot(wt,l-logits[np.arange(len(Y)),Y])+reg*np.dot(w,w);grad=np.r_[np.einsum('ij,ijk->k',err[:,:6],F),err[:,6]@S,err[:,6].sum()]+2*reg*w
  return v,grad
 r=minimize(loss,np.zeros(17),jac=True,method='L-BFGS-B',options={'maxiter':300,'ftol':1e-10});return r.x

if __name__=='__main__':
 t,A,ids,_,_,_=simulate_shared(sc,8101,3,True,.025,12,end=40);y,e=staged(t,A,m);F=features(A,m);t,V,iv,_,_,_=simulate_shared(sc,8102,1,True,.025,18,end=40);t,T,it,_,_,_=simulate_shared(sc,8103,5,True,.025,100,end=120);out=[]
 for fold in range(6):
  hold=np.array([4*((fold+j)%6)+j for j in range(4)]);train=np.flatnonzero(~np.isin(np.arange(24),hold));mask=np.isin(ids,train);vm=np.isin(iv,train);tm=np.isin(it,hold);best=None
  for shift,width,reg in [(2,10,1e-5),(3,10,1e-6),(4,14,1e-6),(1,8,1e-6)]:
   Y=np.full(A.shape[:2],6)
   for i in np.flatnonzero(mask):
    for k,ee in enumerate(e[i]):
     st=ee+shift;en=min(st+width,e[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,st:en]=y[i,k]
   w=fit_tied(F[mask],Y[mask],reg);coef,inter=matrix(w,m);s=score(np.arange(V.shape[1])*.2,V[vm],iv[vm],m,coef,inter);ss=(s['exact'],s['timing'],s['early'])
   if best is None or ss>best[0]:best=(ss,coef,inter,w)
   if ss==(20,20,20):break
  ss=score(np.arange(T.shape[1])*.2,T[tm],it[tm],m,*best[1:3]);out.append(dict(fold=fold,hold=hold.tolist(),validation=best[0],test=ss));print(out[-1],flush=True);np.savez(P/f'tied_readout_fold{fold}.npz',coef=best[1],inter=best[2],w=best[3],hold=hold)
 json.dump(out,open(P/'holdout_tied.json','w'),indent=2)
