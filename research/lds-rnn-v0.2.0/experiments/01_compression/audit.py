from train import *
from itertools import combinations
v=pd.read_csv(OUT/'basin_validation_search.csv'); vals=[]
for row in v.itertuples():
 W,B=build(row.self,row.lat,row.write,row.sens); z=[]
 for l,d,s in TARGET:
  x=np.zeros(N);x[[l,6+d,8+s,l+10,16+d,18+s]]=.5
  for g in G:
   win=int(g[np.argmax(x[g])]);other=next(int(a) for a in g if a!=win);y=x.copy();y[[other,other+10]]=.5;z.append(y)
 z=np.array(z); zz=simulate(W,B,np.zeros((len(z),201,6)),x0=z,save=False); mixed=sum(np.any(np.column_stack([(zz[:,g]>.32).sum(1)>1 for g in G]),axis=1)); vals.append([row.self,row.lat,row.write,row.sens,row.recover30,row.recover50,mixed])
a=pd.DataFrame(vals,columns=['self','lat','write','sens','recover30','recover50','mixed']);a.to_csv(OUT/'mixed_search.csv',index=False);print(a.sort_values(['mixed','recover30','recover50'],ascending=[True,False,False]).head(20).to_string(index=False))
r=a.sort_values(['mixed','recover30','recover50','self','lat','write','sens'],ascending=[True,False,False,True,True,True,True]).iloc[0]; print('chosen single competition',r.to_dict()); W,B=build(*r[['self','lat','write','sens']]);t,u,ids,st,en=inputs();X=simulate(W,B,u);z,info=roots_for(W,np.zeros(N),X[:,-1]);np.savez(OUT/'teacher.npz',W=W,B=B,X=X,u=u,t=t,st=st,en=en,ids=ids,params=r[['self','lat','write','sens']].to_numpy(),theta=TH,tau=TAU,gain=GAIN,roots=z,root_info=info)
