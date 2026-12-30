"""Post hoc same-seed transfer. Never used to select training runs."""
from probe import *
def compare(seed,out):
 rows=getrows('pilot')
 def model(a):
  r=next(r for r in rows if r['n']==17 and r['arm']==a and r['seed']==seed)
  return np.load(path(r)/'params.npz')
 c=model('C');d=model('D')
 edits={'C':c['step'],'D':d['step'],'D_cpu':d['cpu']}
 for nm,sl in [('L',slice(0,3)),('D',slice(3,6)),('S',slice(6,9)),('encoding',slice(0,9)),('propagation',slice(9,27)),('readout',slice(27,36))]:
  for dest,src,label in [(d,c,'DtakesC'),(c,d,'CtakesD')]:
   pp=dest['step'].copy();pp[sl]=src['step'][sl];edits[label+nm]=pp
 g=Graph(17,'D',seed)
 for label,p in edits.items():
  U,t,*_=trial();X=run(g,p,U)[0][t].T
  m=unpack(p)
  from core import memory
  correct=memory(m.mem(X),np.arange(24))
  z=score(g,p,40)
  out.append(dict(seed=seed,model=label,memory=int(sum(correct)),recall=sum(i['strict'] for i in z),step1=sum(i['strict'] for i in z if i['trial']%2==0),step2=sum(i['strict'] for i in z if i['trial']%2),S1=float(X[0::2,4].mean()),S2=float(X[1::2,4].mean())))
if __name__=='__main__':
 out=[]
 for seed in (34003,34004):compare(seed,out)
 write_csv(OUT/'exchange.csv',out)
