from unified import *
from scipy.special import expit
from scipy.optimize import root
from scipy.linalg import eigvals
from scipy.spatial.distance import pdist
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

def state(net,ds):
 with torch.no_grad():r,_,_=net(ds[0]);r=r.numpy()
 return r[ds[-2].numpy()-1,np.arange(len(ds[-1]))],ds[-1].numpy()
records={}
for g in ['B_refined']:
 model=Net(128,42);model.load_state_dict(torch.load(base/f'{g}_weights.pt',weights_only=True));model.eval()
 z,ids=state(model,dataset(4829,repeat=8,jitter=True,delay=8));v,vi=state(model,dataset(9531,repeat=4,jitter=True,delay=12));long,li=state(model,dataset(831,delay=40));std,si=state(model,dataset(0))
 pr=[];pl=[]
 for k in range(3):
  clf=make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=1000));clf.fit(z,labels[ids,k]);pr.append(clf.predict(v));pl.append(clf.predict(long))
 p=np.array(pr).T==labels[vi];l=np.array(pl).T==labels[li]
 W=(F.softplus(model.raw)*model.sign).detach().numpy().astype(float);b=model.bias.detach().numpy().astype(float)-W@np.full(model.n,.18)
 def f(x):q=expit(W@x+b);return -x+(1-x)*q
 def jac(x):q=expit(W@x+b);return ((1-x)*q*(1-q))[:,None]*W-np.diag(1+q)
 rr=[];alph=[];valid=[]
 for x in std:
  # Run 400 autonomous numerical steps before trying root; no input.
  z=x.astype(float)
  for _ in range(400):z=z+.65*f(z)
  sol=root(f,z,jac=jac,tol=1e-9);q=sol.x;alpha=float(eigvals(jac(q)).real.max());ok=np.max(abs(f(q)))<1e-7 and q.min()>=-1e-7 and q.max()<=.5+1e-7 and alpha<0
  if ok:rr.append(q);alph.append(alpha)
 uniq=[]
 for q in rr:
  if all(np.linalg.norm(q-x)>1e-3 for x in uniq):uniq.append(q)
 records[g]=dict(probe_jitter_n=len(p),probe_jitter_factors=p.sum(0).tolist(),probe_jitter_exact=int(p.all(1).sum()),probe_long_factors=l.sum(0).tolist(),probe_long_exact=int(l.all(1).sum()),stable_roots_found=len(rr),unique_stable_roots=len(uniq),max_alpha=max(alph) if alph else None,standard_median_pair_distance=float(np.median(pdist(std))),long_median_pair_distance=float(np.median(pdist(long))))
 print(g,records[g],flush=True)
json.dump(records,open(base/'B_refined_diagnostics.json','w'),indent=2)
