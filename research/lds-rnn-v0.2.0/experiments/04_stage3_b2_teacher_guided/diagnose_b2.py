from train_b2 import *
from scipy.special import expit
from scipy.optimize import root
from scipy.linalg import eigvals
from scipy.spatial.distance import pdist
from scipy.stats import spearmanr
@torch.no_grad()
def diag(path):
 net=Student();net.load_state_dict(torch.load(path,weights_only=True));w=(F.softplus(net.raw)*net.sign).numpy().astype(float);b=net.bias.numpy().astype(float);a=data(ids_all,np.ones(24,int),998,8,False);r,o,l=net(a[0]);x=r[a[-3]-1,torch.arange(24)].numpy().astype(float)
 def f(z):return -z+(1-z)*expit((z-.18)@w.T+b)
 def jac(z):
  q=expit(w@(z-.18)+b);return ((1-z)*q*(1-q))[:,None]*w-np.diag(1+q)
 def roll(z,n):
  for _ in range(n):z=z+.45*f(z)
  return z
 def read(z):
  l=net.lds(2*torch.tensor(z,dtype=torch.float32)).numpy();return np.c_[l[:,:6].argmax(1),l[:,6:8].argmax(1),l[:,8:].argmax(1)]
 rr=[];rows=[];ends=roll(x,400)
 for i,zz in enumerate(ends):
  sol=root(f,zz,jac=jac,tol=1e-9);p=sol.x;res=float(np.max(np.abs(f(p))));lam=eigvals(jac(p));mx=float(lam.real.max());rho=float(np.abs(1+.45*lam).max());physical=bool(np.all((p>=-1e-7)&(p<=.5+1e-7)));stable=res<1e-7 and mx<0 and rho<1 and physical;idx=-1
  if stable:
   matches=[k for k,z in enumerate(rr) if np.linalg.norm(p-z)<1e-3]
   if matches:idx=matches[0]
   else:idx=len(rr);rr.append(p)
  rows.append(dict(id=i,res=res,max_real=mx,euler_rho=rho,physical=physical,stable=bool(stable),cluster=idx))
 rng=np.random.default_rng(66);pert={}
 for steps in [20,80,400]:
  clean=roll(x,steps);p=roll(.9*x+.1*rng.uniform(0,.5,x.shape),steps);pert[str(steps)]={'clean_lds':int((read(clean)==L).all(1).sum()),'perturbed_lds':int((read(p)==L).all(1).sum()),'mean_rms_to_clean':float(np.sqrt(np.mean((p-clean)**2,axis=1)).mean())}
 result={'path':path,'delay_lds':int((read(x)==L).all(1).sum()),'roots_stable':sum(a['stable'] for a in rows),'distinct_roots':len(rr),'root_correct':int(sum(np.all(read(np.array([rr[a['cluster']]]))[0]==L[a['id']]) for a in rows if a['stable'])),'rows':rows,'perturb':pert,'rdm_spearman':float(spearmanr(pdist(x),pdist(cx[:,-1])).statistic),'activity_range':[float(r.min()),float(r.max())]};return result
if __name__=='__main__':
 import sys
 for path in sys.argv[1:]:
  a=diag(path);json.dump(a,open(path.replace('.pt','_diag.json'),'w'),indent=2);print({k:v for k,v in a.items() if k!='rows'})
