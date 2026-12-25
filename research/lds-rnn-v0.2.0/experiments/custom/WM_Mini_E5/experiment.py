"""Manager entry defaults to rechecking the nominated checkpoint; --full refits all."""
from reprobe import *
import argparse
def audit(dst):
 src=Path(__file__).resolve().parent/'data'
 p=np.load(src/'S17T.npz');m=Transient(*p['design']);m.prep();m.A=p['A'];m.W=p['W'];m.O=p['O']
 Y=np.load(src/'S17T_roots.npz')['roots']
 assert Y.shape==(24,17) and pdist(Y).min()>.49
 alpha=max(np.linalg.eigvals(jac(m,y)).real.max() for y in Y)
 err=abs(m.field(Y,None,False)).max()
 assert alpha<0 and err<1e-9
 ids=np.arange(24)
 assert memory(m.mem(Y),ids).all()
 x,_=encode(m);x,q=delay(m,x,40)
 assert q.all() and np.linalg.norm(x-Y,axis=1).max()<1e-5
 Z=goX(m,x)
 z=m.read(Z.reshape(-1,17)).reshape(len(Z),24,7)
 assert events(z,ids)[0].all() and events(z[::10],ids)[0].all()
 extras=json.loads((src/'S17T_extras.json').read_text())['points']
 stable=[]
 for a in extras:
  y=np.array(a['x'])
  assert abs(m.field(y[None,:],None,False)).max()<1e-8 and max(np.linalg.eigvals(jac(m,y)).real)<0
  if not any(np.linalg.norm(y-r)<1e-6 for r in stable):stable.append(y)
 assert len(stable)==25
 report=dict(stable_task=24,unique_corners=len(stable),max_alpha=float(alpha),residual=float(err),d40=24,first_onset=events(z,ids)[1][0].tolist())
 (dst/'audit.json').write_text(json.dumps(report,indent=2))
 print('AUDIT_OK',report,flush=True)
def main():
 ag=argparse.ArgumentParser();ag.add_argument('--config',type=Path);ag.add_argument('--output',type=Path,required=True);ag.add_argument('--full',action='store_true')
 a=ag.parse_args();dst=a.output/'metrics';dst.mkdir(exist_ok=True,parents=True)
 if a.full or (a.config and json.loads(a.config.read_text(encoding='utf-8-sig'))['mode']=='full'):
  if any(dst.glob('S*.npz')):raise ValueError('Use a fresh run')
  X=teacher()
  for tag in ['E5',*designs,'S17R','S17T']:evaluate(tag,X,dst)
  for tag in ['S17','S17R','S17T']:extra(dst,tag)
  for tag in ['S17R','S17T']:survey(dst,tag)
  reprobe(dst)
 else:audit(dst)
if __name__=='__main__':main()
