"""Post-pilot dual-resolution calibration. Never select based on d!=40 or dt=.2."""
from fit import *
from audit import extra
CAP=3600000000
def finebt(dt):
 U,t,y,_=trial(40,dt)
 z=np.zeros(len(y));z[:t]=.15/t
 for j,a in enumerate((6,12,20,26)):
  sl=slice(t+round(a/dt),t+round((a+(4 if j<3 else 20))/dt))
  z[sl]=.15/len(z[sl])
 mask=(np.arange(len(y))>=t)&(y[:,0]==6);z[mask]=.25/mask.sum()
 return U,np.eye(7)[y].transpose(0,2,1),z[:,None,None]/24,np.rint(IX/dt).astype(int),dt
def obj(g,p,bt,K,lam):
 U,y,mask,ix,dt=bt
 X,Z=run(g,p,U,dt);lp=log_softmax(Z,axis=1)
 ce=-float((lp*y*mask).sum());DX=np.zeros_like(X);dist=0.
 if lam:
  R,h,s=gram(X[ix]);E=R-K;dist=float((E*E).sum()/len(ix))
  dh=4*lam/len(ix)*((h@E)-(E*R).sum((1,2),keepdims=True)*h)/s
  DX[ix]=dh-dh.mean(2,keepdims=True)
 grad=run(g,p,U,dt,(X,Z,DX,np.ascontiguousarray((np.exp(lp)-y)*mask)))
 return ce+lam*dist,grad
def runone(args):
 src,dst=args
 c=load(src/'done.json')['config']
 s=c['seed'];a=c['arm'];g,_,sc=spec(a,s)
 start_p=np.load(src/'weights.npz')['work']
 out=dst/src.name;out.mkdir()
 lam=c['lam'] if a in 'BD' else 0.
 K=np.load(src.parent/'gram.npy') if lam else None
 bts=[finebt(d) for d in (1,.5)]
 work=cost(g,bool(lam));unit=round((work['work']-work['aux'])*(1+513/257)+2*work['aux'])
 total=CAP//unit
 v=start_p/sc
 hist=[];ps=[];build();t=time.process_time()
 def f(q):
  if len(hist)>=total:raise StopBudget()
  w=q*sc;(l,r),(l2,r2)=[obj(g,w,bt,K,lam) for bt in bts]
  loss=(l+l2)*.5+c['reg']*.5*(q@q)
  grad=(r+r2)*.5*sc+c['reg']*q
  hist.append([len(hist)+1,loss,l,l2,time.process_time()-t]);ps.append(w.copy())
  return loss,grad
 status='budget'
 try:
  res=minimize(f,v,jac=True,method='L-BFGS-B',options=dict(maxiter=total,ftol=1e-12,gtol=1e-8,maxls=30,maxcor=15))
  status=str(res.message)
 except StopBudget:pass
 cpu=time.process_time()-t;h=np.array(hist);idx=int(h[:,1].argmin());p=ps[idx]
 assert np.isfinite(h).all()
 np.savez(out/'weights.npz',work=p)
 np.savetxt(out/'history.csv',h,delimiter=',',header='call,objective,dt1,dt05,cpu',comments='')
 rows=[]
 for dt,de in [(1,40),(.5,40),(.2,40)]+[(1,i) for i in [20,38,42,44,60,80,100,400,1000]]:
  rows.extend(score(g,p,de,dt))
 write_csv(out/'trials.csv',rows)
 info=dict(arm=a,seed=s,status=status,selected=idx+1,used=len(h),unit=unit,cost=unit*len(h),cpu=cpu,max_abs=float(abs(p).max()),hashes={x:sha(out/x) for x in ('weights.npz','trials.csv','history.csv')})
 dump(out/'done.json',info)
 print(a,s,[sum(r['strict'] for r in rows if r['delay']==40 and r['dt']==dt) for dt in (1,.5,.2)],idx,len(h),status,flush=True)
def launch(src,dst):
 dst.mkdir(parents=True,exist_ok=False)
 args=[(x,dst) for x in sorted(src.glob('??????')) if x.is_dir()]
 build()
 with ProcessPoolExecutor(max_workers=4) as pool:list(pool.map(runone,args))
 extra(dst)
if __name__=='__main__':launch(Path(sys.argv[1]),Path(sys.argv[2]))
