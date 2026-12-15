from run import *
out={}
# R3 excitatory populations across S or D may not be interchangeable; try both. No checkpoint overwritten on failure.
for name,parts,ip in [('120',[[7,8,9,10],[3,4],[5,6]],[[1,2],[3,4,5,6]]),('120_alt',[[7,8,9,10],[3,5],[4,6]],[[1,2],[3,4,5,6]]),('114',[[7,8,9,10],[3,4,5,6]],[[1,2],[3,4,5,6]]),('108',[[7,8,9,10],[3,4,5,6],[1,2]],[[1,2],[3,4,5,6]])]:
 m=model(parts,ip);t,X,ids,c,c2=trial(m);y,e=staged(t,X,m);a=(y==SEQ[ids]);out[name]={'total':56+len(m[1]),'exact':int(a.all(1).sum()),'position':a.sum(0).tolist()};print(name,out[name],flush=True)
json.dump(out,open(P/'deeper.json','w'),indent=2)
# Final independent data with seeds not used for model choice.
p=np.load(P/'best.npz');m=tuple(p[k] for k in ['inv','rep','W','cross','bias','tau','gain','theta','rho']);coef,inter=p['coef'],p['inter'];out={}
for name,seed,rep,jit,noise,delay,ind,pert in [('standard',4411,1,False,0,40,False,False),('jitter',4412,10,True,.025,100,False,False),('long',4413,1,False,0,400,False,False),('ind',4414,1,False,0,40,True,False),('pert',4415,4,True,.025,40,False,True)]:
 t,X,ids,c,c2=trial(m,seed,rep,jit,noise,delay,ind,pert,end=120);s=score(t,X,ids,m,coef,inter);s.update(comp=c,comp_after=c2);out[name]=s;print(name,s,flush=True)
json.dump(out,open(P/'final.json','w'),indent=2)
