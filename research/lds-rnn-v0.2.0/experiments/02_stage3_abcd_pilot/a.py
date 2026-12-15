import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'compression'))
from train import *
import contextlib,io
ctx={};nb=json.load(open(OUT/'source/R4_EI_integrated_rerun.ipynb'))
with contextlib.redirect_stdout(io.StringIO()):
 for i in [2,4,6,9]:exec(''.join(nb['cells'][i]['source']),ctx)
p=np.load(OUT/'students.npz'); J,B,b=[p[k] for k in ['Dale_J','B','Dale_b']];d=np.load(OUT/'source/decompression_weights.npz')['A_C'];dj,db=d[:,:136],d[:,136]; t=np.arange(0,120.01,.4)
def cascade(z,amp=22,duration=16):
 X=np.zeros((len(z),len(t),136));v=np.zeros((len(z),136));v[:,:6]=amp*z[:,:6];v[:,132:136]=amp*z[:,6:10]
 for k,tt in enumerate(t[:-1]):
  u=v if tt<duration else 0.;X[:,k+1]=ctx['rk'](X[:,k],lambda x:ctx['field'](x,x@dj.T+db+u),.4)
 return X
rows={}
for name,rep,jit,noise,delay in [('standard',1,False,0,40),('jitter',10,True,.025,100),('long_delay',1,False,0,400)]:
 tc,u,ids,st,en=inputs(902,repeat=rep,jitter=jit,noise=noise,delay=delay);x=simulate(J,B,u,b);z=x[:,-1];y=cascade(z);pred,ev=ctx['decode'](y);ok=(pred==SEQ[ids]); raw=y[:,:,:66].reshape(len(z),len(t),11,6).sum(2);seq=[]
 for a in raw:
  lst=[];last=-1
  for v in a:
   j=v.argmax();s=v.max()
   if s>.32 and s-np.partition(v,-2)[-2]>.08 and j!=last:lst.append(int(j));last=j
  seq.append(lst)
 rows[name]={'n':len(z),'compression':int(good(z,ids).sum()),'dec_exact':int(ok.all(1).sum()),'position':int(ok.sum()),'shared_winner_exact':int(sum(v==list(q) for v,q in zip(seq,SEQ[ids]))),'event_median':np.median(t[ev],axis=0).tolist()};print(name,rows[name],flush=True)
 if name=='standard':np.savez('../teachers.npz',ct=tc,cx=x,cu=u,dt=t,dx=y,raw=raw,events=ev,ids=ids)
json.dump(rows,open('../a_results.json','w'),indent=2)
