from fusion import *
z=np.load(HERE/'train_val.npz');A,V,p,ev,itr,iva,t=[z[k] for k in ['A','V','p','ev','itr','iva','t']]
best=None;history=[]
for shift in [1,2,3]:
 for width in [5,7,9]:
  Y=np.full(A.shape[:2],6)
  for i in range(len(itr)):
   for k,e in enumerate(ev[i]):
    start=e+shift;stop=min(start+width,ev[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,start:stop]=p[i,k]
  for C in [100,1000,10000]:
   model=LogisticRegression(C=C,max_iter=500,class_weight='balanced',random_state=42).fit(A.reshape(-1,136),Y.ravel())
   def read(x):return x@model.coef_.T+model.intercept_
   m=evaluate(t,V,iva,read);score=(m['shared_exact'],m['causal_time_exact']);history.append([shift,width,C,*score]);print(shift,width,C,score,flush=True)
   if best is None or score>best[0]:best=(score,model,shift,width,C)
   if score==(len(iva),len(iva)):break
  if best[0]==(len(iva),len(iva)):break
 if best[0]==(len(iva),len(iva)):break
score,model,shift,width,C=best
np.savez(HERE/'E1_refined_readout.npz',coef=model.coef_,intercept=model.intercept_,classes=model.classes_,shift=shift,width=width,C=C)
json.dump(dict(history=history,best=[shift,width,C,*score]),open(HERE/'refine.json','w'),indent=2)
