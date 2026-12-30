from train import *
# Numerical rank on dynamic derivatives and six logit contrasts at random state/input probes.
def rank(g,m=48):
 B=m;n=g.n;rng=np.random.default_rng(52)
 x=rng.uniform(0,.43,(B,n));u=rng.uniform(0,1,(B,7));u[:,6]=rng.integers(0,2,B)
 p=np.random.default_rng(99).normal(0,.45,g.p)
 def f(pp):
  dx,z=g.forward(x,u,pp)
  return np.column_stack([dx,z[:,:6]-z[:,6:]]).ravel()
 h=1e-5;J=np.stack([(f(p+h*v)-f(p-h*v))/(2*h) for v in np.eye(len(p))])
 s=np.linalg.svd(J,compute_uv=False)
 return int((s>s[0]*1e-8).sum()),s[-1]/s[0]
if __name__=='__main__':
 for n in [8,12,16,17,20]:
  for a in ('A','C'):
   g=Graph(n,a,34001)
   print(n,a,g.p,rank(g),flush=True)
