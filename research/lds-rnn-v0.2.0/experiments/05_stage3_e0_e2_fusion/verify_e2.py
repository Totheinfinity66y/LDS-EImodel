from full import *
p=np.load(HERE/'E2_candidate.npz');new=p['wd'];cross=p['interface'];q=np.load(HERE/'E1_continuous_readout.npz');read=lambda x:x@q['coef'].T+q['intercept'];full.__globals__['wd']=new
t,X,ids=full(2001,interface=cross,end=48,return_trace=True);D=X[:,:,56:];m=evaluate(t,D,ids,read);E=D[:,:,:66].reshape(len(ids),len(t),11,6);strict=[];lead=[]
for i,ts in enumerate(m['shared_times']):
 hits=[]
 for k in range(3):
  a=E[i][:,list(ctx['stages'][k+1]),:].max((1,2));ii=np.flatnonzero(a>=.2);hits.append(float(t[ii[0]]) if len(ii) else np.nan)
 strict.append(len(ts)==4 and all(ts[k]<h for k,h in enumerate(hits)))
 if len(ts)==4:lead.extend(np.array(hits)-np.array(ts[:3]))
rc,ic=roots_for(wc,biasc,X[:,0,:56]);rd,dr,dl,ds=ctx['solve'](X[0,0,56:],new,bd);diff=np.linalg.norm(rc[:,None]-rc[None,:],axis=-1);ok=(ic[:,0]<1e-8)&(ic[:,1]<0)&(ic[:,2]>0)&good(rc,ids)
roots=dict(correct_stable=int(ok.sum()) if ds else 0,minimum_pair_distance=float(diff[~np.eye(24,dtype=bool)].min()),max_real_eigenvalue=float(max(ic[:,1].max(),dl)),comp_max_residual=float(ic[:,0].max()),dec_rest_residual=float(dr),dec_rest_stable=bool(ds))
W=block_diag(wc,new);r=.9*np.repeat(rc,24,axis=0)+.1*np.tile(rc,(24,1));lab=np.repeat(ids,24);x=np.c_[r,np.repeat(rd[None],len(r),axis=0)]
for k in range(400):x=rk(x,lambda a:rhs(a,a@W.T+bias),.2)
rec=int(good(x[:,:56],lab).sum());z=np.zeros((24,56));z[np.arange(24),TARGET[:,0]]=.5;z[np.arange(24),6+TARGET[:,1]]=.5;z[np.arange(24),8+TARGET[:,2]]=.5
# Independent task supplies original LDS current directly, not via a memorized sequence.
t=np.arange(0,120.01,.2);Y=np.empty((24,len(t),136));Y[:,0]=rd;v=z@J0.T
for k,tt in enumerate(t[:-1]):
 u=v if tt<16 else 0.;Y[:,k+1]=rk(Y[:,k],lambda a:ctx['field'](a,a@new.T+bd+u),.2)
m2=evaluate(t,Y,np.arange(24),read);out=dict(roots=roots,recovery=rec,recovery_n=len(lab),readout_before_next_activation=int(sum(strict)),lead_min=float(min(lead)),lead_max=float(max(lead)),independent_dec=m2,new_cross_nonzero=int(np.count_nonzero(abs(cross)>1e-6)),old_cross_nonzero=int(np.count_nonzero(abs(J0)>1e-6)))
print({k:v for k,v in out.items() if k!='independent_dec'},flush=True);print('independent',short(m2),flush=True);json.dump(out,open(HERE/'E2_diagnostics.json','w'),indent=2)
