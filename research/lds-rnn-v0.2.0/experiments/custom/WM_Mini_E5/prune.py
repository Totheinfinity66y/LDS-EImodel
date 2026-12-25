from core import *
def scan():
 for t in (0,.01,.1,.3,.5,1,2,3,4,5):
  m=E5(t);print('threshold',t,m.p,quick(m),m.mask,flush=True)
 for t in [2,.3]:
  keep=[]
  for i in list(range(127,55,-1))+list(range(10,56)):
   m=E5(t,keep+[i]);r=quick(m)
   if r==[24]*4:keep.append(i)
   print('unit',t,i,m.p,r,keep,flush=True)
if __name__=='__main__':scan()
