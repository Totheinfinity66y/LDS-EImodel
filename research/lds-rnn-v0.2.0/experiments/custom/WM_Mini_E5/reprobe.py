from extra import *
def reprobe(dst):
 p=np.load(dst/'S17T.npz')
 m=Transient(*p['design']);m.prep();m.A=p['A'];m.W=p['W'];m.O=p['O']
 ids=np.arange(24);x,_=encode(m);x,q=delay(m,x,40)
 Y=np.load(dst/'S17T_roots.npz')['roots']
 trials=[]
 for i in range(3):
  Z=goX(m,x)
  z=m.read(Z.reshape(-1,17)).reshape(len(Z),24,7)
  a,t=events(z,ids);b,_=events(z[::10],ids)
  x,q2=delay(m,Z[-1],40)
  trials.append(dict(cue=i+1,fine=int(a.sum()),coarse=int(b.sum()),prior_silent=int(q.sum()),strict=int((q&a&b).sum()),onsets_0=(t[0]*.2).round(2).tolist(),return_error=float(np.linalg.norm(x-Y,axis=1).max())))
  q=q2
 print(trials,flush=True)
 (dst/'S17T_repeat.json').write_text(json.dumps(trials,indent=2))
