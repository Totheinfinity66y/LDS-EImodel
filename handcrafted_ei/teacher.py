"""Canonical handcrafted Stage I teacher, transcribed from R4_EI_fullforce_clean.ipynb cells 3 and 6.
Only the Current R4 teacher is exposed. Matrix orientation: [post, pre].
"""
from itertools import product
import hashlib
import numpy as np
from scipy.special import expit
from scipy.optimize import root
from scipy.linalg import eigvals

N=6
n=136
DIRECTIONS=(-1,1)
STEPS=(1,2)
stages=[range(0,1),range(1,3),range(3,7),range(7,11)]
blocks=[np.r_[6*k:6*k+6,66+6*k:66+6*k+6] for k in range(11)]
local_current=[
    dict(wEE=23.5,lateral=11.*.55,own=3.8,E_to_I=10.),
    dict(wEE=18.,lateral=11.,own=3.8,E_to_I=10.),
    dict(wEE=22.25,lateral=11.*.55,own=3.8,E_to_I=10.),
    dict(wEE=27.5,lateral=11.,own=2.375,E_to_I=10.),
]
E_PARAMS=[
    (10.5,3.,5.,1.0766958126838864),
    (10.5,3.,3.,1.0010475165073731),
    (10.5,3.,4.,1.1957746280222383),
    (10.5,2.9000273736378226,4.,1.25),
]
I_PARAMS=[
    (3.75,2.5,1.5,1.),
    (5.,2.5,1.5019745041013373,1.),
    (5.,2.5,1.500344271755957,1.),
    (5.,2.5,2.,1.),
]
MEMORY_PARAMS=(8.,3.,4.,1.)
MEMORY_SELF=18.
MEMORY_CROSS=10.
MEMORY_GATE=5.383723201024827
MEMORY_FEEDBACK=27.595737701966428
FEED=7.
FINAL_FEED=12.670498804290817
RETIRE=12.5

def build_weights(local=local_current):
    matrix=np.zeros((n,n))
    eye=np.eye(N)
    for stage,ks in enumerate(stages):
        p=local[stage]
        for k in ks:
            e,i=blocks[k][:N],blocks[k][N:]
            matrix[np.ix_(e,e)]=p['wEE']*eye
            matrix[np.ix_(e,i)]=-p['lateral']*(1-eye)-p['own']*eye
            matrix[np.ix_(i,e)]=p['E_to_I']*eye
    def connect(parent,child,shift,weight):
        pre,post=blocks[parent][:N],blocks[child][:N]
        matrix[post[(np.arange(N)+shift)%N],pre]=weight
        matrix[np.ix_(blocks[parent][N:],post)]=RETIRE
    for di_idx,direction in enumerate(DIRECTIONS):
        r2=1+di_idx
        connect(0,r2,direction,FEED)
        e=blocks[r2][:N]
        matrix[e,132+di_idx]=MEMORY_GATE
        matrix[132+di_idx,e]=-MEMORY_FEEDBACK
        for s_idx,step in enumerate(STEPS):
            r3=3+2*di_idx+s_idx
            r4=7+2*di_idx+s_idx
            connect(r2,r3,direction*step,FEED)
            connect(r3,r4,direction,FINAL_FEED)
            e=blocks[r3][:N]
            matrix[e,134+s_idx]=MEMORY_GATE
            matrix[134+s_idx,e]=-MEMORY_FEEDBACK
    for k in (132,134):
        matrix[k:k+2,k:k+2]=MEMORY_SELF*np.eye(2)-MEMORY_CROSS*np.fliplr(np.eye(2))
    return matrix

W=build_weights()
tau,gain,theta,rho=np.zeros((4,n))
for stage,ks in enumerate(stages):
    for k in ks:
        for ix,p in [(blocks[k][:N],E_PARAMS[stage]),(blocks[k][N:],I_PARAMS[stage])]:
            tau[ix],gain[ix],theta[ix],rho[ix]=p
for ix in range(132,136):
    tau[ix],gain[ix],theta[ix],rho[ix]=MEMORY_PARAMS
hi=1/(1+rho)
conds=np.array(list(product(range(N),DIRECTIONS,STEPS)))
C=np.zeros((24,n))
U=np.zeros((24,n))
expected=[]
for k,ks in enumerate(stages):
    for j in ks:
        C[6*k:6*k+6,6*j:6*j+6]=np.eye(6)
for j,(l,di,s) in enumerate(conds):
    U[j,[l,132+int(di==1),134+s-1]]=11
    expected.append([l,(l+di)%6,(l+di+di*s)%6,(l+2*di+di*s)%6])
expected=np.array(expected)
desired=42+6*(2*(conds[:,1]==1).astype(int)+conds[:,2]-1)+expected[:,-1]

def field(x,h,th=theta,ta=tau,ga=gain,rh=rho):
    return (-x+(1-rh*x)*expit(ga*(h-th)))/ta

def rk(x,f,dt):
    a=f(x); b=f(x+dt*a/2); c=f(x+dt*b/2); e=f(x+dt*c)
    return x+dt*(a+2*b+2*c+e)/6

