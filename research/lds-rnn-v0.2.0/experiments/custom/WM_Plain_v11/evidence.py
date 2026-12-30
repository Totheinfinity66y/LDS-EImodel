"""Bundle audits for a finished small experiment, never trains."""
from audit import *
import shutil, tarfile
def bundle(root,out):
 out.mkdir(exist_ok=True)
 weights={};cp=[];fail=[]
 for folder in ('check','replicate','cal','joint','locked/base','locked/joint'):
  for path in (root/folder).glob('*'):
   if path.suffix in ('.csv','.json'):
    dest=out/folder/path.name;dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(path,dest)
  for d in sorted((root/folder).glob('*/done.json')):
   name=d.parent.name;rec=load(d)
   for fn,h in rec['hashes'].items():assert sha(d.parent/fn)==h
   for k,v in np.load(d.parent/'weights.npz').items():
    weights[folder.replace('/','_')+'_'+name+'_'+k]=v
   if folder!='locked/joint':continue
   b=load(root/'locked/base'/name/'done.json')['checkpoints']['work']
   hist=np.loadtxt(d.parent/'history.csv',skiprows=1,delimiter=',',ndmin=2)
   for ceiling in (5,6,7,8):
    rows=[x for x in hist if x[-1]+b['cpu']<=ceiling and x[0]*rec['unit']+b['cost']<=9.e9]
    if not rows:continue
    k=min(rows,key=lambda x:(-min(x[4:6]),-sum(x[4:6]),x[1]))
    cp.append(dict(arm=name[0],seed=name[1:],cpu_cap=ceiling,eval_budget=int(rows[-1][0]),selected=int(k[0]),dt1=int(k[4]),dt02=int(k[5])))
   with open(d.parent/'trials.csv') as f:rr=list(csv.DictReader(f))
   for de in (40,60,80,1000):
    r=[z for z in rr if int(z['delay'])==de and float(z['dt'])==1];assert len(r)==24
    fail.append(dict(arm=name[0],seed=name[1:],delay=de,quiet=sum(int(z['quiet']) for z in r),correct_order=sum(int(z['event']) for z in r),strict=sum(int(z['strict']) for z in r)))
 for f in root.glob('*.log'):shutil.copyfile(f,out/f.name)
 write_csv(out/'paired_cpu.csv',cp);write_csv(out/'failure.csv',fail)
 for l in (5,6,7,8):
  print('dual',l,[(a,sum(x['dt1']==x['dt02']==24 for x in cp if x['cpu_cap']==l and x['arm']==a)) for a in 'ABCD'])
 np.savez_compressed(out/'students.npz',**weights)
 with tarfile.open(out/'records.tar.xz','x:xz') as tf:
  for folder in ('check','replicate','cal','joint','locked/base','locked/joint'):
   for path in sorted((root/folder).glob('*/*')):
    if path.name in ('trials.csv','done.json') or (folder=='locked/joint' and path.name=='history.csv'):
     tf.add(path,arcname=str(path.relative_to(root)))
if __name__=='__main__':bundle(Path(sys.argv[1]),Path(sys.argv[2]))
