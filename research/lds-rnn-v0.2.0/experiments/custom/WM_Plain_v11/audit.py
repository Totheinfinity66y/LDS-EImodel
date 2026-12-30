from fit import *
from census import rank
from itertools import permutations,product
import csv
def audit():
 print('rank',rank(Ordinary(0,(35.,2.))))
 bt=data();K=teach()
 for a in ('A','B','C','D','hashA','hashB'):
  g,p,sc=spec(a,41009);v=np.random.default_rng(500).normal(size=36);v/=np.linalg.norm(v)
  l=.2 if a.endswith(('B','D')) else 0
  f=lambda p:fg(g,p,bt,K,l)
  val,r,*_=f(p)
  fd=(f(p+1e-5*v)[0]-f(p-1e-5*v)[0])/2e-5
  err=abs(fd-r@v)/max(1,abs(fd))
  print('check',a,g.p,np.count_nonzero(r),err)
  assert err<1e-5
  if a=='A':
   b1=fg(g,p,data(one=True),None,0.)
   print('symmetry',abs(b1[0]-val),abs(b1[1]-r).max())
   assert np.allclose(b1[1],r)
def collection(path):
 results=[]
 for file in sorted(path.glob('*/done.json')):
  d=load(file);c=d['config'];a=c['arm'];s=c['seed'];g,p,_=spec(a,s,c['noise'])
  assert d['initial']==digest(p) and d['graph']==g.graph_sha
  for f,h in d['hashes'].items():assert sha(file.parent/f)==h
  with (file.parent/'trials.csv').open() as f: tr=list(csv.DictReader(f))
  for label,q in d['checkpoints'].items():
   z=[i for i in tr if i['endpoint']==label]
   def count(de,dt=1,key='strict'):
    v=[int(i[key]) for i in z if int(i['delay'])==de and float(i['dt'])==dt]
    if not v:return ''
    assert len(v)==24
    return sum(v)
   m={f'd{de}':count(de) for de in (40,20,38,42,44,60,80,100,400,1000)}
   results.append(dict(arm=a,seed=s,endpoint=label,**q,fine=count(40,.2),quiet=count(40,1,'quiet'),events=count(40,1,'event'),initial=sum(int(i['strict']) for i in tr if i['endpoint']=='initial'),last=sum(int(i['strict']) for i in tr if i['endpoint']=='last_call'),**m))
 write_csv(path/'summary.csv',results)
def extra(path):
 distinct=set(map(tuple,seq))
 new=np.array([i for i in permutations(range(6),4) if i not in distinct])
 repeats=np.array([i for i in product(range(6),repeat=4) if len(set(i))<4 and all(b!=a for a,b in zip(i,i[1:]))])
 rows=[]
 for folder in sorted(path.glob('??????')):
  if not folder.is_dir():continue
  a=folder.name[0];s=int(folder.name[1:])
  g=spec(a,s)[0];p=np.load(folder/'weights.npz')['work']
  for name,yy in [('other',new),('repeat',repeats)]:
   n=0
   for j in range(0,len(yy),24):
    y=yy[j:j+24];U=np.zeros((257,7,len(y)));U[136:152,6]=1
    for k in range(4):U[k*26:k*26+18]=np.eye(7)[y[:,k]].T
    X,Z=run(g,p,U);pred=Z.argmax(1)
    for i,b in enumerate(pred[136:].T):
     events=b[(b!=6)&(b!=np.r_[6,b[:-1]])]
     n+=int(np.array_equal(events,y[i]) and (pred[96:136,i]==6).all())
   rows.append(dict(arm=a,seed=s,subset=name,total=len(yy),hits=n))
 write_csv(path/'other.csv',rows)
if __name__=='__main__':
 audit()
 for q in sys.argv[1:]:
  path=Path(q);collection(path)
  if path.name=='replicate':extra(path)
