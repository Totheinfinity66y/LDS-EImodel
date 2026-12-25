from student import *
from trace import teacher
from time import monotonic
def jac(m,x,eps=1.e-6):
 I=eps*np.eye(m.n)
 return ((m.field(x+I,None,False)-m.field(x-I,None,False))/(2*eps)).T
def test(m,X,dst,tag):
 t0=monotonic()
 x,ids=encode(m)
 d40,_=delay(m,x,40)
 if isinstance(m,Student):
  readfit(m,goX(m,d40),X)
  np.savez(dst/(tag+'.npz'),design=[m.h,m.k,m.dm,m.sm],A=m.A,W=m.W,O=m.O,tau=m.tau,rho=m.rho)
 state=[];summary=[];roots=[];eig=[];fps=[]
 for j in ids:
  f=lambda z:m.field(z[None,:],None,False)[0]
  res=root(f,d40[j],jac=lambda z:jac(m,z),tol=1e-11)
  y=res.x;J=jac(m,y);ev=np.linalg.eigvals(J)
  roots.append(y);eig.append(ev)
  fps.append(dict(id=int(j),residual=float(np.max(abs(f(y)))),abscissa=float(max(ev.real)),distance40=float(np.linalg.norm(y-d40[j]))))
 Y=np.array(roots)
 np.savez(dst/(tag+'_roots.npz'),roots=Y,eigenvalues=eig,d40=d40)
 info=dict(tag=tag,n=m.n,params=m.p if isinstance(m,E5) else 41,minimum_distance=float(pdist(Y).min()),stable=int(sum(z['abscissa']<0 and z['residual']<1e-9 for z in fps)),max_alpha=max(z['abscissa'] for z in fps),max_residual=max(z['residual'] for z in fps),max_dist40=max(z['distance40'] for z in fps),fp_labels=int(memory(m.mem(Y),ids).sum()))
 def assess(xx,ii,quiet,label,dt=.2):
  mem=memory(m.mem(xx),ii)
  tr=goX(m,xx,dt)
  z=m.read(tr.reshape(-1,m.n)).reshape(len(tr),len(ii),7)
  fine,ts=events(z,ii);coarse,_=events(z[::round(2/dt)],ii)
  ok=mem&quiet&fine&coarse
  on=np.array([a if len(a)==4 else [-1]*4 for a in ts])*dt
  summary.append(dict(test=label,total=len(ii),memory=int(mem.sum()),silent=int(quiet.sum()),fine=int(fine.sum()),coarse=int(coarse.sum()),strict=int(ok.sum()),median_onset=np.median(on,0).round(3).tolist()))
  for j in range(len(ii)):
   state.append(dict(test=label,trial=j,id=int(ii[j]),memory=int(mem[j]),quiet=int(quiet[j]),fine=int(fine[j]),coarse=int(coarse[j]),strict=int(ok[j]),pred=' '.join(map(str,z[ts[j],j].argmax(1))),onsets=' '.join(str(round(k*dt,3)) for k in ts[j])))
  if label=='40':np.savez_compressed(dst/(tag+'_go.npz'),X=tr.astype('f'),logits=z.astype('f'))
 assess(Y,ids,m.read(Y).argmax(1)==6,'root')
 T=0;quiet=np.ones(24,bool);xs=[];qs=[]
 delays=[20,40,42,44,60,80,100,200,400,512,1000]
 for val in delays:
  x,q=delay(m,x,val-T);T=val;quiet&=q
  xs.append(x);qs.append(quiet.copy())
 for val,a,b in zip(delays,xs,qs):assess(a,ids,b,str(val))
 info['max_dist1000']=float(np.linalg.norm(x-Y,axis=1).max())
 x,ii=encode(m,.2,True);x,q=delay(m,x,100)
 assess(x,ii,q,'jitter')
 x,ii=encode(m,.1);x,q=delay(m,x,40,.1)
 assess(x,ii,q,'dt0.1',.1)
 rr=np.random.default_rng(9805);ii=np.tile(ids,4)
 a=np.repeat([.1,.15,.20,.25],24)[:,None]
 xx=(1-a)*Y[ii]+a*Y[(ii+rr.integers(1,24,len(ii)))%24]
 xx,q=delay(m,xx,160)
 info['returns']=int((np.linalg.norm(xx-Y[ii],axis=1)<1e-4).sum())
 assess(xx,ii,q,'mix_recovery')
 info['tests']=summary
 for file,rows in [('trials',state),('fp',fps)]:
  with (dst/(tag+'_'+file+'.csv')).open('w',newline='') as f:
   wr=csv.DictWriter(f,list(rows[0]));wr.writeheader();wr.writerows(rows)
 (dst/(tag+'.json')).write_text(json.dumps(info,indent=2))
 print(tag,info['stable'],info['fp_labels'],info['max_alpha'],info['minimum_distance'],[z['strict'] for z in summary],info['returns'],round(monotonic()-t0,1),flush=True)
 return info
designs={'S34':(6,6,2,2),'S19':(3,3,2,2),'S18':(3,3,1,2),'S17':(3,3,1,1)}
def evaluate(tag,X,dst):
 if tag=="S17T":
  base=Regulated(3,3,1,1).fit(X)
  m=Transient(3,3,1,1);m.prep();m.A=base.A;m.W=base.W
  return test(m,X,dst,tag)
 m=E5() if tag=='E5' else (Regulated(3,3,1,1) if tag=='S17R' else Student(*designs[tag])).fit(X)
 return test(m,X,dst,tag)
