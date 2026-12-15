"""Small reusable templates. Supply actual arrays/tables; no synthetic defaults."""
from pathlib import Path
import matplotlib.pyplot as plt

def setup():
    plt.style.use(Path(__file__).resolve().parents[1]/'styles/scientific.mplstyle')

def export(fig,stem):
    p=Path(stem);p.parent.mkdir(parents=True,exist_ok=True)
    for ext in ('png','pdf','svg'):fig.savefig(p.with_suffix('.'+ext),bbox_inches='tight')
