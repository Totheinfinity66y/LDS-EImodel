from pathlib import Path
import sys,os,ast,hashlib,json,runpy,types,numpy as np,matplotlib.pyplot as plt,random
home=Path('runs/panels').resolve()
src=home/'_sources/0';ospath=Path.cwd()
spec=json.loads(Path('examples/sources.json').read_text())[0]
def check(p):
 b=(src/p).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==spec['files'][p]
 return b.decode('utf8')
tree=ast.parse(check('lib_rnns.py'))
mod=types.ModuleType('lib_rnns')
mod.plt=plt;mod.np=np
exec(compile(ast.Module(body=[fn for fn in tree.body if isinstance(fn,ast.FunctionDef) and fn.name=='set_plot'],type_ignores=[]),'<set_plot>','exec'),mod.__dict__)
sys.modules['lib_rnns']=mod
orig=plt.savefig
for row in ('ABCD','EFGH','IJKL'):
 d=home/'02_Beiran'/row
 d.mkdir(parents=True,exist_ok=True)
 os.chdir(d)
 plt.close('all');plt.rcdefaults()
 np.random.seed(42);random.seed(42)
 def save(name,*args,**kw):
    print(name,flush=True)
    fig=plt.gcf()
    if name.endswith('_A.pdf'):
        fig.set_layout_engine('none')
        for j,ax in enumerate(fig.axes):
            if j<4:
                ax.set_position([.194+j%2*.314,.44-(j//2)*.314,.263,.263])
            else:
                ax.set_xticks([]);ax.set_yticks([])
                top=j<6
                for side,sp in ax.spines.items():sp.set_visible(side==('bottom' if top else 'left'))
                if top:
                    ax.set_position([.194+(j-4)*.314,.79,.263,.085])
                    ax.set_ylim(0,1.04*max([rect.get_height() for rect in ax.patches]+[max(line.get_ydata()) for line in ax.lines]))
                else:
                    ax.set_position([.85,.44-(j-6)*.314,.077,.263])
                    ax.set_xlim(0,1.04*max([rect.get_width() for rect in ax.patches]+[max(line.get_xdata()) for line in ax.lines]))
    if name.endswith('_B.pdf'):
        ax=fig.axes[0]
        ax.text(-.14,.5,r'$\sigma_{mn}\,=$',transform=ax.transAxes,ha='right',va='center',fontsize=14)
        fig.set_layout_engine('none')
        ax.set_position([.22,.16,.62,.62])
        for t in ax.texts:
            t.set_fontsize(11 if t.get_text().startswith('$') else 9.0)
        ax.tick_params(length=0,pad=4,labelsize=8.2)
    if name.endswith('Fig2_C1.pdf'):
        fig.set_layout_engine('none')
        ax=fig.axes[0];bar=fig.axes[1]
        ax.set_position([.14,.16,.72,.76])
        bar.set_axes_locator(None)
        bar.set_box_aspect(None)
        bar.set_position([.925,.19,.032,.7])
    kw.update(bbox_inches='tight',pad_inches=.065)
    for ext in ['pdf','png','svg']:
        orig(Path(name).with_suffix('.'+ext),*args,dpi=300,**kw)
 plt.savefig=save
 name='C_Fig3_'+row+'.py'
 code=check(name)
 ns={'__name__':'__main__'}
 exec(compile(code,name,'exec'),ns)
 np.savez_compressed('panel_data.npz',**{k:v for k,v in ns.items() if isinstance(v,np.ndarray) and v.dtype.kind in 'ufic' and v.size<2e6})
 print(row,'done')
