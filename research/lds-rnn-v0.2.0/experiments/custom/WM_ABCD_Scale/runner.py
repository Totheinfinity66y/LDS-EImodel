from train import *
import argparse,csv,platform,sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
OUT=Path(os.environ.get('SCALE_OUT',ROOT/'outputs'/'scale')).resolve()
NGRID=(8,12,16,17,20,24,32,48,64,96,128)
OOD=(60,80,100,200,400,512,1000)
ARMS='ABCD'
def write_csv(path,rows):
 with path.open('x',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def dump(path,x):
 tmp=path.with_suffix('.part');tmp.write_text(json.dumps(x,indent=2,allow_nan=False),encoding='utf8');os.replace(tmp,path)
def load(p):return json.loads(p.read_text(encoding='utf8'))
def digest(p):return hashlib.sha256(p.tobytes()).hexdigest()
@lru_cache(None)
def ledgers(n,arm,dense=False):
 g=Graph(n,arm,0,dense)
 return cost(g,arm in 'BDT')
def config(k):
 return list(__import__('itertools').product([6.,8.],[.012,.04]))[k]
def init_plan(phase):
 rows=[]
 def append(n,a,seed,k,steps,dense=False):
  work=ledgers(n,a,dense)['work']
  budget=steps*min(ledgers(n,z)['work'] for z in ARMS)
  # Fixed CPU endpoint is independent of the optimizer trajectory.
  seconds=2.0 if phase=='pilot' else 20.0
  rows.append(dict(index=len(rows),phase=phase,n=n,arm=a,dense=int(dense),seed=seed,k=k,steps=steps,
     params=n*n+14*n+6 if dense else capacity(n),teacher=int(a in 'BDT'),work=work,budget=budget,work_steps=budget//work,cpu_cap=seconds))
 if phase=='pilot':
  for seed in [34003,34004]:
   for a in 'ABCDST':append(17,a,seed,3,400)
   for a in 'AB':append(17,a,seed,3,400,True)
  for n in (8,12,24):
   for a in ARMS:append(n,a,34003,3,180)
 elif phase=='dev':
  for n in NGRID:
   for a in ARMS:
    for k in range(4):
     for seed in (35001,35002,35003):append(n,a,seed,k,3000)
 elif phase=='confirm':
  for n in NGRID:
   for a in ARMS:
    for seed in range(36001,36021):append(n,a,seed,-1,3000)
 elif phase=='controls':
  for a in 'STAB':
   for seed in range(36001,36021):append(17,a,seed,-1,3000,a in 'AB')
 else:raise ValueError(phase)
 return rows
def target():
 cache=OUT/'e5.npy'
 if not cache.exists():raise RuntimeError('prepare once in a fresh output folder')
 meta=load(OUT/'target.json')
 assert sha(cache)==meta['sha'] and meta['code']==stamp()
 return np.load(cache,allow_pickle=False)
def stamp():
 return hashlib.sha256(''.join(sha(ROOT/f) for f in ('graph.py','train.py','tape.cpp','runner.py')).encode()).hexdigest()
def prepare():
 OUT.mkdir(parents=True,exist_ok=True)
 assert not (OUT/'e5.npy').exists()
 st=time.process_time();q=teach();cpu=time.process_time()-st
 np.save(OUT/'e5.npy',q)
 dump(OUT/'target.json',dict(code=stamp(),sha=sha(OUT/'e5.npy'),cpu=cpu,ix=IX.tolist(),teacher='E5/d40',anchor_error=audit()))
def getrows(phase):
 rows=init_plan(phase)
 with (ROOT/'plans'/(phase+'.csv')).open() as f:
  assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in rows]
 return rows
def path(r):return OUT/r['phase']/('%04d'%r['index'])
def finish_train(r,k):
 folder=path(r);folder.mkdir(parents=True,exist_ok=False)
 seed=r['seed'];g=Graph(r['n'],r['arm'],seed,bool(r['dense']))
 gain,lr=config(k)
 p=g.start(seed,gain);p0=p.copy();build()
 lam=1. if r['teacher'] else 0.
 K=target() if lam else None
 assert g.p==r['params'] and r['work']==cost(g,bool(lam))['work']
 bt=trial()
 m=v=0.;cpu=0.;wall=0.;history=[];states={};stats={}
 def save(kind,step,p,sec):
  states[kind]=p.copy()
  stats[kind]=dict(steps=step,cpu=sec,proxy=step*r['work'])
 assert r['work_steps']>0
 for j in range(1,r['steps']+1):
  start=time.process_time();ts=time.monotonic()
  val,gr,ce,dist=fg(g,p,bt,K,lam)
  norm=float(np.linalg.norm(gr));gr/=max(1,norm)
  m=.9*m+.1*gr;v=.999*v+.001*gr**2
  update=lr*m/(1-.9**j)/(np.sqrt(v/(1-.999**j))+1e-8)
  new=p-update
  dt=time.process_time()-start;wall+=time.monotonic()-ts
  if cpu+dt>r['cpu_cap'] and 'cpu' not in states:save('cpu',j-1,p,cpu)
  p=new;cpu+=dt
  if j==r['work_steps']:save('work',j,p,cpu)
  if j==1 or j%50==0 or j==r['steps']:
   history.append(dict(step=j,ce=ce,gram=dist,total=val,grad_norm=norm,nz=int(np.count_nonzero(gr)),cpu=cpu))
  if not np.isfinite(p).all():raise FloatingPointError()
 save('step',r['steps'],p,cpu)
 np.savez(folder/'params.npz',initial=p0,**states)
 rows=[]
 for kind,pp in states.items():
  for delay in ((40,) if r['phase']=='dev' else (40,*OOD)):
   rows.extend(dict(endpoint=kind,**z) for z in score(g,pp,delay))
  if kind=='step' and r['phase']!='dev':
   rows.extend(dict(endpoint='fine',**z) for z in score(g,pp,40,.2))
 write_csv(folder/'history.csv',history);write_csv(folder/'trials.csv',rows)
 final=fg(g,p,bt,K,lam,True)
 rec=dict(row=r,k=k,gain=gain,lr=lr,lam=lam,init=digest(p0),graph=g.graph_sha,ops=g.count.tolist(),ledger=cost(g,bool(lam)),
  code=stamp(),cpu=cpu,wall=wall,endpoints=stats,first=history[0]['total'],final=final,first_nz=history[0]['nz'],
  python=platform.python_version(),numpy=np.__version__,hashes={f:sha(folder/f) for f in ('history.csv','params.npz','trials.csv')})
 dump(folder/'done.json',rec)
 print(r['index'],r['arm'],g.p,'cpu',round(cpu,1),'loss',round(rec['first'],3),round(final,3),
   [(kind,sum(z['strict'] for z in rows if z['endpoint']==kind and z['delay']==40)) for kind in states],flush=True)
def pilot_worker(r):finish_train(r,r['k'])
if __name__=='__main__':
 if sys.argv[1]=='plans':
  folder=ROOT/'plans';folder.mkdir(exist_ok=False)
  for phase in ('pilot','dev','confirm','controls'):
   rs=init_plan(phase);write_csv(folder/(phase+'.csv'),rs);print(phase,len(rs))
 elif sys.argv[1]=='prepare':prepare()
 elif sys.argv[1]=='pilot':
  with ProcessPoolExecutor(max_workers=4) as pool:list(pool.map(pilot_worker,getrows('pilot')))
 elif sys.argv[1]=='run':
  phase=sys.argv[2];i=int(sys.argv[3]);assert i>=0
  r=getrows(phase)[i]
  if phase!='pilot':assert os.environ.get('SCALE_FORMAL')=='YES'
  if r['k']==-1:
   from analyze import resolve
   k=resolve(r)
  else:k=r['k']
  finish_train(r,k)
 else:raise ValueError('plans, prepare, pilot, run PHASE INDEX')
