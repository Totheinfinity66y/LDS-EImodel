from train import *
import torch,time
# Exploratory random initialization; not weight reconstruction. Same rate equation; trainable B and b.
torch.set_num_threads(1);dtype=torch.float32;torch.manual_seed(720)
T=torch.tensor(TAU,dtype=dtype);Gg=torch.tensor(GAIN,dtype=dtype);Th=torch.tensor(TH,dtype=dtype)
p=np.load(OUT/'teacher.npz');W0,B0=p['W'],p['B'];
# Curriculum uses same full sequences at all stages, but gradually enables output heads.
# 3 independent timing batches for each epoch (regenerated per 10 epochs).
def batch(seed,repeat=1):
 t,u,ids,st,en=inputs(seed,repeat=repeat,jitter=True,delay=20,noise=.015,dt=.5); teacher=simulate(W0,B0,u); y=np.zeros((len(ids),len(t),10));m=np.zeros_like(y)
 for k,g in enumerate(G):
  known=t[None,:]>=st[:,k,None]+8;pre=t[None,:]<st[:,k,None];m[:,:,g]=(known|pre)[:,:,None];y[np.arange(len(ids))[:,None],np.arange(len(t))[None,:],g[TARGET[ids,k]][:,None]]=known
 return t,u,ids,st,en,y,m,teacher
# use Euler at dt=.5 (0.5 <= tau/2 for all units); no hard clipping.
def rollout(J,B,b,U):
 x=torch.zeros((len(U),N),dtype=dtype);xs=[x]
 for k in range(U.shape[1]-1):
  h=x@J.T+U[:,k]@B.T+b;x=x+.5*(-x+(1-x)*torch.sigmoid(Gg*(h-Th)))/T;xs.append(x)
 return torch.stack(xs,1)
records=[];summary={};seed=720
for name,hintw in [('task_only',0.),('task_plus_detector_hints',1.)]:
 torch.manual_seed(seed);J=torch.nn.Parameter(torch.randn(N,N)*.35);B=torch.nn.Parameter(torch.randn(N,6)*.6);b=torch.nn.Parameter(Th.clone()-1.2+torch.randn(N)*.2);opt=torch.optim.Adam([J,B,b],lr=.012)
 ep=0;start=time.time()
 for stage,epochs in [(1,45),(2,55),(3,75)]:
  for k in range(epochs):
   if k%10==0:
    t,u,ids,st,en,y,m,tea=batch(1000+stage*100+k);U=torch.tensor(u,dtype=dtype);Y=torch.tensor(y,dtype=dtype);M=torch.tensor(m,dtype=dtype);H=torch.tensor(tea[:,:,20:],dtype=dtype)
   opt.zero_grad();X=rollout(J,B,b,U);g=np.concatenate(G[:stage]);loss=((2*X[:,:,g]-Y[:,:,g])**2*M[:,:,g]).sum()/M[:,:,g].sum()
   if hintw:loss=loss+hintw*((X[:,:,20:]-H)**2).mean()
   loss=loss+1e-6*(J**2).mean();loss.backward();opt.step();ep+=1
   if k in [0,epochs-1] or (k+1)%15==0:
    with torch.no_grad():z=X[:,-1].numpy();score=int(good(z,ids,stage).sum());records.append([name,stage,ep,float(loss),score]);print(records[-1],flush=True)
 # Test using RK4 (different integrator), standard plus held-out random times.
 j,bi,bb=[v.detach().numpy().astype(float) for v in (J,B,b)];t,u,ids,st,en=inputs();X=simulate(j,bi,u,bb);tj,uj,ij,sj,ej=inputs(909,repeat=4,jitter=True,noise=.025,delay=100);XX=simulate(j,bi,uj,bb);r,info=roots_for(j,bb,X[:,-1]);vv=(info[:,0]<1e-8)&(info[:,1]<0)&(info[:,2]>0)&good(r,ids);summary[name]=dict(standard=int(good(X[:,-1],ids).sum()),jitter=int(good(XX[:,-1],ij).sum()),L=int(good(X[:,-1],ids,1).sum()),LD=int(good(X[:,-1],ids,2).sum()),stable_correct_roots=int(vv.sum()),causal=causal(X,t,ids,st,en),seconds=time.time()-start);print(name,summary[name],flush=True);np.savez(OUT/f'bptt_{name}.npz',J=j,B=bi,b=bb)
pd.DataFrame(records,columns=['model','stage','epoch','loss','correct_stage']).to_csv(OUT/'bptt_training.csv',index=False);p=json.load(open(OUT/'results.json'));p['bptt_pilot']=summary;json.dump(p,open(OUT/'results.json','w'),indent=2)