def simulate(J=W,b=None,duration=16.,amp=11.,end=160.,dt=.4):
    if b is None: b=np.zeros(n)
    t=np.arange(0,end+dt/2,dt)
    X=np.zeros((24,len(t),n))
    us=U*(amp/11.)
    for k,tt in enumerate(t[:-1]):
        u=us if tt<duration else 0.
        X[:,k+1]=rk(X[:,k],lambda x:field(x,x@J.T+b+u),dt)
    return t,X

def decode(X):
    E=X[:,:,:66].reshape(len(X),X.shape[1],11,6)
    ev=np.full((len(X),4),-1,int); ts=ev.copy()
    for j in range(len(X)):
        last=-1
        for k,ks in enumerate(stages):
            a=E[j][:,list(ks),:].sum(axis=1)
            peak=a.max(axis=1)
            margin=peak-np.partition(a,-2,axis=1)[:,-2]
            nxt=E[j][:,list(stages[k+1]),:].max(axis=(1,2)) if k<3 else np.zeros(X.shape[1])
            hits=np.flatnonzero((np.arange(len(a))>last)&(peak>.32)&(margin>.08)&(nxt<.2))
            if len(hits):
                last=hits[0]; ev[j,k]=a[last].argmax(); ts[j,k]=last
    return ev,ts

def terminal(z,des=desired):
    other=np.where(np.arange(42,66)[None,:]!=des[:,None],z[:,42:66],0.)
    return (z[np.arange(len(z)),des]>.32)&(other.max(axis=1)<.08)&(z[:,np.r_[0:42,132:136]].max(axis=1)<.08)

def jac(z,J=W,b=None):
    if b is None: b=np.zeros(n)
    q=expit(gain*(J@z+b-theta))
    return ((1-rho*z)*gain*q*(1-q)/tau)[:,None]*J-np.diag((1+rho*q)/tau)

def solve(z,J=W,b=None):
    if b is None: b=np.zeros(n)
    f=lambda x:field(x,J@x+b)
    r=root(f,z,jac=lambda x:jac(x,J,b),tol=1e-10)
    x=r.x; res=np.max(abs(f(x))); lam=eigvals(jac(x,J,b)).real.max()
    return x,float(res),float(lam),bool(res<1e-8 and np.all(x>=-1e-8) and np.all(x<=hi+1e-8) and lam<0)

ARRAY_HASHES={
    'W':'34291ab1a5bf53d39680501faeeb42f9230c21891f5bbe5f64ac1062e60c9497',
    'theta':'3938c7b13d0a93a8769061abf244f6fd5e55bd209b058c579b9947bc55f06d17',
    'tau':'df41cdf3b5a486ce40170817cd8236cb8dc86acbacf86916fccde4c6cb33d3ab',
    'gain':'e021187230a6a40edcad7f92458d9cd2218b6c4a630692c9cfa182c6a610e8e1',
    'rho':'b0568d0a8d1132e9c79f4c200ac16bf759b21b11a4a4b6bb6f4eb1106de96aca',
    'conditions':'cc05c92f5e49a2b3143f942bd8808e61c93ea1b63c91d335b35830267d30bdf5',
}

def self_test(checkpoint=None):
    arrays=dict(W=W,theta=theta,tau=tau,gain=gain,rho=rho,conditions=conds)
    for k,a in arrays.items():
        digest=hashlib.sha256(np.ascontiguousarray(a,dtype='<i8' if k=='conditions' else '<f8').tobytes()).hexdigest()
        assert digest==ARRAY_HASHES[k],(k,digest)
    assert W.shape==(136,136) and np.count_nonzero(W)==1028
    if checkpoint:
        with np.load(checkpoint,allow_pickle=False) as saved:
            for k,a in arrays.items(): assert np.array_equal(saved[k],a),k
    t,X=simulate()
    ev,ts=decode(X)
    assert np.all(ev==expected)
    assert terminal(X[:,-1]).all()
    rr=[solve(x) for x in X[:,-1]]
    roots=np.array([r[0] for r in rr])
    assert all(r[3] for r in rr) and terminal(roots).all()
    if checkpoint:
        with np.load(checkpoint,allow_pickle=False) as saved:
            assert np.allclose(saved['roots'],roots,rtol=0,atol=1e-8)
    print('Canonical array hashes: PASS; nonzero weights: 1028')
    print('Staged sequence: 24/24; terminal: 24/24; target stable roots: 24/24')
    print('Max root residual:',max(r[1] for r in rr),'max real eigenvalue:',max(r[2] for r in rr))
    return t,X,roots

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint',help='Optional original R4_EI_checkpoint.npz')
    p.add_argument('--output',help='Optional new NPZ containing canonical teacher parameters and regenerated trajectories')
    args=p.parse_args()
    t,X,roots=self_test(args.checkpoint)
    if args.output:
        from pathlib import Path
        if Path(args.output).exists(): raise FileExistsError(args.output)
        np.savez_compressed(args.output,W=W,theta=theta,tau=tau,gain=gain,rho=rho,conditions=conds,time=t,activity=X,roots=roots)
