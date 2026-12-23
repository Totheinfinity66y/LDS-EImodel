"""Standalone quantitative panel reconstructions for Dubreuil et al. 2022 Figs 3 and 4.
Usage: python dub_panels.py AUTHOR_ROOT OUTPUT [--seed 42].
Consumes three exact author files under AUTHOR_ROOT/models. No pickle payload
is read, no external scripts executed, no network training or data downloads.
Reference: adrian-valente/populations_paper_code, fig3_{rdm,romo}.ipynb,
modules.py, clustering.py, romo.py, mante.py, rdm.py, train_mante_main.py.
"""
from pathlib import Path
import os, hashlib, argparse, zipfile, json, logging
logging.getLogger("fontTools.ttLib.tables._h_e_a_d").setLevel(logging.ERROR)
for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from sklearn.mixture import BayesianGaussianMixture
from threadpoolctl import threadpool_limits
from matplotlib.offsetbox import AnchoredOffsetbox,HPacker,TextArea

SPECS={
 'rdm':('rdm_lr_fig2.pt','4bf429668be00aad8eb84efc70fb661710431a713d73966dc1d5d45290ed30e5',512,1,1,[3130,3118,9310,5186,1062,9298,7242]),
 'romo':('romo_rank2_500.pt','12a34d62a19529eebcfea0cbafdc5c7579a293c03b5b2a5cd5ab83f87ffcc16f',500,2,1,[11044,13052,1008,5016,9036,9024,13064]),
 'mante':('mante_rank1_4096.pt','337cc1efc83d41f5559ed892eca8431230dd34386b137c64d9e4595598e6c419',4096,1,4,[140468403039952,140468400882976,140468403209648,140468402792752,140468403473296,140468403554896,140468400823376])}
def weights(root,task,raw=False):
    name,sha,N,R,D,indices=SPECS[task]
    file=Path(root)/'models'/name
    data=file.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha: raise ValueError('Require original upstream model: '+name)
    shapes=[(D,N),(D,),(N,R),(N,R),(N,),(1,),(N,)]
    if task=='mante':
        with zipfile.ZipFile(file) as z:
            v=[np.frombuffer(z.read('archive/data/'+str(i)),dtype='<f4').reshape(s).copy() for i,s in zip(indices,shapes)]
    else:
        v=[np.frombuffer(data,offset=i,count=int(np.prod(s)),dtype='<f4').reshape(s).copy() for i,s in zip(indices,shapes)]
    wi,si,m,n,wo,so,h=v
    if np.any(h): raise ValueError('unexpected initial state')
    if task=='romo':
        n=n.ravel().reshape(R,N).T.copy()  # stored with strides (1,N)
        u,s,vt=np.linalg.svd(m@n.T,full_matrices=False)
        m=u[:,:R]*np.sqrt(s[:R])
        n=vt[:R].T*np.sqrt(s[:R])
    if raw:return m,n,wi,wo
    return m,n,wi*si[:,None],wo*so[0]

def run(w,X,rng,noise=0,record=False):
    m,n,wi,wo=w
    N=len(m);B,T,_=X.shape
    h=np.zeros((B,N),dtype=np.float32)
    r=h.copy()
    output=np.zeros((B,T))
    if record:rates=np.zeros((B,T+1,N),dtype=np.float32)
    for j in range(T):
        feedback=((r@n)@m.T)/N
        h=.8*h+.2*(feedback+X[:,j,:]@wi)
        if noise:h+=noise*rng.standard_normal(h.shape,dtype='f4')
        np.tanh(h,out=r)
        output[:,j]=(r@wo)/N
        if record:rates[:,j+1]=r
    if record:return output,rates
    return output

def resample(w,rng,z=None):
    """Equivalent to to_support_net: zero means and within-group sample covariance."""
    m,n,wi,wo=w
    R=m.shape[1];N=len(m)
    if z is None:z=np.zeros(N,int)
    q=np.column_stack([m,n,wi.T,wo])
    draw=np.empty_like(q)
    for g in np.unique(z):
        mask=z==g
        ev,b=np.linalg.eigh(np.cov(q[mask].T))
        draw[mask]=rng.standard_normal((mask.sum(),len(ev)))@(b*np.sqrt(np.maximum(ev,0))).T
    return draw[:,:R],draw[:,R:2*R],draw[:,2*R:-1].T,draw[:,-1]

