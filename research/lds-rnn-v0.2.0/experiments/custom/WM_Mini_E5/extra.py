from verify import *
def extra(dst,tag='S17'):
 p=np.load(dst/(tag+'.npz'))
 m=(Transient if tag=='S17T' else Regulated if tag=='S17R' else Student)(*p['design']);m.prep();m.A=p['A'];m.W=p['W'];m.O=p['O']
 y=np.load(dst/(tag+'_roots.npz'))['roots']
 rows=[];out={}
 for j,(a,b) in enumerate([(0,3),(3,4),(4,5)]):
  ii=(np.arange(24)+4)%24 if j==0 else np.arange(24)^(2 if j==1 else 1)
  z=y.copy();z[:,a:b]=y[ii,a:b]
  z,q=delay(m,z,40)
  ok=events(recall(m,z),ii)[0]
  out['LDS'[j]]=int((ok&q&(np.linalg.norm(z-y[ii],axis=1)<1e-5)).sum())
 for bits in itertools.product([0,1],repeat=5):
  start=np.r_[np.array(bits)*.5,np.zeros(m.n-5)]
  sol=root(lambda x:m.field(x[None,:],None,False)[0],start,jac=lambda x:jac(m,x),tol=1e-11)
  z=sol.x;diff=np.linalg.norm(z-y,axis=1)
  rows.append(dict(bits=''.join(map(str,bits)),label=int(diff.argmin()) if diff.min()<1e-6 else -1,
       alpha=float(np.linalg.eigvals(jac(m,z)).real.max()),residual=float(np.max(abs(sol.fun))),x=z.tolist()))
 a=np.array([z['x'] for z in rows]);out['mindist']=float(pdist(a).min())
 out['stable']=sum(r['alpha']<0 and r['residual']<1e-9 for r in rows)
 out['off_code']=sum(r['label']==-1 for r in rows)
 out['extra_bits']=[r['bits'] for r in rows if r['label']==-1]
 out['max_residual']=max(r['residual'] for r in rows)
 out['points']=rows
 (dst/(tag+'_extras.json')).write_text(json.dumps(out,indent=2))
 print({k:v for k,v in out.items() if k!='points'},flush=True)
def survey(dst,tag='S17R'):
 p=np.load(dst/(tag+'.npz'))
 m=(Transient if tag=='S17T' else Regulated if tag=='S17R' else Student)(*p['design']);m.prep();m.A=p['A'];m.W=p['W'];m.O=p['O']
 y=np.load(dst/(tag+'_roots.npz'))['roots']
 rng=np.random.default_rng(71254)
 starts=rng.random((256,17))/m.scale
 starts[:128,5:]=0
 xx,q=delay(m,starts,240,.5)
 match=[];others=[];mx=0
 for x in xx:
  dist=np.linalg.norm(y-x,axis=1)
  mx=max(mx,np.max(abs(m.field(x[None,:],None,False))))
  if dist.min()<1e-5:match.append(int(dist.argmin()));continue
  if not any(np.linalg.norm(x-o)<1e-5 for o in others):others.append(x)
  match.append(-1)
 with (dst/(tag+'_survey.json')).open('w') as f:json.dump(dict(seed=71254,task_distinct=len(set(match)-{-1}),other_distinct=len(others),memory_only_mapped=sum(j>=0 for j in match[:128]),full_mapped=sum(j>=0 for j in match[128:]),max_speed=float(mx),match=match,others=[x.tolist() for x in others]),f,indent=2)
 print('survey',tag,len(set(match)-{-1}),len(others),sum(j>=0 for j in match[:128]),sum(j>=0 for j in match[128:]),mx,flush=True)
