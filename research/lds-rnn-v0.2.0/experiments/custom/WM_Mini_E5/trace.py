from core import *
def teacher(dt=.2):
 m=E5();u,ids=inputs(dt);x=np.zeros((24,128));X=[x]
 for i in range(len(u)+round(160/dt)):
  x=step(m,x,u[i] if i<len(u) else None,136<=i*dt<152,dt)
  X.append(x)
 return np.array(X)
