from models import *
def fit(row):
 i,s,t1,t2=row;g=Ordinary(s,(t1,t2));p=g.init(s,i);sc=scales(p);bt=data(one=True)
 def f(v):
  value,gr,*_=fg(g,v*sc,bt,None,0.)
  return value,gr*sc
 first=f(p/sc)[0];rst=minimize(f,p/sc,jac=True,method='L-BFGS-B',options={'maxiter':220,'maxls':25,'ftol':1e-11,'maxcor':15})
 x=rst.x*sc
 print(row,round(first,3),round(rst.fun,4),rst.nfev,quick(g,x),quick(g,x,40,.2),flush=True)
 np.savez('pe/cand/%s_%s_%s_%s.npz'%row,p=x,loss=rst.fun,first=first,nfev=rst.nfev)
if __name__=='__main__':
 from concurrent.futures import ProcessPoolExecutor
 build()
 with ProcessPoolExecutor(max_workers=5) as pool:
  list(pool.map(fit,[(i,s,t1,t2) for i in [1,2,3,0] for s in (41001,41002) for t1,t2 in [(70.,2.5),(35.,2.)]]))
