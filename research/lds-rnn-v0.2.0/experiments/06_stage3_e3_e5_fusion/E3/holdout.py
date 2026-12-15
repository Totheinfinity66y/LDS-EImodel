from run import *
from shared import simulate_shared,m
sc=float(np.load(P/'shared128_gate.npz')['scale']);
t,A,ids,_,_,_=simulate_shared(sc,8001,3,True,.025,12,end=40);y,e=staged(t,A,m);t,V,iv,_,_,_=simulate_shared(sc,8002,1,True,.025,18,end=40);t,T,it,_,_,_=simulate_shared(sc,8003,5,True,.025,100,end=120);out=[]
for fold in range(6):
 hold=np.array([4*((fold+j)%6)+j for j in range(4)]);train=np.flatnonzero(~np.isin(np.arange(24),hold));mask=np.isin(ids,train);vm=np.isin(iv,train);tm=np.isin(it,hold);best=None
 for shift,width,C in [(2,10,100),(3,10,1000),(4,14,1000),(1,8,1000)]:
  Y=np.full(A.shape[:2],6)
  for i in np.flatnonzero(mask):
   for k,ee in enumerate(e[i]):
    st=ee+shift;en=min(st+width,e[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,st:en]=y[i,k]
  mod=LogisticRegression(C=C,max_iter=350,class_weight='balanced',random_state=42).fit(A[mask].reshape(-1,A.shape[-1]),Y[mask].ravel());s=score(np.arange(V.shape[1])*.2,V[vm],iv[vm],m,mod.coef_,mod.intercept_);ss=(s['exact'],s['timing'],s['early'])
  if best is None or ss>best[0]:best=(ss,mod.coef_,mod.intercept_)
  if ss==(20,20,20):break
 ss=score(np.arange(T.shape[1])*.2,T[tm],it[tm],m,*best[1:]);out.append(dict(fold=fold,hold=hold.tolist(),validation=best[0],test=ss));print(out[-1],flush=True);np.savez(P/f'holdout_readout_fold{fold}.npz',coef=best[1],inter=best[2],hold=hold)
json.dump(out,open(P/'holdout_readout.json','w'),indent=2)