def romo_input(f,g,rng,delay=50,std=.01):
    # 20 ms steps, fspan=24 Hz, fmiddle=22 Hz
    X=std*rng.standard_normal((len(f),70,1),dtype='f4')
    X[:,5:10,0]+=(np.asarray(f)[:,None]-22)/24
    X[:,10+delay:15+delay,0]+=(np.asarray(g)[:,None]-22)/24
    return X

def cdm_input(a,b,ctx,rng):
    N=len(a)
    X=np.zeros((N,68,4),dtype='f4')
    X[:,:,:2]=.1*rng.standard_normal((N,68,2),dtype='f4')
    X[:,22:62,:2]+=.1*np.stack([a,b],1)[:,None,:]
    X[np.arange(N),5:67,2+np.asarray(ctx)]=.5
    return X

def compute4(root,rng):
    m,n,wi,wo=raw=weights(root,'mante',True)
    w=weights(root,'mante')
    F=np.column_stack([m,n,wi.T,wo])
    z=1-BayesianGaussianMixture(n_components=2,init_params='random',n_init=50,random_state=2020).fit_predict(F)
    print('GMM populations',np.bincount(z),flush=True)
    X=cdm_input([2,2],[-1,-1],[0,1],rng)
    X[1,:,:2]=X[0,:,:2]
    out=run(w,X,rng,.05)
    def validation():
        a,b=rng.choice([-4,-2,-1,1,2,4],(2,200))
        c=rng.integers(0,2,size=len(a))
        return cdm_input(a,b,c,rng),np.sign(np.where(c,b,a))
    x0,y0=validation()
    x,y=validation()
    acc0=np.mean(np.sign(run(w,x0,rng,.05)[:,-1])==y0)
    acc=[];nets=[w]
    for labels in (None,z):
        row=[]
        for _ in range(10):
            draw=resample(raw,rng,labels)
            row.append(np.mean(np.sign(run(draw,x,rng,.05)[:,-1])==y))
        acc.append(row)
        nets.append(draw)
    print('Accuracies',acc0,acc,flush=True)
    grid=np.arange(-5,6,2)
    a,b=np.meshgrid(grid,grid)
    mats=[]
    for net in nets:
        rows=[]
        for ctx in range(2):
            Xp=cdm_input(a.ravel().repeat(10),b.ravel().repeat(10),np.full(a.size*10,ctx),rng)
            q=run(net,Xp,rng,.05)[:,-1].reshape(6,6,10)
            rows.append((q>0).mean(-1))
        mats.append(rows)
    return dict(context_inputs=X,context_outputs=out,groups=z,source_features=F,accuracy=acc0,resampled_accuracy=np.array(acc),positive=np.array(mats),levels=grid)

