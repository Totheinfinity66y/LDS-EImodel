from train_replay import *
import sys
mode=sys.argv[1]; n=int(sys.argv[2]); steps=int(sys.argv[3]); fold=0;seed=42
held=np.array([i for i,(l,d,s) in enumerate(COND) if l==(fold+2*((d+1)//2)+s-1)%6]);train=np.setdiff1d(np.arange(24),held);net=Net(n,seed);opt=torch.optim.Adam(net.parameters(),lr=.004);rng=np.random.default_rng(67);history=[];best=-1;state=None;bestep=0;start=time.time();out=Path('results')
for ep in range(1,steps+1):
 tasks=np.repeat([0,1],len(train)) if mode=='pretrain' else np.zeros(2*len(train),int);ids=np.tile(train,2);perm=rng.permutation(len(ids));delay=3 if ep<300 else int(rng.choice([3,5,8,12]));b=data(ids[perm],tasks[perm],10000000+ep,delay,ep%3!=0);loss=lossfn(net,b);opt.zero_grad();loss.backward();opt.step()
 if ep%100==0 or ep==steps:
  a=evaluate(net,train,100001);dec=a['0'];comp=a['1'];score=dec['event']/dec['n']+.3*dec['slot']/dec['n']+(comp['lds']/comp['n'] if mode=='pretrain' else 0);history.append(dict(ep=ep,loss=loss.item(),val=a));print(mode,n,ep,'dec',dec['event'],dec['slot'],'comp',comp['lds'],flush=True)
  if score>best:best=score;bestep=ep;state={k:v.detach().clone() for k,v in net.state_dict().items()}
  if dec['event']/dec['n']>=.95 and (mode=='dec_only' or comp['lds']/comp['n']>=.95):break
net.load_state_dict(state);res=dict(mode=mode,n=n,seed=seed,fold=fold,steps=ep,best_epoch=bestep,history=history,train_ids=train.tolist(),test_ids=held.tolist(),seconds=time.time()-start)
for name,ids,sd,delay,jit,rep in [('seen_standard',train,200001,8,False,1),('seen_jitter',train,200002,12,True,4),('seen_long',train,200003,40,False,1),('test_standard',held,300001,8,False,1),('test_jitter',held,300002,12,True,8),('test_long',held,300003,40,False,1)]:res[name]=evaluate(net,ids,sd,delay,jit,rep)
stem=f'diag_{mode}_{n}';torch.save(net.state_dict(),out/(stem+'.pt'));json.dump(res,open(out/(stem+'.json'),'w'),indent=2);print(stem,'DONE',flush=True)
