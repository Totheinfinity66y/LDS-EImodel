"""Locked small replication only. Does not submit to Slurm."""
from joint import *
def confirm(folder):
 rows=[dict(**{k:v for k,v in row.items() if k!='seed'},seed=seed) for seed in (43001,43002,43003) for row in configurations('replicate')[:4]]
 start(rows,folder/'base')
 process(folder/'base',folder/'joint')
if __name__=='__main__':confirm(Path(sys.argv[1]))
