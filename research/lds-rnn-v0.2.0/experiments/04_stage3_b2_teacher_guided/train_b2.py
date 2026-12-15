from train_replay import *
import sys
z=np.load(Path(__file__).parent/'teachers.npz');cx=z['cx'];dx=z['dx'];ct=z['ct'];dt=z['dt'];ev=z['events'];ids_all=np.arange(24)
def interp_trace(t,xx,tt):
 idx=np.searchsorted(tt,t,side='right')-1;idx=np.minimum(np.maximum(idx,0),len(tt)-2);f=(t-tt[idx])/(tt[idx+1]-tt[idx]);return xx[idx]*(1-f[:,None])+xx[idx+1]*f[:,None]
def hints(b):
 u,y,v,m,lab,go,ids,tasks=b;u=u.numpy();T,B,_=u.shape;hc=np.zeros((T,B,56),np.float32);hd=np.zeros((T,B,136),np.float32);mc=np.zeros((T,B),bool);md=mc.copy()
 for j,(i,t,g) in enumerate(zip(ids.tolist(),tasks.tolist(),go.tolist())):
  if t!=0:
   active=u[:,j,:6].max(-1)>.5;edge=np.diff(np.r_[False,active,False].astype(int));st=np.flatnonzero(edge==1);en=np.flatnonzero(edge==-1);knots=np.r_[np.column_stack([st,en]).ravel(),g];orig=np.r_[0,18,26,44,52,70,78,96,ct[-1]];hc[:g,j]=interp_trace(np.interp(np.arange(g),knots,orig),cx[i],ct);mc[:g,j]=True
  if t!=1:
   q=np.arange(27);ky=np.r_[0,dt[ev[i]],dt[ev[i,-1]]+8];hd[g:g+27,j]=interp_trace(np.interp(q,[0,4,9,14,19,26],ky),dx[i],dt);md[g:g+27,j]=True
 return tuple(torch.from_numpy(a) for a in (hc,hd,mc,md))
class Student(Net):
 def __init__(self,n=128,seed=42):
  super().__init__(n,seed);self.hc=nn.Linear(n,56);self.hd=nn.Linear(n,136)
def train_loss(net,b,group):
 u,y,v,m,lab,*_=b;r,o,l=net(u);on=y<6;off=v&~on;loss=.7*F.cross_entropy(o[off],y[off])+F.cross_entropy(o[on],y[on])
 for k,(a,z) in enumerate([(0,6),(6,8),(8,10)]):
  mask=m[:,:,k];loss=loss+.45*F.cross_entropy(l[:,:,a:z][mask],lab[:,k][None,:].expand_as(mask)[mask])
 loss=loss+1e-5*F.softplus(net.raw).square().mean()
 if group.startswith('B2'):
  hc,hd,mc,md=hints(b)
  for pred,target,mask,w in [(net.hc(2*r),hc,mc,2.),(net.hd(2*r),hd,md,.6)]:
   q=pred-target;vm=mask[1:]&mask[:-1];loss=loss+w*q[mask].square().mean()+(q[1:]-q[:-1])[vm].square().mean()
 return loss
@torch.no_grad()
def dyn_eval(net,seed=88012,delay=8,jitter=True):
 b=data(np.tile(ids_all,6),np.repeat(np.arange(3),48),seed,delay,jitter);r,o,l=net(b[0]);hc,hd,mc,md=hints(b);out={}
 for name,p,t,m,task_ids in [('comp',net.hc(2*r),hc,mc,[1,2]),('dec',net.hd(2*r),hd,md,[0,2])]:
  for task in task_ids:
   mask=m&(b[-1][None,:]==task);p1=p[mask];t1=t[mask];vm=mask[1:]&mask[:-1];dp=(p[1:]-p[:-1])[vm];dv=(t[1:]-t[:-1])[vm];out[f'{name}_{task}']={'r2':float(1-(p1-t1).square().sum()/(t1-t1.mean(0)).square().sum()),'velocity_r2':float(1-(dp-dv).square().sum()/(dv-dv.mean(0)).square().sum())}
 return out
@torch.no_grad()
def test(net):
 return {name:evaluate(net,ids_all,sd,delay,jit,rep) for name,sd,delay,jit,rep in [('standard',98112,8,False,1),('jitter',98113,12,True,4),('long40',98114,40,False,1)]}
def run(group,budget,phase='pre',warm=None):
 net=Student();out=Path('out');out.mkdir(exist_ok=True)
 if warm:net.load_state_dict(torch.load(warm,weights_only=True),strict=False)
 opt=torch.optim.Adam(net.parameters(),lr=.0025 if warm or phase=='joint' else .004);rng=np.random.default_rng(67);history=[];start=time.time();gate=False;best=-1;state=None
 for ep in range(1,budget+1):
  if phase=='pre':tasks=np.repeat([0,1],24);ids=np.tile(ids_all,2)
  else:tasks=np.repeat([0,1,2],[16,16,16]);ids=np.concatenate([rng.choice(ids_all,16,replace=False) for _ in range(3)])
  perm=rng.permutation(len(ids));delay=3 if ep<300 and not warm else int(rng.choice([3,5,8,12]));b=data(ids[perm],tasks[perm],10000000+ep+(2000000 if warm else 0),delay,ep%3!=0);loss=train_loss(net,b,group);opt.zero_grad();loss.backward();opt.step()
  if ep%100==0 or ep==budget:
   a=evaluate(net,ids_all,100001);score=min(a['0']['event']/a['0']['n'],a['1']['lds']/a['1']['n']) if phase=='pre' else (a['2']['event']+.25*a['2']['slot']+.25*(a['0']['event']+a['1']['lds']))/48;history.append(dict(ep=ep,phase=phase,loss=loss.item(),val=a));print(group,phase,ep,a['0']['event'],a['1']['lds'],a['2']['event'],round(loss.item(),4),flush=True)
   if score>best:best=score;state={k:v.detach().clone() for k,v in net.state_dict().items()};torch.save(state,out/f'{group}_{phase}.pt')
   json.dump(history,open(out/f'{group}_{phase}_history.json','w'))
   gate=phase=='pre' and score>=.95
   if gate:break
 net.load_state_dict(state);res=dict(group=group,phase=phase,n=128,seed=42,gate=gate,steps=ep,history=history,test=test(net),dyn=dyn_eval(net) if group.startswith('B2') else None,seconds=time.time()-start,warm=warm);json.dump(res,open(out/f'{group}_{phase}.json','w'),indent=2);print(group,'DONE',res['seconds'],flush=True)
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),*sys.argv[3:])
