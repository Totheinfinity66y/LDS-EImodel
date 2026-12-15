from fusion import *
z=np.load(HERE/'train_val.npz');A,V,p,ev,itr,iva,t=[z[k] for k in ['A','V','p','ev','itr','iva','t']]
results=[];best=None
for width in [2,3,4,5,6,8]:
 Y=np.full(A.shape[:2],6)
 for i in range(len(itr)):
  for k,e in enumerate(ev[i]):
   if e>=0:Y[i,e:e+width if k<3 else Y.shape[1]]=p[i,k]
 for C in [10,100,1000,1]:
  model=LogisticRegression(C=C,max_iter=300,class_weight='balanced',random_state=42).fit(A.reshape(-1,136),Y.ravel())
  def read(x):return x@model.coef_.T+model.intercept_
  m=evaluate(t,V,iva,read);score=(m['shared_exact'],m['causal_time_exact']);results.append([width,C,*score]);print('readout',width,C,score,flush=True)
  if best is None or score>best[0]:best=(score,model,width,C)
  if score==(len(iva),len(iva)):break
 if best[0]==(len(iva),len(iva)):break
score,model,width,C=best
np.savez(HERE/'E1_readout.npz',coef=model.coef_,intercept=model.intercept_,classes=model.classes_,width=width,C=C)
def read(x):return x@model.coef_.T+model.intercept_
out={'E0':json.load(open(HERE/'e0.json')),'E1_search':results,'E1_best':[width,C,*score],'test':{}}
for name,seed,reps,jit,noise,delay in [('standard',903,1,False,0,40),('jitter',904,10,True,.025,100),('long',905,1,False,0,400)]:
 z,ids=comp(seed,reps,jit,noise,delay);t,X=joint(z);m=evaluate(t,X[:,:,56:],ids,read);m['compression']=int(good(X[:,-1,:56],ids).sum());out['test'][name]=m;print(name,short(m),flush=True)
json.dump(out,open(HERE/'results.json','w'),indent=2)
