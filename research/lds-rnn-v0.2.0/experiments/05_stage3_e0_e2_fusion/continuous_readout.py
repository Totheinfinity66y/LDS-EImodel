from full import *
interface=np.load(HERE/'E1_interface.npz')['interface']
t,A,itr=full(1201,4,True,.025,12,interface=interface,end=40,return_trace=True);A=A[:,:,56:];p,ev=ctx['decode'](A)
t,V,iva=full(1202,2,True,.025,18,interface=interface,end=40,return_trace=True);V=V[:,:,56:]
print('continuous training labels',np.min(ev,0),np.max(ev,0),flush=True)
best=None;hist=[]
for shift in [2,3,4,5]:
 for width in [8,10,14]:
  Y=np.full(A.shape[:2],6)
  for i in range(len(itr)):
   for k,e in enumerate(ev[i]):
    start=e+shift;stop=min(start+width,ev[i,k+1]+shift) if k<3 else Y.shape[1];Y[i,start:stop]=p[i,k]
  for C in [100,1000,10000]:
   model=LogisticRegression(C=C,max_iter=500,class_weight='balanced',random_state=42).fit(A.reshape(-1,136),Y.ravel())
   def read(x):return x@model.coef_.T+model.intercept_
   m=evaluate(t,V,iva,read);score=(m['shared_exact'],m['causal_time_exact']);hist.append([shift,width,C,*score]);print(shift,width,C,score,flush=True)
   if best is None or score>best[0]:best=(score,model,shift,width,C)
   if score==(len(iva),len(iva)):break
  if best[0]==(len(iva),len(iva)):break
 if best[0]==(len(iva),len(iva)):break
score,model,shift,width,C=best
np.savez(HERE/'E1_continuous_readout.npz',coef=model.coef_,intercept=model.intercept_,classes=model.classes_,shift=shift,width=width,C=C)
read=lambda x:x@model.coef_.T+model.intercept_
out={'history':hist,'best':[shift,width,C,*score],'test':{}}
for name,seed,rep,jit,noise,delay in [('standard',1313,1,False,0,40),('jitter',1314,10,True,.025,100),('long',1315,1,False,0,400)]:
 m=full(seed,rep,jit,noise,delay,interface=interface,readout=read);out['test'][name]=m;print(name,short(m),flush=True)
json.dump(out,open(HERE/'continuous_results.json','w'),indent=2)
