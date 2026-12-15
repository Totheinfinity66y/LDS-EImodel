"""Import and use in a research-specific renderer after planning panels."""
import matplotlib.pyplot as plt
from common import setup,export

def make_panels(nrows,ncols,figsize,sharex=False,sharey=False):
    setup();fig,axs=plt.subplots(nrows,ncols,figsize=figsize,sharex=sharex,sharey=sharey,squeeze=False,layout='constrained');return fig,axs

def label_panel(ax,index,title):
    ax.set_title(f'{chr(65+index)}  {title}',loc='left')
