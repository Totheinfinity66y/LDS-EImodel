from train import *
# Attractor robustness screening on independent random mixed initial states (validation).
df=pd.read_csv(OUT/'search_LDS.csv'); df=df[(df.jitter==48)&(df.jLDS==48)&(df.jearlyS==0)].copy(); print('jitter pass',len(df),flush=True)
rng=np.random.default_rng(928); ids=np.repeat(np.arange(24),6); noise=.5*rng.random((len(ids),N)); valid=[]
# unique self/lat values; select minimal write/sens among successful candidates, strength of writing can affect basin via detectors.
for row in df.itertuples():
 W,B=build(row.self,row.lat,row.write,row.sens)
 # initialize physical terminal target patterns and solve equilibrium.
 z=np.zeros((24,N));
 for k,g in enumerate(G): z[np.arange(24),g[TARGET[:,k]]]=.5;z[np.arange(24),g[TARGET[:,k]]+10]=.5
 z,info=roots_for(W,np.zeros(N),z)
 if not np.all((info[:,0]<1e-8)&(info[:,1]<0)&(info[:,2]>0)&good(z,np.arange(24))):continue
 zs=np.concatenate([.7*z[ids]+.3*noise,.5*z[ids]+.5*noise]); zz=simulate(W,B,np.zeros((len(zs),201,6)),x0=zs,save=False);sc=good(zz,np.tile(ids,2)).reshape(2,-1).sum(1)
 valid.append([row.self,row.lat,row.write,row.sens,*sc,info[:,1].max()])
v=pd.DataFrame(valid,columns=['self','lat','write','sens','recover30','recover50','alpha']);v.to_csv(OUT/'basin_validation_search.csv',index=False);v=v.sort_values(['recover30','recover50','self','lat','write','sens'],ascending=[False,False,True,True,True,True]); print(v.head(12).to_string(index=False),flush=True);row=v.iloc[0];W,B=build(*row[['self','lat','write','sens']]); t,u,ids,st,en=inputs();X=simulate(W,B,u); z,info=roots_for(W,np.zeros(N),X[:,-1]);np.savez(OUT/'teacher.npz',W=W,B=B,X=X,u=u,t=t,st=st,en=en,ids=ids,params=row[['self','lat','write','sens']].to_numpy(),theta=TH,tau=TAU,gain=GAIN,roots=z,root_info=info); print('chosen',row.to_dict(),flush=True)
