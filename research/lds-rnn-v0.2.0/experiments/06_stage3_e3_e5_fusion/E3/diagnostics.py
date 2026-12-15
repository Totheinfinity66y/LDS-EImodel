from run import *
from shared import simulate_shared,G,m as shared_m
from scipy.linalg import eigvals
from scipy.optimize import root
from scipy.linalg import block_diag
p=np.load(P/'shared128.npz');g=np.load(P/'shared128_gate.npz');sc=float(g['scale']);coef,inter=p['coef'],p['inter'];m=shared_m
# fresh full test, using full continuous simulation through encoding, no reset at cue
out={'tests':{}}
for name,seed,rep,jit,noise,delay,ind,pert in [('standard',7011,1,False,0,40,False,False),('jitter',7012,10,True,.025,100,False,False),('long',7013,1,False,0,400,False,False),('ind',7014,1,False,0,40,True,False),('pert',7015,4,True,.025,40,False,True)]:
 t,X,ids,c,c2,pre=simulate_shared(sc,seed,rep,jit,noise,delay,ind,end=120,pert=pert);s=score(t,X,ids,m,coef,inter);s.update(comp=c,comp_after=c2,pre=pre);out['tests'][name]=s;print(name,s,flush=True)
# 24 full coupled zero-input fixed points: persistent C->D relation currents are active, retrieval cue absent.
inv,ix,W,B,b,ta,ga,th,rho=m;n=len(ix);z,ids=comp(7020);rc,ic=roots_for(wc,biasc,z)
A=block_diag(wc,W);A[56:,:56]=G*sc;bb=np.r_[biasc,b];ta=np.r_[TAU,ta];ga=np.r_[GAIN,ga];th=np.r_[TH,th];rho=np.r_[np.ones(56),rho]
def fieldfull(x):return (-x+(1-rho*x)*expit(ga*(x@A.T+bb-th)))/ta
def jacfull(x):
 q=expit(ga*(A@x+bb-th));return (((1-rho*x)*ga*q*(1-q))/ta)[:,None]*A-np.diag((1+rho*q)/ta)
rs=[];stats=[]
for i in range(24):
 z0=np.r_[rc[i],np.zeros(n)];rr=root(fieldfull,z0,jac=jacfull,tol=1e-10);x=rr.x;rs.append(x);stats.append([float(np.max(abs(fieldfull(x)))),float(eigvals(jacfull(x)).real.max()),float(np.all(x>=-1e-8) and np.all(x<=1/(1+rho)+1e-8))])
rs=np.array(rs);st=np.array(stats);dist=np.linalg.norm(rs[:,None]-rs[None,:],axis=-1);valid=(st[:,0]<1e-8)&(st[:,1]<0)&(st[:,2]>0)&good(rs[:,:56],ids);out['roots']={'correct_stable':int(valid.sum()),'max_residual':float(st[:,0].max()),'max_real_eigenvalue':float(st[:,1].max()),'min_distance':float(dist[~np.eye(24,dtype=bool)].min())};print('roots',out['roots'],flush=True)
x=.9*np.repeat(rs,24,axis=0)+.1*np.tile(rs,(24,1));lab=np.repeat(ids,24)
for _ in range(400):x=rk(x,fieldfull,.2)
out['recovery']={'correct':int(good(x[:,:56],lab).sum()),'total':576,'within_1e-3':int((np.linalg.norm(x-np.repeat(rs,24,axis=0),axis=1)<1e-3).sum())};print('recovery',out['recovery'],flush=True)
# Phase-specific functional disconnection: C still stores memory; suppress only outgoing C rule currents during retrieval.
def decode_seq(t,X):
 pred=(X@coef.T+inter).argmax(-1);return [p[np.flatnonzero((p!=6)&(p!=np.r_[6,p[:-1]]))].tolist() for p in pred]
for name,lesion in [('D_channels',[6,7]),('S_channels',[8,9]),('all_rules',[6,7,8,9]),('control_C_inhibitory',[10,11])]:
 t,X,ids,c,c2,_=simulate_shared(sc,7030,lesion=lesion,end=120);s=score(t,X,ids,m,coef,inter);s.update(comp=c,comp_after=c2);out.setdefault('disconnect',{})[name]=s;print('disconnect',name,s,flush=True)
# Change just the outgoing rule information, leaving memory state intact; test intended counterfactual sequence.
for name,swap,col in [('reverse_D',(6,7),1),('flip_S',(8,9),2)]:
 t,X,ids,c,c2,_=simulate_shared(sc,7031,swap=swap,end=120);seq=decode_seq(t,X);alt=CONDS[ids].copy();alt[:,col]=(-alt[:,col] if col==1 else 3-alt[:,col]);target=np.array([[l,(l+d)%6,(l+d+d*s)%6,(l+2*d+d*s)%6] for l,d,s in alt]);out.setdefault('counterfactual',{})[name]={'correct':sum(a==b.tolist() for a,b in zip(seq,target)),'total':len(ids),'original_memory_correct':c2,'original_seq_correct':sum(a==b.tolist() for a,b in zip(seq,SEQ[ids]))};print(name,out['counterfactual'][name],flush=True)
# Check cross-phase necessity by clamping actual C rule state in the encoding simulation only.
for name,lesion in [('D_cells',[6,7]),('S_cells',[8,9]),('control_E',[20,21])]:
 t,u,ids,_,_=inputs(7032,dt=.2);x=np.zeros((len(ids),56));
 for k in range(len(t)-1):
  x[:,lesion]=0;v=u[:,k]@bc.T
  def ff(a):
   f=field(a,a@wc.T+biasc+v);f[:,lesion]=0;return f
  x=rk(x,ff,.2)
 out.setdefault('encoding_lesion',{})[name]={'LDS_correct':int(good(x,ids).sum()),'factor_correct':[int((x[:,a].argmax(1)==TARGET[ids,j]).sum()) for j,a in enumerate([np.arange(6),np.arange(6,8),np.arange(8,10)])]};print('enc lesion',name,out['encoding_lesion'][name],flush=True)
json.dump(out,open(P/'diagnostics128.json','w'),indent=2)
