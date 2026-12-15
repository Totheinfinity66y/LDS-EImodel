from unified import *
model=Net(128,42);model.load_state_dict(torch.load(base/'B_weights.pt',weights_only=True));opt=torch.optim.Adam(model.parameters(),lr=.002);log=[];standard=dataset(0);test=dataset(912,repeat=4,jitter=True,delay=12);long=dataset(913,delay=40);extra=dataset(914,delay=80)
for ep in range(1,601):
 delay=[8,12,20][ep%3] if ep<300 else [8,12,20,40][ep%4]
 u,y,rank,mask,lab,hc,hd,mc,md,go,ids=dataset(2000+ep,jitter=ep%2==0,delay=delay,hints=True);r,o,l=model(u);on=rank>=0
 loss=(F.binary_cross_entropy_with_logits(o,y,reduction='none')*(1+5*y)).mean()+.6*F.cross_entropy(o[on],y[on].argmax(-1))
 for k,(a,b) in enumerate([(0,6),(6,8),(8,10)]):
  m=mask[:,:,k].bool();target=lab[:,k][None,:].expand_as(m);loss+=.5*F.cross_entropy(l[:,:,a:b][m],target[m])
 loss+=2*((model.hc(2*r)-hc).square().mean(-1)*mc).sum()/mc.sum()+.6*((model.hd(2*r)-hd).square().mean(-1)*md).sum()/md.sum()
 last=r[go-1,torch.arange(len(go))];w=F.softplus(model.raw)*model.sign;q=torch.sigmoid((last-.18)@w.T+model.bias);field=-last+(1-last)*q
 loss+=12*field.square().mean()
 opt.zero_grad();loss.backward();opt.step()
 if ep%100==0:
  a=evaluate(model,standard);b=evaluate(model,long);print(ep,round(loss.item(),3),a['slot_exact'],a['event_exact'],b['slot_exact'],b['event_exact'],flush=True);log.append(dict(epoch=ep,loss=loss.item(),standard=a,long_delay=b))
res=dict(epochs=600,standard=evaluate(model,standard),jitter=evaluate(model,test),long_delay=evaluate(model,long),extra_delay=evaluate(model,extra),history=log);json.dump(res,open(base/'B_refined_results.json','w'),indent=2);torch.save(model.state_dict(),base/'B_refined_weights.pt');print(json.dumps({k:v for k,v in res.items() if k!='history'}),flush=True)
