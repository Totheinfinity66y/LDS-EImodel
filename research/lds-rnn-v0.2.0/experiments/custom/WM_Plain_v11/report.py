import csv
from joint import *
from audit import collection
from scipy.spatial.distance import pdist
def monitor(root):
 rows=[]
 for folder in sorted(root.glob('??????')):
  if not folder.is_dir():continue
  a=folder.name[0];s=int(folder.name[1:]);g=spec(a,s)[0];p=np.load(folder/'weights.npz')['work']
  U,t,*_=trial(1000);X=run(g,p,U)[0]
  def spread(z):return np.sqrt(((z-z.mean(1,keepdims=True))**2).sum()/24)
  base=spread(X[136])
  read=load(folder/'done.json')
  stats=[]
  for d in (40,60,80,100,400,1000):
   v=X[96+d]
   stats.extend([spread(v),float(np.min(pdist(v.T))),float(np.linalg.norm(v-X[95+d])/np.sqrt(24))])
  rows.append([a,s,*stats])
 with (root/'drift.csv').open('w') as f:
  w=csv.writer(f);w.writerow(['arm','seed']+[k+str(d) for d in (40,60,80,100,400,1000) for k in ('spread','min_dist','rms_step')]);w.writerows(rows)
def collect(base,root):
 rows=[]
 for folder in sorted(root.glob('??????')):
  if not folder.is_dir():continue
  r=load(folder/'done.json');b=load(base/folder.name/'done.json');g,p,_=spec(r['arm'],r['seed'])
  for fn,dig in r['hashes'].items():assert sha(folder/fn)==dig
  assert b['graph']==g.graph_sha and digest(p)==b['initial']
  work=b['checkpoints']['work'];stats=dict(arm=r['arm'],seed=r['seed'],cpu=work['cpu']+r['cpu'],cost=work['cost']+r['cost'],base_calls=work['used'],refine_calls=r['used'],max_abs=r['max_abs'])
  with open(folder/'trials.csv') as f:rr=list(csv.DictReader(f))
  for dt,de in sorted(set((float(z['dt']),int(z['delay'])) for z in rr)):
   sel=[int(z['strict']) for z in rr if int(z['delay'])==de and float(z['dt'])==dt]
   assert len(sel)==24
   stats['d'+str(de) if dt==1 else 'dt'+str(dt)]=sum(sel)
  rows.append(stats)
 write_csv(root/'summary.csv',rows)
 for a in 'ABCD':
  q=[z for z in rows if z['arm']==a]
  print(a,len(q),round(np.mean([z['cpu'] for z in q]),3),round(np.mean([z['cost'] for z in q])/1e9,3),{k:sum(y[k] for y in q) for k in q[0] if k.startswith('d')},flush=True)
def report(folder):
 for n in ('check','replicate','locked/base'):
  p=folder/n
  if not (p/'summary.csv').exists():collection(p)
 for b,f in [('replicate','cal'),('replicate','joint'),('locked/base','locked/joint')]:
  print(f);collect(folder/b,folder/f);monitor(folder/f)
if __name__=='__main__':report(Path(sys.argv[1]))
