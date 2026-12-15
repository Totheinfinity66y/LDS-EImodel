import os,sys,json,time
os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
import numpy as np,torch
from torch import nn
import torch.nn.functional as F
from itertools import product
from pathlib import Path
torch.set_num_threads(1)
base=Path(__file__).resolve().parent
cond=np.array(list(product(range(6),[-1,1],[1,2]))); seq=np.array([[l,(l+d)%6,(l+d+d*s)%6,(l+2*d+d*s)%6] for l,d,s in cond]); labels=np.c_[cond[:,0],(cond[:,1]+1)//2,cond[:,2]-1]
T=np.load(base/'teachers.npz'); cx=T['cx']; dx=T['dx']; ev=T['events']; ct=T['ct']; dt=T['dt']
# Compact-time pilot: teacher trajectories resampled by phase, not fed into student.
# Inputs: 4 pulses, variable gaps; one retrieval pulse, no rank input.
def dataset(seed,repeat=1,jitter=False,delay=8,hints=False):
 rng=np.random.default_rng(seed);ids=np.tile(np.arange(24),repeat);m=len(ids);starts=[];ends=[];go=[]
 for i in ids:
  ln=rng.integers(4,7,4) if jitter else np.full(4,5);gp=rng.integers(1,4,3) if jitter else np.full(3,2);st=np.r_[0,np.cumsum(ln[:-1]+gp)];en=st+ln;starts.append(st);ends.append(en);go.append(en[-1]+(rng.integers(max(3,delay-3),delay+4) if jitter else delay))
 tt=max(go)+24;u=np.zeros((tt,m,7),np.float32);y=np.zeros((tt,m,6),np.float32);rank=np.full((tt,m),-1,int);mask=np.zeros((tt,m,3),np.float32);hC=np.zeros((tt,m,56),np.float32);hD=np.zeros((tt,m,136),np.float32);mc=np.zeros((tt,m),np.float32);md=mc.copy()
 for j,i in enumerate(ids):
  st,en,g=starts[j],ends[j],go[j]
  for k in range(4):
   u[st[k]:en[k],j,seq[i,k]]=rng.uniform(.85,1.15) if jitter else 1
   if k<3:mask[en[k]:g,j,k]=1
  if jitter:u[:en[-1],j,:6]+=rng.uniform(0,.025,(en[-1],6))
  u[g:g+3,j,6]=1
  # fixed output targets only, no per-position switching input. final output silence.
  for k in range(4):
   a=g+2+5*k; y[a:a+4,j,seq[i,k]]=1;rank[a:a+4,j]=k
  if hints:
   # actual teacher compressor states, time warp phase durations incl delay
   knots=np.r_[st,en[-1],g]; orig=np.r_[0,26,52,78,96,ct[-1]]
   ix=np.searchsorted(ct,np.interp(np.arange(g),knots,orig));hC[:g,j]=cx[i,ix];mc[:g,j]=1
   # align autonomous teacher event times with target window centers, resample full 136d dynamics
   kx=np.r_[0,4,9,14,19,23];ky=np.r_[0,dt[ev[i]],dt[ev[i,-1]]+5];di=np.searchsorted(dt,np.interp(np.arange(24),kx,ky));hD[g:g+24,j]=dx[i,di];md[g:g+24,j]=1
 def f(x):return torch.tensor(x)
 return tuple(map(f,[u,y,rank,mask,labels[ids],hC,hD,mc,md,np.array(go),ids]))
class Net(nn.Module):
 def __init__(self,n,seed):
  super().__init__();torch.manual_seed(seed);self.n=n;ne=int(n*.8);s=torch.ones(n);s[ne:]=-1;self.register_buffer('sign',s)
  # balanced initial column population magnitudes; unconstrained effective sign via softplus
  magn=torch.exp(torch.randn(n,n)*.85)*.30;magn[:,ne:]*=magn[:,:ne].sum(1,keepdim=True)/magn[:,ne:].sum(1,keepdim=True);self.raw=nn.Parameter(torch.log(torch.expm1(magn)));self.bias=nn.Parameter(torch.full((n,),-1.));self.inp=nn.Linear(7,n,bias=False);self.out=nn.Linear(n,6);self.lds=nn.Linear(n,10);self.hc=nn.Linear(n,56);self.hd=nn.Linear(n,136)
  with torch.no_grad():self.inp.weight.mul_(12);self.out.bias.fill_(-2)
 def forward(self,u):
  w=F.softplus(self.raw)*self.sign;r=torch.zeros(u.shape[1],self.n);inp=self.inp(u);rs=[]
  for x in inp.unbind(0):
   # WC form with refractory factor, r in [0,.5] by integration, no clipping
   q=torch.sigmoid((r-.18)@w.T+self.bias+x);r=r+.65*(-r+(1-r)*q);rs.append(r)
  r=torch.stack(rs);return r,self.out(r*2),self.lds(r*2)
def evaluate(model,data):
 u,y,rank,mask,lab,hc,hd,mc,md,go,ids=data
 with torch.no_grad():r,o,l=model(u);a=o.sigmoid().numpy();r=r.numpy();l=l.numpy();go=go.numpy();ids=ids.numpy();pred=[];events=[];quiet=[];lds=[];drift=[]
 for j,i in enumerate(ids):
  g=go[j];pred.append([a[g+2+5*k:g+6+5*k,j].mean(0).argmax() for k in range(4)]);ev=[];last=-1
  for v in a[g:,j]:
   p=v.argmax();new=int(p) if v[p]>.5 and v[p]-np.partition(v,-2)[-2]>.1 else -1
   if new>=0 and new!=last:ev.append(new)
   last=new
  events.append(ev);quiet.append((a[:g,j].max()<.5));lds.append([l[g-1,j,:6].argmax(),l[g-1,j,6:8].argmax(),l[g-1,j,8:].argmax()]);drift.append(np.linalg.norm(r[g-1,j]-r[g-2,j])/np.sqrt(model.n))
 ok=np.array(pred)==seq[ids];ls=np.array(lds)==labels[ids]
 return dict(n=len(ids),slot_exact=int(ok.all(1).sum()),position=int(ok.sum()),event_exact=int(sum(v==list(seq[i]) for v,i in zip(events,ids))),quiet=int(sum(quiet)),lds=int(ls.all(1).sum()),lds_factor=ls.sum(0).tolist(),delay_drift=float(np.mean(drift)),example_events=events[:4])
def run(group,epochs,seed=42,n=128):
 model=Net(n,seed);opt=torch.optim.Adam(model.parameters(),lr=.004);log=[];start=time.time();standard=dataset(0);test=dataset(912,repeat=4,jitter=True,delay=12);long=dataset(913,delay=40)
 for ep in range(1,epochs+1):
  u,y,rank,mask,lab,hc,hd,mc,md,go,ids=dataset(ep,repeat=1,jitter=(ep%3==0),delay=3 if ep<150 else 8,hints=group=='B');r,o,l=model(u)
  # emphasize active channels and event identity; still supervise silence
  weight=1+5*y;loss=(F.binary_cross_entropy_with_logits(o,y,reduction='none')*weight).mean();on=rank>=0;loss=loss+.6*F.cross_entropy(o[on],y[on].argmax(-1))
  if group in 'BC':
   for k,(a,b) in enumerate([(0,6),(6,8),(8,10)]):
    m=mask[:,:,k].bool();target=lab[:,k][None,:].expand_as(m);loss=loss+.35*F.cross_entropy(l[:,:,a:b][m],target[m])
  if group=='B':
   loss=loss+2*((model.hc(2*r)-hc).square().mean(-1)*mc).sum()/mc.sum()+.6*((model.hd(2*r)-hd).square().mean(-1)*md).sum()/md.sum()
  loss=loss+1e-5*(F.softplus(model.raw)**2).mean();opt.zero_grad();loss.backward();opt.step()
  if ep==1 or ep%50==0 or ep==epochs:
   s=evaluate(model,standard);log.append(dict(epoch=ep,loss=loss.item(),**s));print(group,ep,round(loss.item(),4),s['slot_exact'],s['event_exact'],s['lds'],flush=True)
 result=dict(group=group,epochs=epochs,seed=seed,n=n,standard=evaluate(model,standard),jitter=evaluate(model,test),long_delay=evaluate(model,long),seconds=time.time()-start,history=log)
 torch.save(model.state_dict(),base/f'{group}_weights.pt');json.dump(result,open(base/f'{group}_results.json','w'),indent=2);print(json.dumps({k:v for k,v in result.items() if k!='history'}),flush=True)
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),42,128)
