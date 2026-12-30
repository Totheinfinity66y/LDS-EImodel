"""Strict ledger checks, development-only search, and seed-paired summaries."""
from runner import *
from collections import defaultdict
def read_trials(f):
 with f.open() as stream:return list(csv.DictReader(stream))
def family(a):return 'plain' if a in 'AB' else 'structured'
def resolve(r):
 lock=load(OUT/'lock.json')
 assert lock['code']==stamp() and lock['dev']==devhash()
 return lock['selected'][str(r['n'])][family(r['arm'])]
@lru_cache(None)
def devhash():return hashlib.sha256(''.join(sha(path(r)/'done.json') for r in getrows('dev')).encode()).hexdigest()
def records(phase):
 slots={};rows=[]
 for r in getrows(phase):
  base=path(r);rec=load(base/'done.json')
  assert rec['row']==r and rec['code']==stamp() and rec['k']==(r['k'] if r['k']>=0 else resolve(r))
  assert rec['ledger']['work']==r['work'] and rec['endpoints']['work']['steps']==r['work_steps']
  for name in ('trials.csv','history.csv','params.npz'):assert sha(base/name)==rec['hashes'][name]
  with np.load(base/'params.npz') as weights:
   assert digest(weights['initial'])==rec['init']
   assert all(p.shape==(r['params'],) and np.isfinite(p).all() for p in weights.values())
  key=(r['n'],r['seed'],r['dense'],family(r['arm']),r['k'])
  assert slots.setdefault(key,rec['init'])==rec['init']
  tr=read_trials(base/'trials.csv')
  for end,stats in rec['endpoints'].items():
   filt=[z for z in tr if z['endpoint']==end]
   ix={(int(z['delay']),int(z['trial'])) for z in filt}
   assert ix==set(__import__('itertools').product([40] if phase=='dev' else [40,*OOD],range(24))) and len(filt)==len(ix)
   def total(col,seen=True):return sum(int(z[col]) for z in filt if (int(z['delay'])==40)==seen)
   if end=='work':assert stats['proxy']<=r['budget']<stats['proxy']+r['work']
   if end=='cpu':assert stats['cpu']<=r['cpu_cap']
   a=r['arm']+('dense' if r['dense'] else '')
   rows.append(dict(n=r['n'],arm=a,seed=r['seed'],k=rec['k'],endpoint=end,params=r['params'],steps=stats['steps'],
        proxy=stats['proxy'],cpu=stats['cpu'],frac=stats['cpu']/r['cpu_cap'] if end=='cpu' else stats['proxy']/r['budget'] if end=='work' else 1.,
        strict40=total('strict'),pass40=int(total('strict')==24),event40=total('event'),four40=total('four'),quiet40=total('quiet'),
        long=total('strict',False) if phase!='dev' else '',fine40=sum(int(z['strict']) for z in tr if z['endpoint']=='fine') if end=='step' and phase!='dev' else '',
        initial_nz=rec['first_nz'],initial_hash=rec['init'],final_loss=rec['final']))
 return rows
def lock_params(rows,dst):
 selected={};stats=[];passed=True
 for n in NGRID:
  selected[str(n)]={}
  for fam,pair in [('plain','AB'),('structured','CD')]:
   choices=[]
   for k in range(4):
    q=[z for z in rows if z['n']==n and z['arm'] in pair and z['k']==k]
    def get(end,col):return sum(z[col] for z in q if z['endpoint']==end)
    vals=[get('work','pass40'),get('work','strict40'),get('step','strict40'),get('work','four40')]
    stats.append(dict(n=n,family=fam,k=k,work_pass=vals[0],work_correct=vals[1],step_correct=vals[2],work_four=vals[3]))
    choices.append((*vals,-k))
   chosen=-max(choices)[-1];selected[str(n)][fam]=chosen
   if n==17:
    for a in pair:
     count=sum(z['pass40'] for z in rows if z['n']==17 and z['arm']==a and z['k']==chosen and z['endpoint']=='work')
     passed=passed and count>=2
 write_csv(dst/'selection.csv',stats)
 if not passed:print('STOP. N17 acquisition gate failed. No lock.');return
 assert not (OUT/'lock.json').exists()
 dump(OUT/'lock.json',dict(code=stamp(),dev=devhash(),selected=selected))
def contrasts(rows):
 # CI across seeded runs, never across repeated delays.
 rng=np.random.default_rng(718)
 result=[]
 for n in NGRID:
  for endpoint in ('work','step','cpu'):
   d={a:sorted([z for z in rows if z['n']==n and z['arm']==a and z['endpoint']==endpoint],key=lambda r:r['seed']) for a in ARMS}
   if any(len(d[a])!=20 for a in ARMS):continue
   if min(r['frac'] for g in d.values() for r in g)<.95:continue
   assert all([z['seed'] for z in d[a]]==list(range(36001,36021)) for a in ARMS)
   for metric,denom in [('pass40',1),('strict40',24),('long',168)]:
    a,b,c,dd=[np.array([r[metric]/denom for r in d[g]]) for g in ARMS]
    for label,delta in [('C-A',c-a),('B-A',b-a),('D-C',dd-c),('interaction',dd-c-b+a),('D-A',dd-a)]:
     lo,hi=np.quantile(rng.choice(delta,(20000,20)).mean(1),[.025,.975])
     result.append(dict(n=n,endpoint=endpoint,metric=metric,contrast=label,delta=delta.mean(),lo=lo,hi=hi,
       eligible_long=int(metric!='long' or all(sum(z['pass40'] for z in d[g])>=16 for g in ARMS))))
 return result
def main(phase):
 rows=records(phase);dst=OUT/('analysis_'+phase);dst.mkdir(exist_ok=False)
 write_csv(dst/'summary.csv',rows)
 if phase=='dev':lock_params(rows,dst)
 if phase=='confirm':
  cc=contrasts(rows)
  if cc:write_csv(dst/'effects.csv',cc)
 print(phase,len(rows),'endpoint records')
if __name__=='__main__':main(sys.argv[1])
