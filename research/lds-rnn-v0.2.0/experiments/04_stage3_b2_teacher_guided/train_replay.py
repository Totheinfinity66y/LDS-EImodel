import os
for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS']:os.environ[k]='1'
import numpy as np, torch, json, argparse,time
from torch import nn
from torch.nn import functional as F
from itertools import product
from pathlib import Path
torch.set_num_threads(1)
COND=np.array(list(product(range(6),[-1,1],[1,2]))); L=np.c_[COND[:,0],(COND[:,1]+1)//2,COND[:,2]-1]; S=np.array([[l,(l+d)%6,(l+d+d*s)%6,(l+2*d+d*s)%6] for l,d,s in COND])
# 0 dec, 1 comp, 2 joint. 17 inputs; 6 position outputs + fixed zero-logit blank.
def data(ids,tasks,seed,delay=8,jitter=True):
 rng=np.random.default_rng(seed);ids=np.array(ids);tasks=np.array(tasks);B=len(ids);T=45+delay+27;u=np.zeros((T,B,17),np.float32);y=np.full((T,B),6);v=np.zeros((T,B),bool);m=np.zeros((T,B,3),bool);go=[]
 for j,(i,t) in enumerate(zip(ids,tasks)):
  ln=rng.integers(4,7,4) if jitter else np.full(4,5);gp=rng.integers(1,4,3) if jitter else np.full(3,2);st=np.r_[0,np.cumsum(ln[:-1]+gp)];en=st+ln;end=int(ln[0] if t==0 else en[-1]);g=end+(int(rng.integers(max(2,delay-3),delay+4)) if jitter else delay);go.append(g);v[:g+(0 if t==1 else 27),j]=1
  if t==0:
   u[:end,j,[6+L[i,0],12+L[i,1],14+L[i,2]]]=1;m[end:g,j]=1
  else:
   for k in range(4):
    u[st[k]:en[k],j,S[i,k]]=rng.uniform(.85,1.15) if jitter else 1
    if k<3:m[en[k]:g,j,k]=1
   if jitter:u[:end,j,:6]+=rng.uniform(0,.025,(end,6))
  if t!=1:
   u[g:g+3,j,16]=1
   for k in range(4):y[g+2+5*k:g+6+5*k,j]=S[i,k]
 T=max(g+(0 if t==1 else 27) for g,t in zip(go,tasks));return tuple(torch.from_numpy(a) for a in (u[:T],y[:T],v[:T],m[:T],L[ids],np.array(go),ids,tasks))
class Net(nn.Module):
 def __init__(self,n,seed):
  super().__init__();torch.manual_seed(seed);self.n=n;ne=int(n*.8);s=torch.ones(n);s[ne:]=-1;self.register_buffer('sign',s);magn=torch.exp(torch.randn(n,n)*.85)*.30;magn[:,ne:]*=magn[:,:ne].sum(1,keepdim=True)/magn[:,ne:].sum(1,keepdim=True);self.raw=nn.Parameter(torch.log(torch.expm1(magn)));self.bias=nn.Parameter(torch.full((n,),-1.));self.inp=nn.Linear(17,n,bias=False);self.out=nn.Linear(n,6);self.lds=nn.Linear(n,10)
  with torch.no_grad():self.inp.weight.mul_(18);self.out.bias.fill_(-1)
 def forward(self,u):
  w=F.softplus(self.raw)*self.sign;r=u.new_zeros(u.shape[1],self.n);rs=[]
  for x in self.inp(u).unbind(0):
   q=torch.sigmoid((r-.18)@w.T+self.bias+x);r=r+.45*(-r+(1-r)*q);rs.append(r)
  r=torch.stack(rs);o=self.out(2*r);return r,torch.cat([o,torch.zeros_like(o[...,:1])],-1),self.lds(2*r)
def lossfn(net,b):
 u,y,v,m,lab,*_=b;r,o,l=net(u);on=y<6;off=v&~on;loss=.7*F.cross_entropy(o[off],y[off])
 if on.any():loss=loss+F.cross_entropy(o[on],y[on])
 for k,(a,z) in enumerate([(0,6),(6,8),(8,10)]):
  mask=m[:,:,k];loss=loss+.45*F.cross_entropy(l[:,:,a:z][mask],lab[:,k][None,:].expand_as(mask)[mask])
 return loss+1e-5*F.softplus(net.raw).square().mean()
@torch.no_grad()
def evaluate(net,ids,seed,delay=8,jitter=True,repeat=2):
 b=data(np.tile(ids,3*repeat),np.repeat(np.arange(3),len(ids)*repeat),seed,delay,jitter);u,y,v,m,lab,go,ids,tasks=b;r,o,l=net(u);p=o.softmax(-1).numpy();l=l.numpy();r=r.numpy();res={}
 for t in range(3):
  ix=np.where(tasks.numpy()==t)[0];res[str(t)]=a=dict(n=len(ix),lds=0,factor=[0,0,0],slot=0,event=0,position=0,quiet=0,drift=0.)
  for j in ix:
   g=int(go[j]);i=int(ids[j]);ok=np.array([l[g-1,j,:6].argmax(),l[g-1,j,6:8].argmax(),l[g-1,j,8:].argmax()])==L[i];a['lds']+=int(ok.all());a['factor']=(np.array(a['factor'])+ok).tolist();a['quiet']+=int(p[:g,j,:6].max()<.5);a['drift']+=float(np.sqrt(np.mean((r[g-1,j]-r[g-2,j])**2)))/len(ix)
   if t==1:continue
   good=np.array([p[g+2+5*k:g+6+5*k,j,:6].mean(0).argmax() for k in range(4)])==S[i];a['slot']+=int(good.all());a['position']+=int(good.sum());ev=[];last=-1
   for z in p[g:g+27,j]:
    c=int(z.argmax());new=c if c<6 and z[c]>.5 and z[c]-np.partition(z,-2)[-2]>.1 else -1
    if new>=0 and new!=last:ev.append(new)
    last=new
   a['event']+=int(ev==list(S[i]))
 return res

def run(fold,group,n,steps,seed):
 test=np.array([i for i,(l,d,s) in enumerate(COND) if l==(fold+2*((d+1)//2)+s-1)%6]);train=np.setdiff1d(np.arange(24),test);net=Net(n,seed);opt=torch.optim.Adam(net.parameters(),lr=.004);rng=np.random.default_rng(seed+fold+10);phase=0;passed=False;hist=[];start=time.time();best=-1;state=None;bestep=0
 for ep in range(1,steps+1):
  if group=='C1':phase=3;pr=[0,0,1]
  else:pr=[[.5,.5,0],[.4,.4,.2],[.25,.25,.5],[.2,.2,.6]][phase]
  num=len(train)*2;cnt=np.floor(np.array(pr)*num).astype(int);cnt[-1]+=num-cnt.sum();tasks=np.repeat(np.arange(3),cnt);ids=np.concatenate([np.resize(rng.permutation(train),c) for c in cnt]);perm=rng.permutation(num);delay=3 if ep<100 else int(rng.choice([5,8,12]));b=data(ids[perm],tasks[perm],ep+seed*10000,delay,ep%3!=0);loss=lossfn(net,b);opt.zero_grad();loss.backward();opt.step()
  if ep%100==0 or ep==steps:
   a=evaluate(net,train,100001+fold);score=a['2']['event']/a['2']['n']+.25*a['2']['slot']/a['2']['n'];hist.append(dict(ep=ep,phase=phase,loss=loss.item(),val=a));print(group,fold,ep,phase,a['0']['event'],a['1']['lds'],a['2']['event'],a['2']['slot'],flush=True)
   if group=='C2':
    gate=a['0']['event']/a['0']['n']>=.95 and a['1']['lds']/a['1']['n']>=.95
    if phase==0 and gate:phase=1;passed=True
    elif phase==0 and ep>=steps*.35:phase=1
    elif phase==1 and (gate or ep>=steps*.60):phase=2
    elif phase==2 and ep>=steps*.80:phase=3
    score+=.25*(a['0']['event']/a['0']['n']+a['1']['lds']/a['1']['n'])
   if (group=='C1' or phase>=2) and score>best:best=score;bestep=ep;state={k:v.detach().clone() for k,v in net.state_dict().items()}
 if state is not None:net.load_state_dict(state)
 res=dict(group=group,fold=fold,seed=seed,n=n,steps=steps,gate_passed=passed,best_epoch=bestep,train_ids=train.tolist(),test_ids=test.tolist(),history=hist)
 for name,ids,sd,delay,jit,rep in [('seen_standard',train,200001,8,False,1),('seen_jitter',train,200002,12,True,4),('seen_long',train,200003,40,False,1),('test_standard',test,300001,8,False,1),('test_jitter',test,300002,12,True,8),('test_long',test,300003,40,False,1)]:res[name]=evaluate(net,ids,sd+fold,delay,jit,rep)
 res['seconds']=time.time()-start;out=Path('results');out.mkdir(exist_ok=True);stem=f'{group}_fold{fold}_seed{seed}';torch.save(net.state_dict(),out/(stem+'.pt'));json.dump(res,open(out/(stem+'.json'),'w'),indent=2);print(stem,'DONE',res['seconds'],flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--fold',type=int,default=0);p.add_argument('--group',default='C2');p.add_argument('--n',type=int,default=64);p.add_argument('--steps',type=int,default=600);p.add_argument('--seed',type=int,default=42);a=p.parse_args();run(a.fold,a.group,a.n,a.steps,a.seed)
