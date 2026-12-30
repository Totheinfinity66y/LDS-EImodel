from models import *
from runner import write_csv,dump,load,digest
from concurrent.futures import ProcessPoolExecutor
import argparse
class StopBudget(Exception):pass
def spec(a,s,noise=.12):
 arm=a[-1]
 if a.startswith("hash"):
  g=Graph(17,arm,s)
  return g,g.start(s,8.),np.r_[np.full(12,4.),np.full(7,3.),np.full(3,2.),np.full(14,8.)]
 if arm in 'AB':
  g=Ordinary(s,(35.,2.));p=g.init(s,3)+(noise-.35)*np.random.default_rng(s).normal(size=36)
  return g,p,scales(p)
 g=Graph(17,arm,s)
 return g,g.start(s,8.),np.r_[np.full(9,2.),np.full(18,3.),np.full(9,6.)]
def train_one(cfg):
 a=cfg['arm'];s=cfg['seed'];arm=a[-1];flag=arm in 'BD'
 g,p,sc=spec(a,s,cfg['noise'])
 out=Path(cfg['out'])/(a+str(s));out.mkdir(exist_ok=False,parents=True)
 build()
 bt=data(split=cfg['split'])
 lam=cfg['lam'] if flag else 0.
 K=np.load(out.parent/'gram.npy') if flag else None
 u=cost(g,flag)['work']; limit=cfg['budget'];reg=cfg['reg']
 caps={'work':limit//u,'calls':cfg['calls']}
 neval=max(caps.values());history=[];pars=[p.copy()];best=[];start=time.process_time()
 def f(v):
  if len(history)>=neval:raise StopBudget()
  w=np.ascontiguousarray(v*sc);loss,grad,ce,aux=fg(g,w,bt,K,lam)
  value=loss+reg*.5*(v@v);gv=grad*sc+reg*v
  history.append([len(history)+1,float(value),float(ce),float(aux),float(np.linalg.norm(gv)),time.process_time()-start])
  pars.append(w.copy())
  return value,gv
 v=p/sc;mom=var=0;method='budget'
 for j in range(1,cfg['warm']+1):
  val,r=f(v)
  mom=.9*mom+.1*r;var=.999*var+.001*r*r
  v-=cfg['lr']*mom/(1-.9**j)/(np.sqrt(var/(1-.999**j))+1e-8)
 try:
  res=minimize(f,v,jac=True,method='L-BFGS-B',options={'maxiter':neval,'maxfun':neval,'ftol':1e-12,'gtol':1e-8,'maxls':35,'maxcor':15})
  method=str(res.message)
 except StopBudget:pass
 cpu=time.process_time()-start
 h=np.array(history);P=np.array(pars)
 assert np.isfinite(h).all() and np.isfinite(P).all()
 cps={};tr=[];saved={'initial':p}
 caps['cpu']=int((h[:,5]<=cfg['seconds']).sum())
 # Freeze the lowest regularized TRAINING objective evaluated before each cap.
 for label,cap in caps.items():
  count=min(cap,len(h));idx=1+int(np.argmin(h[:count,1])) if count else 0
  w=P[idx];saved[label]=w
  cps[label]=dict(selected=idx,used=count,cpu=0 if not count else float(h[count-1,5]),cost=u*count,loss=float(h[idx-1,1]))
  for dt,de in [(1,40),(.2,40)]+([(1,i) for i in (20,38,42,44,60,80,100,400,1000)] if label=='work' and cfg['holdout'] else []):
   tr.extend(dict(endpoint=label,**r) for r in score(g,w,de,dt))
 for label,w in [('initial',p),('last_call',P[-1])]:
  tr.extend(dict(endpoint=label,**r) for r in score(g,w,40))
 np.savez_compressed(out/'weights.npz',**saved)
 np.savetxt(out/'history.csv',h,delimiter=',',header='call,objective,ce,relation,grad_norm,cpu',comments='')
 write_csv(out/'trials.csv',tr)
 info=dict(config={k:v for k,v in cfg.items() if k!='out'},initial=digest(p),graph=g.graph_sha,operator_counts=g.count.tolist(),unit_cost=u,cpu=cpu,status=method,checkpoints=cps,final_norm=float(np.max(abs(saved['work']))),hashes={x:sha(out/x) for x in ['weights.npz','history.csv','trials.csv']})
 dump(out/'done.json',info)
 results=[sum(r['strict'] for r in tr if r['endpoint']==l and r['delay']==40 and r['dt']==dt) for l,dt in [('work',1),('work',.2),('calls',1),('cpu',1),('initial',1),('last_call',1)]]
 print(a,s,results,len(h),round(cpu,2),round(cps['work']['loss'],4),method,flush=True)
def configurations(mode):
 setups={'check':(['A','B','C','D','hashA','hashB'],range(41008,41010)),
         'replicate':(['A','B','C','D'],range(42001,42006))}
 arms,seeds=setups[mode]
 return [dict(arm=a,seed=s,noise=.12,split=True,lam=.2,reg=1.e-5,budget=5400000000,calls=380,seconds=2.,warm=40,lr=.008,holdout=mode=='replicate') for s in seeds for a in arms]
def start(rows,out,jobs=4):
 out.mkdir(parents=True,exist_ok=False)
 t=time.process_time();K=teach();cpu=time.process_time()-t
 np.save(out/'gram.npy',K)
 dump(out/'target.json',dict(cpu=cpu,sha=sha(out/'gram.npy')))
 write_csv(out/'plan.csv',rows)
 build()
 with ProcessPoolExecutor(max_workers=jobs) as pool:list(pool.map(train_one,[dict(**row,out=str(out)) for row in rows]))
if __name__=='__main__':
 arg=argparse.ArgumentParser()
 arg.add_argument('mode',choices=['check','replicate']);arg.add_argument('out',type=Path)
 args=arg.parse_args();start(configurations(args.mode),args.out)
