from verify import *
def bench(X,eps,refit):
 m=Transient(3,3,1,1,eps=eps)
 if refit:
  m.fit(X)
 else:
  p=Regulated(3,3,1,1).fit(X)
  m.prep();m.A=p.A;m.W=p.W
 ids=np.arange(24)
 # Measured teacher-compressed states for rapid screening only.
 x=np.zeros((24,17));x[:,:3]=gray[l]*.5;x[:,3]=(v+1)/4;x[:,4]=(2-s)*.5
 Z=goX(m,x)
 readfit(m,Z,X)
 z=m.read(Z.reshape(-1,m.n)).reshape(len(Z),24,7)
 print(eps,refit,int(events(z,ids)[0].sum()),int(events(z[::10],ids)[0].sum()),int((z.argmax(-1)==E5().read(X[680:]).argmax(-1)).sum()),Z[-1,:,5:].max(),flush=True)
