"""Read the independent curve coordinates of Fig. 1 in arXiv:1811.07592.

Both Fig. 1 versions have the same traces. Fig. 2 differs and must not be
recovered from this preprint. No pixels or raster crops are used. Coordinates
are calibrated from the figure's own tick marks, not the simulation output.
"""
from pathlib import Path
import sys, json, hashlib
import numpy as np
import pymupdf as fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter

def vertices(row):
    seg=row['items']
    assert all(s[0]=='l' for s in seg)
    return np.asarray([tuple(z[1]) for z in seg]+[tuple(seg[-1][2])])

def draw(fig,ax,root,stem,series):
    for side in ['top','right']:
        ax.spines[side].set_visible(False)
    for ext,meta in [('svg',{'Date':None}),('pdf',{'CreationDate':None}),('png',{})]:
        fig.savefig(root/(stem+'.'+ext),dpi=300,pad_inches=.07,bbox_inches='tight',metadata=meta)
    plt.close(fig)
    np.savez_compressed(root/(stem+'.npz'),**series)

def main(pdf,out):
    pdf=Path(pdf)
    root=Path(out);root.mkdir(exist_ok=True,parents=True)
    with fitz.open(pdf) as doc: a=doc[3].get_drawings()
    assert len(a)==128 and len(a[111]['items'])==29 and len(a[125]['items'])==16
    info=dict(source='https://arxiv.org/pdf/1811.07592',figure='Fig. 1, p4',published='https://doi.org/10.1371/journal.pcbi.1007655.g001',
              source_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),provenance='Recovered printed display paths, not measured time series or an independent run',panels={})
    style={'font.family':'DejaVu Sans','font.size':16,'axes.labelsize':19,'axes.linewidth':1.94,
           'xtick.major.width':1.8,'ytick.major.width':1.8,'xtick.major.size':5,'ytick.major.size':5,
           'axes.labelpad':8,'axes.grid':False,'axes.labelcolor':'k','xtick.color':'k','ytick.color':'k',
           'svg.fonttype':'none','pdf.fonttype':42,'mathtext.fontset':'cm','svg.hashsalt':'bondanelli-arxiv'}
    with plt.rc_context(style):
        for name,pi,xt,yt,xunits,yunits,box in [
            ('g05_1A',list(range(11,21)),(2,6),(8,10),(0,40),(-.1,0),0),
            ('g09_1A',list(range(34,44)),(25,29),(31,33),(0,40),(-.25,0),23),
            ('g05_1B',[65,47],(54,58),(60,64),(-1,0),(-.5,.5),46),
            ('g09_1B',[92,74],(81,85),(87,91),(0,1),(-.5,.5),73),
            ('g05_1C',[125],(116,120),(122,124),(0,40),(0,1),114),
            ('g09_1C',[111],(102,106),(108,110),(0,40),(0,1),100)]:
            B=name.endswith('B');A=name.endswith('A')
            from_pt=np.array([[a[i]['rect'].x0,a[j]['rect'].y0] for i,j in zip(xt,yt)])
            to_unit=np.array([xunits,yunits],float).T
            def calibrate(x):
                return to_unit[0]+(np.asarray(x)-from_pt[0])*(to_unit[1]-to_unit[0])/(from_pt[1]-from_pt[0])
            b=a[box]['rect']
            bottom_left,top_right=calibrate([[b.x0,b.y1],[b.x1,b.y0]])
            size=np.array([b.width,b.height])*.0445
            fig=plt.figure(figsize=size+[1.3,1.2])
            ax=fig.add_axes([1/(size[0]+1.3),.85/(size[1]+1.2),size[0]/(size[0]+1.3),size[1]/(size[1]+1.2)])
            ax.set_xlim(bottom_left[0],top_right[0]);ax.set_ylim(bottom_left[1],top_right[1])
            arrays=dict(tick_coordinates=from_pt,tick_units=to_unit)
            for j,i in enumerate(pi):
                z=calibrate(vertices(a[i]))
                color=a[i]['color'] or a[i]['fill']
                if B and j==1:
                    ax.fill(*z.T,fc=color,ec=color,lw=a[i]['width']*3.2,joinstyle='miter',zorder=4)
                    arrays['arrow']=z
                    continue
                ax.plot(*z.T,color=color,lw=a[i]['width']*3.2,solid_capstyle='butt',solid_joinstyle='round')
                arrays[f'trace_{j}']=z
                arrays[f'rgb_{j}']=color
            if B:
                ax.set(xlabel='PC 1',ylabel='PC 2',xticks=np.linspace(*xunits,3),yticks=[-.5,0,.5])
                ax.spines['bottom'].set_bounds(*xunits);ax.spines['left'].set_bounds(*yunits)
                ax.spines['bottom'].set_position(('outward',(a[xt[0]]['rect'].y0-b.y1)*3.2))
                for label in ax.get_xticklabels()+ax.get_yticklabels():
                    label.set_fontfamily('DejaVu Serif')
            else:
                ax.set(xlabel='time',xticks=[0,20,40],yticks=yunits)
                if A:
                    ax.set_ylabel(r'Firing rates $r_i$')
                    ax.yaxis.set_major_formatter(FormatStrFormatter('%.1f' if name.startswith('g05') else '%.2f'))
                    for label in ax.get_yticklabels():label.set_fontfamily('DejaVu Serif')
                else:ax.set_ylabel(r'Norm $\|\mathbf{r}\|$')
            info['panels'][name]={'path_indices':pi,'tick_indices':[xt,yt],
                 'axes':['PC 1','PC 2'] if B else ['time','r_i' if A else 'norm'],
                 'calibration_max_error':float(np.max(np.abs(calibrate(from_pt)-to_unit)))}
            if name.endswith('C'):
                z=arrays['trace_0']
                assert abs(z[0,1]-1)<1e-3
                info['panels'][name]['peak_display_vertex']=z[z[:,1].argmax()].tolist()
            draw(fig,ax,root,name,arrays)
    (root/'publication.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    (root/'README.md').write_text("""# Bondanelli & Ostojic · Figure 1

Source [arXiv 1811.07592, p. 4](https://arxiv.org/pdf/1811.07592) and [published figure](https://doi.org/10.1371/journal.pcbi.1007655.g001).
Each curve was recovered from the preprint's vector vertices, calibrated against the corresponding axes, then plotted independently. The plotted vertices need not be all original observations. The ten unit traces cannot reconstruct all 200 units, and the plotted PC curves and norm curves were read separately. The published Figure 2 changed from the preprint and is treated independently. These are graphical reconstructions, not reruns of the original random draws.
""",encoding='utf8')
    return info

if __name__=='__main__':print(json.dumps(main(sys.argv[1],sys.argv[2]),indent=2))
