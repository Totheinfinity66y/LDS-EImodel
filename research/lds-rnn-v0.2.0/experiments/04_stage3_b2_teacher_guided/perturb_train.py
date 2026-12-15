from train_b2 import *
from scipy.special import expit
# Generate actual autonomous perturbation rollouts using the archived compression student's trained weights.
p=np.load('old/compression/students.npz');W=p['Dale_J'];bias=p['Dale_b'];tau=np.r_[np.full(10,5.),np.full(10,2.5),np.full(36,1.5)];theta=np.r_[np.full(10,4.),np.full(10,2.),np.full(12,7.5),np.full(24,12.5)];gain=3.;mem=cx[:,-1];alpha=.10
x=(.9*mem[:,None,:]+.1*mem[None,:,:]).reshape(-1,56);ref=[x.copy()];def_dt=.5
def field(x):return (-x+(1-x)*expit(gain*(x@W.T+bias-theta)))/tau
for j in range(80):
 a=field(x);b=field(x+.25*a);c=field(x+.25*b);d=field(x+.5*c);x=x+(.5/6)*(a+2*b+2*c+d)
 if (j+1)%4==0:ref.append(x.copy())
ref=torch.tensor(np.stack(ref).reshape(21,24,24,56),dtype=torch.float32)
np.savez_compressed('out/teacher_perturb.npz',trajectories=ref.numpy(),alpha=alpha,teacher_times=np.arange(21)*2)
# teacher recovery check using the original strong one-hot readout criteria
z=ref[-1].numpy().reshape(-1,56);labs=np.repeat(L,24,axis=0);ok=np.ones(len(z),bool)
for k,(a,b) in enumerate([(0,6),(6,8),(8,10)]):
 q=z[:,a:b];ix=labs[:,k];ok&=(q.argmax(1)==ix)&(q[np.arange(len(q)),ix]>.32)&(np.where(np.arange(b-a)[None,:]==ix[:,None],0,q).max(1)<.08)
print('teacher recovery',int(ok.sum()),len(ok),flush=True)
def extra(net,b):
 u,y,v,m,lab,go,ids,tasks=b;r,o,l=net(u);idx=torch.where(tasks!=0)[0];initial=r[go[idx]-1,idx];other=torch.roll(torch.arange(len(idx)),1);x=.9*initial+.1*initial[other];w=F.softplus(net.raw)*net.sign;xs=[x]
 for _ in range(20):
  q=torch.sigmoid((x-.18)@w.T+net.bias);x=x+.45*(-x+(1-x)*q);xs.append(x)
 xs=torch.stack(xs);target=ref[:,ids[idx],ids[idx][other]];pred=net.hc(2*xs);loss=4*(pred-target).square().mean()+.5*((pred[1:]-pred[:-1])-(target[1:]-target[:-1])).square().mean()
 ll=net.lds(2*xs);labels=lab[idx][None,:,:].expand(21,-1,-1)
 for k,(a,b) in enumerate([(0,6),(6,8),(8,10)]):loss=loss+.45*F.cross_entropy(ll[:,:,a:b].reshape(-1,b-a),labels[:,:,k].reshape(-1))
 q=torch.sigmoid((x-.18)@w.T+net.bias);return loss+8*(-x+(1-x)*q).square().mean()
# extra run starts from B2 joint. No use of true LDS as a recurrent input on Comp/Joint.
net=Student();net.load_state_dict(torch.load('out/B2_joint.pt',weights_only=True));opt=torch.optim.Adam(net.parameters(),lr=.0015);rng=np.random.default_rng(390);hist=[];best=-1
for ep in range(1,401):
 tasks=np.repeat([0,1,2],[16,16,16]);ids=np.concatenate([rng.choice(ids_all,16,replace=False) for _ in range(3)]);perm=rng.permutation(48);b=data(ids[perm],tasks[perm],30000000+ep,int(rng.choice([8,12,20,40])),ep%3!=0);loss=train_loss(net,b,'B2')+extra(net,b);opt.zero_grad();loss.backward();opt.step()
 if ep%100==0:
  a=evaluate(net,ids_all,100001);long=evaluate(net,ids_all,100002,40,False,1);score=(a['0']['event']+a['1']['lds']+2*a['2']['event'])/48+long['1']['lds']/24;hist.append(dict(ep=ep,loss=loss.item(),val=a,long=long));print('B2-P',ep,a['0']['event'],a['1']['lds'],a['2']['event'],long['1']['lds'],flush=True)
  if score>best:best=score;torch.save(net.state_dict(),'out/B2P_joint.pt')
net.load_state_dict(torch.load('out/B2P_joint.pt',weights_only=True));json.dump(dict(steps=400,teacher_recovery=[int(ok.sum()),len(ok)],history=hist,test=test(net),dyn=dyn_eval(net)),open('out/B2P_joint.json','w'),indent=2)
