"""Exploratory diagnostic: refit only the readout on a frozen learned trajectory."""
from probe import *
from scipy.optimize import minimize
from core import events
def basis(m,X,kind):
 T,n,_=X.shape
 h=X[:,:,5:].reshape(T,n,4,3)*m.sc
 if kind=='untied':
  z=np.concatenate([h.reshape(T,n,12),np.ones((T,n,1))],2)
  return z
 if kind=='cubic':z=m.motor(X)
 else:z=h@np.linalg.lstsq(gray,np.eye(6),rcond=None)[0]
 b=np.zeros((T,n,7,9));b[:,:,:6,:4]=z.transpose(0,1,3,2);b[:,:,6,4:8]=z.sum(3);b[:,:,6,8]=1
 return b
def evaluate_readout(r):
 p=np.load(path(r)/'params.npz')['step']
 m=unpack(p);g=Graph(17,r['arm'],r['seed'])
 U,t,y,mask=trial()
 X=run(g,p,U)[0][:-1].transpose(0,2,1)
 one=np.eye(7)[y];mm=mask.reshape(-1,1,1)
 U2,t2,*_=trial(400);Z=run(g,p,U2)[0][:-1].transpose(0,2,1)
 rows=[]
 for kind in ('cubic','linear','untied'):
  A=basis(m,X,kind);B=basis(m,Z,kind);q=78 if kind=='untied' else 9
  def pred(a,w):
   if q==9:return a@w
   return np.concatenate([a@w.reshape(13,6),np.zeros((*a.shape[:2],1))],axis=-1)
  def loss(w):
   L=log_softmax(pred(A,w),axis=-1);d=(np.exp(L)-one)*mm
   grad=np.einsum('tncf,tnc->f',A,d) if q==9 else np.einsum('tnf,tnc->fc',A,d[:,:,:6]).ravel()
   return -(L*one*mm).sum()+.5e-5*w@w,grad+1e-5*w
  res=minimize(loss,np.zeros(q),jac=True,method='L-BFGS-B',options=dict(maxiter=1500,gtol=1e-8))
  def hits(a,k):
   zz=pred(a,res.x)
   return int(((zz[96:k].argmax(2)==6).all(0)&events(zz[k:],np.arange(24))[0]).sum())
  rows.append(dict(arm=r['arm'],seed=r['seed'],kind=kind,fit_params=q,loss=float(res.fun),converged=int(res.success),strict40=hits(A,t),strict400=hits(B,t2)))
 return rows
if __name__=='__main__':
 rows=[]
 for r in getrows('pilot'):
  if r['n']==17 and r['arm'] in 'CD':rows+=evaluate_readout(r)
 write_csv(OUT/'readout.csv',rows)
