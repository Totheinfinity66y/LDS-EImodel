"""Read-only replay of archived E3-OV model, in an isolated temporary copy.
No training. Adds full state trace and fixed-point diagnostics for visualization.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[key]='1'
import argparse, sys, shutil, tempfile
from pathlib import Path
import numpy as np
from scipy.optimize import root
from scipy.linalg import eigvals, block_diag
from scipy.special import expit, softmax

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        dst=Path(tmp)/'legacy';shutil.copytree(a.source,dst);os.chdir(dst);sys.path.insert(0,str(dst/'E3'))
        import shared as s
        from run import score, staged
        zf=np.load(dst/'E3/final128_tied.npz');gate=np.load(dst/'E3/shared128_gate.npz');sc=float(gate['scale']);G=gate['G'];m=tuple(zf[k] for k in ['inv','rep','W','cross','bias','tau','gain','theta','rho'])
        for arr, ref in zip(m,s.m): np.testing.assert_allclose(arr,ref,rtol=0,atol=0)
        np.testing.assert_allclose(G,s.G,rtol=0,atol=0)
        inv,ix,W,B,b,ta,ga,th,rho=m;dt=.2
        t,u,ids,starts,ends=s.inputs(9801,repeat=1,jitter=False,noise=0,delay=40,dt=dt)
        A=block_diag(s.wc,W);A[56:,:56]=G*sc;bias=np.r_[s.biasc,b];tau=np.r_[s.TAU,ta];gain=np.r_[s.GAIN,ga];theta=np.r_[s.TH,th];rhoall=np.r_[np.ones(56),rho]
        def field(x,extra=0):return (-x+(1-rhoall*x)*expit(gain*(x@A.T+bias+extra-theta)))/tau
        def jac(x):
            q=expit(gain*(A@x+bias-theta));return (((1-rhoall*x)*gain*q*(1-q))/tau)[:,None]*A-np.diag((1+rhoall*q)/tau)
        x=np.zeros((len(ids),128));enc=[x.copy()]
        for k in range(len(t)-1):
            extra=np.c_[u[:,k]@s.bc.T,np.zeros((len(ids),72))];x=s.rk(x,lambda a:field(a,extra),dt);enc.append(x.copy())
        enc=np.stack(enc,axis=1);rt=np.arange(0,120+dt/2,dt);retr=[x.copy()]
        for tt in rt[:-1]:
            def f(a):return field(a,np.c_[np.zeros((len(a),56)),a[:,:56]@B.T if tt<16 else np.zeros((len(a),72))])
            x=s.rk(x,f,dt);retr.append(x.copy())
        retr=np.stack(retr,axis=1)
        _,ref,refids,*_=s.simulate_shared(sc,9801,end=120)
        np.testing.assert_array_equal(ids,refids);err=float(np.max(np.abs(ref-retr[:,:,56:])));np.testing.assert_allclose(ref,retr[:,:,56:],rtol=1e-9,atol=1e-10)
        scores=score(rt,retr[:,:,56:],ids,m,zf['coef'],zf['inter']);assert scores['exact']==scores['n']==24
        logits=retr[:,:,56:]@zf['coef'].T+zf['inter'];prob=softmax(logits,axis=-1);y,ev=staged(rt,retr[:,:,56:],m)
        stage=np.stack([np.stack([retr[:,:,56+np.unique([inv[6*j+l] for j in ks])].sum(-1) for l in range(6)],axis=-1) for ks in s.ctx['stages']],axis=2)
        roots=[];eig=[];res=[]
        for z in enc[:,-1]:
            rr=root(field,z,jac=jac,tol=1e-10);roots.append(rr.x);eig.append(eigvals(jac(rr.x)));res.append(np.max(abs(field(rr.x))))
        roots=np.array(roots);eig=np.array(eig);res=np.array(res);assert np.all(res<1e-8) and np.all(eig.real.max(1)<0) and s.good(roots[:,:56],ids).all()
        # One alternative condition per root; displace by 10% and follow the full 128-D dynamics.
        pert=.9*roots+.1*np.roll(roots,1,axis=0);recovery=[pert.copy()]
        for _ in range(400):pert=s.rk(pert,field,dt);recovery.append(pert.copy())
        recovery=np.stack(recovery,axis=1);distance=np.linalg.norm(recovery-roots[:,None],axis=-1)
        np.savez_compressed(out,encoding_time=t,input=u,encoding=enc,retrieval_time=rt,retrieval=retr,ids=ids,conditions=s.CONDS[ids],target=s.SEQ[ids],starts=starts,ends=ends,stage=stage,events=ev,readout=prob,roots=roots,eigenvalues=eig,residual=res,recovery_distance=distance,recovery_time=np.arange(401)*dt,replay_max_abs_error=err)
        print('Replay verified:',scores,'max absolute error',err,'stable roots',len(roots))
if __name__=='__main__':main()
