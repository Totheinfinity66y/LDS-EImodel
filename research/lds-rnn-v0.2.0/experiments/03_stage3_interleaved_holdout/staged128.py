from train_replay import *
import sys
fold=int(sys.argv[1]);group=sys.argv[2];n=128;seed=42;held=np.array([i for i,(l,d,s) in enumerate(COND) if l==(fold+2*((d+1)//2)+s-1)%6]);train=np.setdiff1d(np.arange(24),held);net=Net(n,seed);opt=torch.optim.Adam(net.parameters(),lr=.004);rng=np.random.default_rng(67+fold);history=[];start=time.time();out=Path('results');gate=False;pre_steps=0
if group=='staged':
 if fold==0:
  net.load_state_dict(torch.load(out/'diag_pretrain_128.pt',weights_only=True));pre=json.load(open(out/'diag_pretrain_128.json'));pre_steps=pre['steps'];history=pre['history'];gate=True
 else:
  for ep in range(1,2201):
   tasks=np.repeat([0,1],len(train));ids=np.tile(train,2);perm=rng.permutation(len(ids));delay=3 if ep<300 else int(rng.choice([3,5,8,12]));b=data(ids[perm],tasks[perm],10000000+ep,delay,ep%3!=0);loss=lossfn(net,b);opt.zero_grad();loss.backward();opt.step()
   if ep%100==0:
    a=evaluate(net,train,100001+fold);dec=a['0'];comp=a['1'];history.append(dict(ep=ep,phase=0,loss=loss.item(),val=a));print(group,fold,'pre',ep,dec['event'],comp['lds'],flush=True)
    if dec['event']/dec['n']>=.95 and comp['lds']/comp['n']>=.95:gate=True;break
  pre_steps=ep
 if gate:torch.save(net.state_dict(),out/f'staged_pre_fold{fold}.pt')
# strict gate: no joint training if independent pretraining failed
best=-1;state=None;bestep=0;total=2400 if group=='control' else 1200;last=0
if group=='control' or gate:
 opt=torch.optim.Adam(net.parameters(),lr=.0025 if group=='staged' else .004)
 for ep in range(1,total+1):
  if group=='control':pr=[0,0,1]
  elif ep<=300:pr=[.4,.4,.2]
  elif ep<=700:pr=[.25,.25,.5]
  else:pr=[.2,.2,.6]
  num=len(train)*2;cnt=np.floor(np.array(pr)*num).astype(int);cnt[-1]+=num-cnt.sum();tasks=np.repeat(np.arange(3),cnt);ids=np.concatenate([np.resize(rng.permutation(train),c) for c in cnt]);perm=rng.permutation(num);delay=int(rng.choice([3,5,8,12])) if ep<600 else int(rng.choice([5,8,12,20]));b=data(ids[perm],tasks[perm],20000000+ep,delay,ep%3!=0);loss=lossfn(net,b);opt.zero_grad();loss.backward();opt.step();last=ep
  if ep%100==0:
   a=evaluate(net,train,100001+fold);dec=a['0'];comp=a['1'];joint=a['2'];score=joint['event']/joint['n']+.25*joint['slot']/joint['n']
   if group=='staged':score+=.25*(dec['event']/dec['n']+comp['lds']/comp['n'])
   history.append(dict(ep=ep+pre_steps,phase=1,loss=loss.item(),val=a));print(group,fold,'joint',ep,dec['event'],comp['lds'],joint['event'],joint['slot'],flush=True)
   if score>best:best=score;bestep=ep+pre_steps;state={k:v.detach().clone() for k,v in net.state_dict().items()}
 if state is not None:net.load_state_dict(state)
res=dict(group=group,fold=fold,n=n,seed=seed,gate_passed=gate,pre_steps=pre_steps,joint_steps=last,best_epoch=bestep,history=history,train_ids=train.tolist(),test_ids=held.tolist())
for name,ids,sd,delay,jit,rep in [('seen_standard',train,200001,8,False,1),('seen_jitter',train,200002,12,True,4),('seen_long',train,200003,40,False,1),('test_standard',held,300001,8,False,1),('test_jitter',held,300002,12,True,8),('test_long',held,300003,40,False,1)]:res[name]=evaluate(net,ids,sd+fold,delay,jit,rep)
res['seconds']=time.time()-start;stem=f'large_{group}_fold{fold}';torch.save(net.state_dict(),out/(stem+'.pt'));json.dump(res,open(out/(stem+'.json'),'w'),indent=2);print(stem,'DONE',flush=True)
