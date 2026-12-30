"""Windows/Unix audit. No compiler, Slurm or training invoked."""
from runner import *
import zipfile
def verify_archive(name,count):
 with zipfile.ZipFile(ROOT/'data'/name) as f:
  assert f.testzip() is None
  done=sorted(k for k in f.namelist() if k.endswith('/done.json'))
  assert len(done)==count
  for k in done:
   rec=json.loads(f.read(k))
   if name=='pilot02.zip':assert rec['code']==stamp()
   for fn,h in rec['hashes'].items():assert hashlib.sha256(f.read(k[:-9]+fn)).hexdigest()==h
 return len(done)
def main():
 a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);a.add_argument('--config',type=Path,required=True);args=a.parse_args()
 assert __debug__ and load(args.config)['mode']=='audit'
 folder=args.output/'metrics';folder.mkdir(parents=True,exist_ok=True)
 for line in (ROOT/'SHA256SUMS').read_text().splitlines():
  h,k=line.split('  ',1);assert sha(ROOT/k)==h,k
 info=dict(error=audit(),sizes={k:len(getrows(k)) for k in ['pilot','dev','confirm','controls']},archives=[verify_archive('pilot01.zip',16),verify_archive('pilot02.zip',28)])
 assert list(info['sizes'].values())==[28,528,880,80]
 dump(folder/'audit.json',info);print('AUDIT_OK',info)
if __name__=='__main__':main()
