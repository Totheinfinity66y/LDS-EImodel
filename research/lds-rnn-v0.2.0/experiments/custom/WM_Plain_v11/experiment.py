"""Portable NumPy audit. No compiler, optimizer or scheduler invoked."""
from fit import *
from census import rank
import csv
def replay(g,w):
 u,t,*_=trial(40)
 x=np.zeros((24,17));z=[]
 for v in u:
  dx,y=g.forward(x,v.T,w)
  z.append(y);x+=dx
 z=np.array(z)
 assert np.isfinite(z).all()
 ok,_=events(z[t:],np.arange(24))
 return int((ok & (z[96:t].argmax(2)==6).all(0)).sum())
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--config',type=Path,required=True)
 parser.add_argument('--output',type=Path,required=True)
 a=parser.parse_args();c=load(a.config);o=a.output
 assert c['mode']=='frozen_audit'
 for line in (BASE/'SHA256SUMS').read_text().splitlines():
  h,k=line.split('  ',1)
  assert sha(BASE/k)==h,k
 gold={(r['arm'],int(r['seed'])):r for r in csv.DictReader((BASE/'data/locked/joint/summary.csv').open())}
 weights=np.load(BASE/'data/students.npz')
 result=dict(mode='frozen_replay',delay=40,dt=1,local_rank={},strict={},checked=len(gold))
 for arm in c['arms']:
  g=spec(arm,43001)[0]
  assert g.n==17 and g.p==36
  result['local_rank'][arm]=rank(g)[0]
  assert result['local_rank'][arm]==36
  for s in c['seeds']:
   k=arm+str(s);w=weights['locked_joint_'+k+'_work']
   n=replay(g,w);result['strict'][k]=n
   assert n==int(gold[arm,s]['d40']) and int(gold[arm,s]['cost'])<=sum(c['budget'])
 assert len(result['strict'])==12
 (o/'metrics').mkdir(parents=True,exist_ok=True)
 dump(o/'metrics/audit.json',result)
 dump(o/'config_snapshot.json',c)
 print(json.dumps(result))
if __name__=='__main__':main()