def compute3(root,seed):
    rng=np.random.default_rng(seed)
    w=weights(root,'rdm')
    m,n,wi,wo=w
    m,n,I=-m[:,0],-n[:,0],wi[0]
    X=.1*rng.standard_normal((2,51,1),dtype=np.float32)
    X[:,5:45,0]+=[[.1],[-.1]]
    out=run(w,X,rng,.05)
    ix=I-(I@m)*m/(m@m)
    F=np.array([.6,.2,-.2,-.6])
    v=np.zeros((4,151,1),dtype='f4')
    v[:,5:45,0]+=.1*F[:,None]
    _,rates=run(w,v,rng,0.,True)
    Q=np.column_stack([m/(m@m),ix/(ix@ix)])
    P=rates@Q
    basis=np.stack([m,I,n])@Q
    levels=np.array([-2.,-1.,-.5,-.2,0,.2,.5,1.,2.])
    v=.1*rng.standard_normal((450,51,1),dtype='f4')
    v[:,5:45,0]+=.1*levels.repeat(50)[:,None]
    draw=resample(weights(root,'rdm',True),rng)
    psych=np.array([(run(net,v,rng,.05)[:,-1].reshape(9,50)>0).mean(-1) for net in (w,draw)])
    print('3e',psych,flush=True)
    a=dict(dm_inputs=X,dm_outputs=out,dm_m=m,dm_n=n,dm_I=I,dm_vectors=basis,dm_conditions=F,
           dm_trajectory=P,dm_levels=levels,dm_psycho=psych)
    rng=np.random.default_rng(seed+1)
    w=weights(root,'romo')
    m,n,wi,wo=w
    # SVD signs differ across LAPACK builds. Orient both factors so higher f1
    # yields a negative early deflection as in the original response panels.
    s=np.where(wi[0]@m>0,-1.,1.).astype('f4')
    m=m*s;n=n*s
    X=romo_input([20],[24],rng)
    out=run(w,X,rng,.005)
    freq=np.arange(10,35,4)
    h=[]
    for f,g in [(freq,np.full_like(freq,20)),(np.full_like(freq,10),freq),(np.full_like(freq,30),freq)]:
        _,rates=run(w,romo_input(f,g,np.random.default_rng(0),35,0),rng,0.,True)
        h.append(rates@m[:,::-1]/500.)
    draw=resample(w,rng)
    grid=np.arange(10,35,2)
    f,g=np.meshgrid(grid,grid)
    probs=[]
    for net in (w,draw):
        v=romo_input(f.ravel().repeat(10),g.ravel().repeat(10),rng)
        decision=run(net,v,rng,0.)[:,65:70].mean(-1)  # Fig3h sets noise_std=0 and Fig3j inherits this setting
        probs.append((decision.reshape(13,13,10)>0).mean(-1))
    a.update(wm_inputs=X,wm_outputs=out,wm_m=m[:,::-1],wm_n=n[:,::-1],wm_freq=freq,
             wm_trajectory=np.array(h),wm_fixed_f1=np.array([10,30]),wm_grid=grid,wm_positive=np.array(probs))
    return a

gray='#929396';red='#d95454';blue='#4263aa';rose='#840045';gold='#ae8844'
yellow='#d3dd16'; navy='#1c1f68';green='#22885b'
def fig(w=3,h=2):
    return plt.subplots(figsize=(w,h))

def save(f,name):
    for ext in ['png','pdf','svg']:
        f.savefig(outdir/(name+'.'+ext),dpi=300,bbox_inches='tight',pad_inches=.09,
                  metadata={'CreationDate':None} if ext=='pdf' else {'Date':None} if ext=='svg' else {})
    plt.close(f)
def bar(a,y,show=True,start=0):
    a.plot([start,start+.2],[y,y],lw=3.5,c=gray,solid_capstyle='butt',clip_on=False)
    if show:a.annotate('200 ms',(start,y),xytext=(0,-4),textcoords='offset points',color=gray,va='top',fontsize=14)
def scatter(x,y,xlab,ylab,file,color,xfac=1.3):
    f,a=fig(2.3,2.3)
    a.scatter(x,y,color=color,s=9,edgecolors='none')
    for spine in ['bottom','left']:
        a.spines[spine].set_position('zero')
        a.spines[spine].set_linewidth(.65)
        a.spines[spine].set_color('#444444')
    xmax=xfac*abs(x).max();ymax=1.3*abs(y).max()
    a.set(xlim=(-xmax,xmax),ylim=(-ymax,ymax),xticks=[],yticks=[])
    a.text(1.04,.5,xlab,transform=a.transAxes,fontsize=20,va='center')
    a.text(.5,1.04,ylab,transform=a.transAxes,fontsize=20,ha='center')
    save(f,file)

def mat(p,title,xlabel,ylabel,name,ctx=None):
    f,a=fig(2.6,2.25)
    im=a.imshow(p,cmap='gray',origin='lower',vmin=0,vmax=1,interpolation='nearest')
    a.spines['top'].set_visible(True);a.spines['right'].set_visible(True)
    a.set_title(title,fontsize=14,pad=7)
    a.set_xlabel(xlabel,fontsize=15,labelpad=1)
    a.set_ylabel(ylabel,fontsize=15,labelpad=1)
    if ctx is not None:
        for fn in (a.set_xticks,a.set_yticks):fn([0,2.5,5],['−5','0','5'])
        a.tick_params(length=0,labelsize=12)
        a.text(-.45,.5,'Ctx '+ctx,color=rose if ctx=='A' else gold,va='center',ha='right',transform=a.transAxes,fontsize=14)
    else:a.set(xticks=[],yticks=[])
    f.colorbar(im,ax=a,ticks=[0,1],fraction=.046,pad=.12,aspect=15).set_label('positive choices',fontsize=11)
    save(f,name)

