from full import *
interface=np.load(HERE/'E1_interface.npz')['interface'];q=np.load(HERE/'E1_continuous_readout.npz');read=lambda x:x@q['coef'].T+q['intercept']
t,X,ids=full(1401,interface=interface,end=48,return_trace=True);D=X[:,:,56:];m=evaluate(t,D,ids,read);E0=D[:,:,:66].reshape(len(ids),len(t),11,6);strict=[];pre_activation=[]
for i,ts in enumerate(m['shared_times']):
 hits=[]
 for k in range(3):
  a=E0[i][:,list(ctx['stages'][k+1]),:].max((1,2));idx=np.flatnonzero(a>=.2);hits.append(float(t[idx[0]]) if len(idx) else None)
 pre_activation.append(hits);strict.append(len(ts)==4 and all(h is not None and ts[k]<h for k,h in enumerate(hits)))
print('readout vs activation',sum(strict),len(strict),'example',m['shared_times'][0],pre_activation[0],flush=True)
# full zero-input block roots from the continuously encoded end states
zz=X[:,0];rc,ic=roots_for(wc,biasc,zz[:,:56]);rd,dr,dl,ds=ctx['solve'](zz[0,56:],wd,bd);diff=np.linalg.norm(rc[:,None]-rc[None,:],axis=-1);sep=float(diff[~np.eye(len(ids),dtype=bool)].min());ok=(ic[:,0]<1e-8)&(ic[:,1]<0)&(ic[:,2]>0)&good(rc,ids);lam=float(max(ic[:,1].max(),dl));roots={'correct_stable':int(ok.sum()),'minimum_pair_distance':sep,'max_real_eigenvalue':lam,'comp_max_residual':float(ic[:,0].max()),'dec_rest_residual':float(dr),'dec_rest_stable':bool(ds)}
print('roots',roots,flush=True)
# all pair mixed states test from fixed points, both populations continue freely before cue.
rs=np.repeat(rc,24,axis=0);other=np.tile(rc,(24,1));r=.9*rs+.1*other;lab=np.repeat(ids,24);r0=np.c_[r,np.repeat(rd[None],len(r),axis=0)];x=r0.copy()
for k in range(400):
 x=rk(x,lambda a:rhs(a,a@W0.T+bias),.2)
recovery=int(good(x[:,:56],lab).sum());print('recovery',recovery,len(lab),flush=True)
# independent LDS input: no compression state, original cue to D, no stage timing, continuous D rest
z=np.zeros((24,56));z[np.arange(24),TARGET[:,0]]=.5;z[np.arange(24),6+TARGET[:,1]]=.5;z[np.arange(24),8+TARGET[:,2]]=.5
# directly apply cue currents to D from its resting fixed point, independent task.
t=np.arange(0,120.01,.2);Y=np.empty((24,len(t),136));Y[:,0]=rd;v=z@interface.T
for k,tt in enumerate(t[:-1]):
 u=v if tt<16 else 0.;Y[:,k+1]=rk(Y[:,k],lambda a:ctx['field'](a,a@wd.T+bd+u),.2)
m2=evaluate(t,Y,np.arange(24),read);print('independent dec',short(m2),flush=True)
json.dump(dict(roots=roots,recovery=recovery,recovery_n=len(lab),readout_before_next_activation=int(sum(strict)),readout_times=m['shared_times'],next_activation=pre_activation,independent_dec=m2),open(HERE/'diagnostics.json','w'),indent=2)
