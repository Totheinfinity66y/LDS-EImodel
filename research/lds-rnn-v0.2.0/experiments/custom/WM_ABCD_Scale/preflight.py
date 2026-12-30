"""One non-updating directional derivative per architecture and width, no training."""
from runner import *
def main():
 target=teach();bt=trial();build()
 print('anchor_error',audit(),flush=True)
 for n in NGRID:
  for a in ('B','D'):
   g=Graph(n,a,7301);p=g.start(4621,6.)
   loss,grad,*_=fg(g,p,bt,target,1.)
   v=np.random.default_rng(996).normal(size=len(p));v/=np.linalg.norm(v)
   h=1e-5
   fd=(fg(g,p+h*v,bt,target,1.,True)-fg(g,p-h*v,bt,target,1.,True))/(2*h)
   err=abs(fd-grad@v)/max(1,abs(fd),abs(grad@v))
   print(n,a,g.p,np.count_nonzero(grad),err,flush=True)
   assert err<2e-5
if __name__=='__main__':main()