def draw3(data):
    for key in ['input','output']:
        f,a=fig(3,2)
        t=np.arange(51)*.02
        a.axvspan(1,1.02,alpha=.2,color='sandybrown',lw=0)
        for j,c in enumerate([red,blue]):
            if key=='input':
                curve=data['dm_inputs'][j,:,0]
                a.plot(t[5:45],np.full(40,[.1,-.1][j]),color=c,lw=3,alpha=.46)
            else:curve=data['dm_outputs'][j]
            a.plot(t,curve,color=c,lw=2,alpha=[1,.8][j])
        a.set_axis_off();a.set_title(key.title(),fontsize=16,pad=5)
        bar(a,-.4 if key=='input' else -1.14)
        save(f,'3a_'+key)
    scatter(data['dm_m'],data['dm_n'],r'$m_i$',r'$n_i$','3b_m_n','#386bbb')
    scatter(data['dm_I'],data['dm_n'],r'$I_i$',r'$n_i$','3b_I_n','#386bbb',1.05)
    f,a=fig(4.3,3.55)
    p=data['dm_trajectory']
    for j,v in enumerate(data['dm_conditions']):
        a.plot(*p[j].T,c=red if v>0 else blue,alpha=1 if abs(v)>.4 else .5,lw=2.4,label=f'{v:+.1f}')
    a.set_axis_off()
    a.set_ylim(-.065,.065)
    for u,c,scale,lab in zip(data['dm_vectors'],['green','purple','goldenrod'],[8,8,5],['m','I','n']):
        a.quiver(0,0,*u,color=c,scale=scale,width=.006)
    for x,y,lab,c in [(-.027,.011,'I','purple'),(.137,-.004,'m','green'),(.14,.008,'n','goldenrod')]:
        a.text(x,y,'$\\mathbf{'+lab+'}$',color=c,fontsize=16,ha='center')
    j=np.argmax(p[0,:,1]);s=p[0,j]
    a.scatter(*s,c=red,s=54,zorder=5)
    a.annotate(r'$(\kappa,u)$',s,xytext=(3,10),textcoords='offset points',fontsize=17)
    for sig in [1,-1]:
        a.annotate('',xy=(sig*.075,sig*.061),xytext=(sig*.001,sig*.048),arrowprops=dict(
          arrowstyle='-|>',color='black',lw=1,connectionstyle='arc3,rad=-.25'))
    a.legend(title='Input',loc='center left',bbox_to_anchor=(1,.5),title_fontsize=15,fontsize=13,handlelength=.9)
    save(f,'3c_latent')
    f,a=fig(3.45,2.45)
    for row,c,l in zip(data['dm_psycho'],[gray,green],['trained','resamp.']):
        a.plot(data['dm_levels'],row,'o-',c=c,lw=2.8,ms=6,label=l)
    a.set(yticks=[0,.5,1],xticks=[-2,0,2],xlabel='input',ylabel='positive choices')
    a.legend(loc='center left',bbox_to_anchor=(.57,.44),fontsize=14)
    save(f,'3e_choices')
    for k in ['input','output']:
        f,a=fig(3,1.75)
        t=np.arange(70)*.02
        a.set_axis_off();a.set_title(k.title(),fontsize=16,pad=10)
        a.axvspan(.1,.2,color='gray',alpha=.18,ymin=.15,lw=0)
        a.axvspan(1.2,1.3,color='gray',alpha=.18,ymin=.15,lw=0)
        a.axvspan(1.3,1.4,color='sandybrown',alpha=.2,ymin=.15,lw=0)
        if k=='input':
            a.plot(t,data['wm_inputs'][0,:,0],c=navy,lw=2.8)
            for x,label in [(.15,'1'),(1.25,'2')]:a.text(x,1.01,'$f_'+label+'$',ha='center',va='bottom',transform=a.get_xaxis_transform(),fontsize=15)
            bar(a,-.16)
        else:
            a.plot(t,data['wm_outputs'][0],c=navy,lw=2.8)
            a.plot(t[65:70],np.full(5,-4/24),c='red',lw=2)
            bar(a,-.5)
        save(f,'3f_'+k)
    for i in range(2):
        scatter(data['wm_m'][:,i],data['wm_n'][:,i],f'$m_i^{{({i+1})}}$',f'$n_i^{{({i+1})}}$',f'3g_mode{i+1}','#348dcc')
    for block,j in enumerate([0,1,1]):
        for dim in range(2):
            f,a=fig(2.05 if not j else 3.1,2.35)
            z=data['wm_trajectory'][block,:,:,dim]
            for i,y in enumerate(z):
                a.plot(np.arange(len(y))*.02,y,lw=2.4,c=plt.cm.jet(i/len(z)),solid_capstyle='butt')
            a.axvspan(.1,.2,color='gray',alpha=.18,lw=0)
            if j:
                a.axvspan(.9,1.,color='silver',alpha=.3,lw=0)
                a.axvspan(1.,1.1,color='sandybrown',alpha=.22,lw=0)
            a.set(xlim=(0,[.9,1.4][j]),xticks=[],yticks=[0])
            ymax=np.max(abs(data['wm_trajectory'][:,:,:,dim]))
            a.set_ylim(-ymax*1.1,ymax*1.1)
            a.tick_params(length=0,labelsize=15)
            a.spines['bottom'].set_visible(False);a.spines['left'].set_visible(False)
            a.set_ylabel(r'$\kappa_'+str(dim+1)+'$',fontsize=20)
            if dim==0:
                a.set_title(f'Stim. {j+1}',fontsize=15)
                for x,label in [(.15,'1')]+([(.95,'2')] if j else []):
                    a.text(x,.95,'$f_'+label+'$',transform=a.get_xaxis_transform(),ha='center',va='top',fontsize=13)
            if dim==1 and j==0:
                y0,y1=a.get_ylim()
                bar(a,y0-.07*(y1-y0),True,.05)
                a.set_ylim(y0,y1)
            save(f,f'3h_stim{j+1}_kappa{dim+1}'+('_hypothesis_30Hz' if block==2 else ''))
    f=plt.figure(figsize=(.2,2.3))
    a=f.add_axes((0,0,1,1))
    matplotlib.colorbar.ColorbarBase(a,cmap=plt.cm.jet,orientation='vertical')
    a.set_yticks([0,1],['10 Hz','34 Hz']);a.set_title('Stimulus\nfrequency',pad=18)
    save(f,'3h_frequency')
    for p,lab in zip(data['wm_positive'],['trained','reduced']):
        mat(p,lab,r'$f_1$',r'$f_2$','3j_'+lab)
