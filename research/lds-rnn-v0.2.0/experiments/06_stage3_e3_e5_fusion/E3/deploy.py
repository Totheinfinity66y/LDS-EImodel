from run import *
from shared import simulate_shared,m
from tied import features,matrix,fit_tied
sc=float(np.load(P/'shared128_gate.npz')['scale']);t,X,ids,_,_,_=simulate_shared(sc,9701,3,True,.025,12,end=40);ys,e=staged(t,X,m);F=features(X,m);t,V,iv,_,_,_=simulate_shared(sc,9702,2,True,.025,18,end=40);best=None
for shift,width,reg in [(2,10,1e-5),(3,10,1e-6),(4,14,1e-6),(1,8,1e-6)]:
 Y=np.full(X.shape[:2],6)
 for i in range(len(ids)):
  for k,ee in enumerate(e[i]):
   st=ee+shift;en=min(st+width,e[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,st:en]=ys[i,k]
 w=fit_tied(F,Y,reg);coef,inter=matrix(w,m);s=score(np.arange(V.shape[1])*.2,V,iv,m,coef,inter);ss=(s['exact'],s['timing'],s['early'])
 if best is None or ss>best[0]:best=(ss,coef,inter,w)
 if ss==(48,48,48):break
out={'validation':best[0],'tests':{}}
for name,seed,rep,jit,noise,delay,ind,pert in [('standard',9801,1,False,0,40,False,False),('jitter',9802,10,True,.025,100,False,False),('long',9803,1,False,0,400,False,False),('ind',9804,1,False,0,40,True,False),('pert',9805,4,True,.025,40,False,True)]:
 t,X,ids,c,c2,pre=simulate_shared(sc,seed,rep,jit,noise,delay,ind,end=120,pert=pert);s=score(t,X,ids,m,*best[1:3]);s.update(comp=c,comp_after=c2,pre=pre);out['tests'][name]=s;print(name,s,flush=True)
save(m,best,'final128_tied');np.savez(P/'final128_tied_weights.npz',w=best[3]);json.dump(out,open(P/'final128_tied.json','w'),indent=2)
