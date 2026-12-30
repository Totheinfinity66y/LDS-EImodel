from models import *
from concurrent.futures import ProcessPoolExecutor
def valid(g,p,dt=1):
 e,b,_=quick(g,p,40,dt)
 return int(not e and b==[0,5,4,3])
def fit(row):
 s,reg,init,optim=row
 g=Ordinary(s,(35.,2.))
 p=g.init(s,3);noise=np.random.default_rng(s).normal(size=36)
 if init=='r':p-=.23*noise
 sc=scales(p)
 bt=data(one=True)
 def f(v):
  value,gr,*_=fg(g,np.ascontiguousarray(v*sc),bt,None,0.)
  return value+.5*reg*(v@v),gr*sc+reg*v
 v=p/sc
 if optim:
  m=a=0
  for j in range(1,41):
   loss,r=f(v)
   m=.9*m+.1*r;a=.999*a+.001*r*r
   v-=.008*m/(1-.9**j)/(np.sqrt(a/(1-.999**j))+1e-8)
 rst=minimize(f,v,jac=True,method='L-BFGS-B',options={'maxiter':300,'maxfun':375-40*optim,'maxls':30,'ftol':1e-11,'maxcor':15})
 x=rst.x*sc
 print(s,reg,init,optim,round(rst.fun,4),rst.nfev,valid(g,x),valid(g,x,.2),quick(g,x)[:2],flush=True)
 np.savez('pe/tuning/%s_%s_%s_%s.npz'%row,p=x,loss=rst.fun,nfev=rst.nfev)
if __name__=='__main__':
 build()
 with ProcessPoolExecutor(max_workers=5) as pool:
  list(pool.map(fit,[(s,r,init,o) for r,init,o in [(1.e-5,'g',0),(1.e-5,'r',0),(1.e-5,'r',1),(0,'r',0)] for s in range(41003,41008)]))