def draw4(data):
    X,Y=data['context_inputs'],data['context_outputs']
    t=np.arange(68)*.02
    for k in ['ctx_A','ctx_B','input_A','input_B','output']:
        c=0 if k.endswith('A') else 1
        f,a=fig(3,1 if k.startswith('ctx') else 2)
        a.set_axis_off()
        a.axhline(0,c='#454545',lw=.65,zorder=0)
        a.set_title(k.replace('_',' ').replace('ctx','Ctx').replace('input','Input').replace('output','Output'),fontsize=15)
        if k.startswith('ctx'):
            for i,color in enumerate([rose,gold]):a.plot(t,X[i,:,2+c],c=color,lw=2.7)
            bar(a,-.15,False)
        elif k.startswith('input'):
            a.plot(t,X[0,:,c],color=yellow,lw=2.7)
            a.plot(t[22:62],np.full(40,[.2,-.1][c]),color=yellow,lw=3,alpha=.75)
            bar(a,X[0,:,c].min()-.065)
        else:
            a.axvline(0,c='0.25',lw=.75)
            for i,color in enumerate([rose,gold]):a.plot(t,Y[i],color=color,lw=2.7,label='Ctx '+'AB'[i])
            bar(a,-1.1)
            a.legend(loc='upper center',bbox_to_anchor=(.5,-.18),fontsize=13)
        save(f,'4b_'+k)
    for i,label in enumerate(['trained','1 pop.','2 pop.']):
        for j,ctx in enumerate('AB'):
            p=data['positive'][i,j]
            name=f'4c_ctx{ctx}_'+['trained','pop1','pop2'][i]
            mat(p,label,'inp. A','inp. B',name+'_matrix',ctx)
            f,a=fig(2.35,1.9)
            a.set_title(label,fontsize=14)
            a.plot(data['levels'],p.mean(0),color='#ed2224',lw=2.7)
            a.plot(data['levels'],p.mean(1),color='#2b3498',lw=2.7)
            a.set(xlim=(-5.3,5.3),ylim=(-.05,1.05),xticks=[],yticks=[0,1],ylabel='positive\nchoices')
            a.text(-.53,.5,'Ctx '+ctx,color=rose if j==0 else gold,va='center',ha='right',transform=a.transAxes,fontsize=14)
            a.spines['left'].set_color('.66');a.spines['bottom'].set_color('.66')
            pieces=[TextArea(s,textprops=dict(color=col,fontsize=14)) for s,col in [('inp. ','black'),('A','#ed2224'),('/','black'),('B','#2b3498')]]
            a.add_artist(AnchoredOffsetbox(loc='upper center',child=HPacker(children=pieces,align='center',pad=0,sep=0),frameon=False,bbox_to_anchor=(.5,-.02),bbox_transform=a.transAxes))
            save(f,name+'_marginal')
    f,a=fig(3,3)
    a.plot(1,data['accuracy'],'*',c='#231f20',ms=10)
    a.axhline(1,ls='--',c='#231f20',lw=1)
    a.boxplot(data['resampled_accuracy'].T,positions=[2,3],widths=.5,whis=1.5,medianprops=dict(color='#ff8a18',lw=1.8))
    a.set_xticks([1,2,3],['trained','1 pop','2 pops'],rotation=45)
    a.set(xlim=(.5,3.5),ylim=(0,1.1),yticks=[0,.25,.5,.75,1],ylabel='accuracy')
    save(f,'4d_accuracy')

