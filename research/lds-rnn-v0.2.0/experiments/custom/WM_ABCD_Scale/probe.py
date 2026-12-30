"""Frozen within-student diagnostics. No training or change to saved checkpoints."""
from runner import *
from scipy.optimize import root
from scipy.spatial.distance import pdist
import student as st
def unpack(p):
 m=Transient(3,3,1,1);m.prep()
 m.A[:,:3]=p[:9].reshape(3,3);m.W[:2]=p[9:19].reshape(2,5)
 m.W[2,:4]=p[19:23];m.W[3,[0,1,2,4]]=p[23:27];m.O=p[27:].copy()
 assert np.array_equal(pack(m),p)
 return m
def probe(m,mode):
 # Always restore library functions even if a numerical test fails.
 orig=st.spatial
 try:
  if mode=='linear':
   proj=np.linalg.lstsq(gray,np.eye(6),rcond=None)[0]
   # Linear spatial estimate can be negative and the rational synapse could hit a pole.
   # Apply the linear change to the readout only, with no change to the dynamics.
   m.motor=lambda x:(x[...,5:].reshape(*x.shape[:-1],4,3)*m.sc)@proj
  if mode=='ungated':
   m.features=lambda x,go:st.Student.features(m,x,go)
  if mode in ('direction','step'):
   mem=m.mem
   def erased(x):
    y=mem(x);j=6 if mode=='direction' else 8
    y[:,j:j+2]=.25
    return y
   m.mem=erased
  U,t,*_=trial();x=np.zeros((24,17));quiet=np.ones(24,bool);z=[]
  for i,u in enumerate(U):
   if 96<=i<t:quiet&=m.read(x).argmax(1)==6
   if i>=t:z.append(m.read(x))
   x=x+m.field(x,u[:6].T,bool(u[6,0]))
  from core import events
  return int((quiet&events(np.array(z),np.arange(24))[0]).sum())
 finally:st.spatial=orig
def points(m,x):
 roots=[];stable=0;right=[];res=[]
 for z in x:
  def jac(y):
   v=np.eye(17)*1e-6
   return ((m.field(y+v,None,False)-m.field(y-v,None,False))/2e-6).T
  result=root(lambda y:m.field(y[None],None,False)[0],z,jac=jac,tol=1e-11)
  a=result.x;alpha=np.linalg.eigvals(jac(a)).real.max();err=abs(result.fun).max()
  if alpha<0 and err<1e-9:
   stable+=1
   if not any(np.linalg.norm(a-b)<1e-5 for b in roots):roots.append(a)
  right.append(alpha);res.append(err)
 return dict(stable_trials=stable,distinct_stable=len(roots),rightmost=max(right),residual=max(res))
def main():
 build();rows=[]
 for r in getrows('pilot'):
  folder=path(r);a=r['arm']
  if r['n']!=17:continue
  p=np.load(folder/'params.npz')
  g=Graph(17,a,r['seed'],bool(r['dense']))
  def precision(w):
   rr=score(g,w,40)
   return sum(z['strict'] for z in rr)
  row=dict(arm=a+('dense' if r['dense'] else ''),seed=r['seed'],initial=precision(p['initial']),final=precision(p['step']))
  vals=dict(reference='',ungated='',direction='',step='',linear='',stable_trials='',distinct_stable='',rightmost='',residual='')
  if a in 'CD':
   for k in ('reference','ungated','direction','step','linear'):vals[k]=probe(unpack(p['step']),k)
   assert vals['reference']==row['final']
   U,t,*_=trial();x=run(g,p['step'],U)[0][t].T
   vals.update(points(unpack(p['step']),x))
  rows.append(dict(**row,**vals))
 write_csv(OUT/'probes.csv',rows)
if __name__=='__main__':main()