def main():
    global outdir
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--seed',type=int,default=42)
    args=p.parse_args()
    outdir=args.output
    outdir.mkdir(exist_ok=True,parents=True)
    if (outdir/'run.json').exists():raise FileExistsError('Use a new output folder')
    plt.rcParams.update({'font.size':12,'font.family':'DejaVu Sans','mathtext.fontset':'cm',
        'axes.spines.top':False,'axes.spines.right':False,'axes.labelsize':14,
        'legend.frameon':False,'pdf.fonttype':42,'svg.hashsalt':'dub-replay','svg.fonttype':'none'})
    with threadpool_limits(limits=1):
        d3=compute3(args.root,args.seed)
        np.savez_compressed(outdir/'Fig3.npz',**d3)
        draw3(d3)
        d4=compute4(args.root,np.random.default_rng(args.seed+2))
        np.savez_compressed(outdir/'Fig4.npz',**d4)
        draw4(d4)
    summary=dict(upstream='https://github.com/adrian-valente/populations_paper_code/tree/1bb6256f9cd4ebab2650fb03ad2b16f59b09d268',
        weights_sha256={s[0]:s[1] for s in SPECS.values()},
        analysis='Independent NumPy replay from original trained weights. No training. Random realizations differ.',
        seed=args.seed,accuracy=float(d4['accuracy']),resampled_medians=np.median(d4['resampled_accuracy'],1).tolist(),
        populations=np.bincount(d4['groups']).tolist(),panels=sorted(p.stem for p in outdir.glob('*.png')),
        details=['3e corrects swapped curve assignment in the notebook by identifying the network that produced the values.',
          '3g/h order uses SVD component 2 then 1 and matched signs. 3j uses trained and single-population Gaussian resample as in the notebook.',
          '3h Stim. 2 is drawn with the public notebook fixed f1=10 Hz. The paper shows the opposite deflection. Additional 30 Hz files test a hypothesis, not a confirmed stimulus.',
          '4c marginal plots derived from averaging the other stimulus in the six-by-six response grid; the public notebook only implements the matrices.',
          '4a is an illustrative 4-vector population diagram. 3d/3i and network cartoons are schematic; no data panel is substituted.'])
    (outdir/'run.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print('Panels:',len(summary['panels']))
if __name__=='__main__':main()
