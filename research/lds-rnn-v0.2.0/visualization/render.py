"""Question-led scientific figures from archived measurements and checkpoint replay."""
from pathlib import Path
import ast, csv, json, sys, subprocess
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from .plan import FF,C,A,I,B,E,F

COL=['#0072B2','#D55E00','#009E73','#CC79A7','#777777','#E69F00']
TASK={'Compression':COL[0],'Decompression':COL[1],'Joint':COL[2]}

def get(root,p):return json.loads((root/p).read_text(encoding='utf8'))
def setup(root):plt.style.use(root/'skills/scientific-visualization/styles/scientific.mplstyle')
def panel(ax,letter,title):ax.set_title(f'{letter}  {title}',loc='left',pad=9)
def acc(ax):ax.set_ylim(-4,104);ax.set_yticks([0,25,50,75,100]);ax.set_ylabel('Correct trials (%)');ax.grid(axis='y',alpha=.18)
def pct(x,key):return 100*x[key]/x['n']
def leg(ax,**kw):ax.legend(loc='best',**kw)
def finish(fig,title,subtitle):
    fig.suptitle(title,x=.035,y=.99,ha='left',fontsize=14,fontweight='bold');fig.text(.035,.945,subtitle,ha='left',va='top',fontsize=8,color='#555555');fig.subplots_adjust(top=.84,bottom=.13,left=.10,right=.97,wspace=.36,hspace=.55);return fig

def F01_learning(root,out):
    fig,axs=plt.subplots(2,2,figsize=(10.5,7.5));ax=axs[0,0]
    for j,g in enumerate(['B','C','D']):
        h=get(root,A+g+'_results.json')['history'];ax.plot([q['epoch'] for q in h],[pct(q,'event_exact') for q in h],label=g,color=COL[j],marker='o',ms=2.6)
    panel(ax,'A','128-unit ABCD pilot');acc(ax);ax.set_xlabel('Update');leg(ax)
    ax=axs[0,1];r=get(root,I+'large_staged_fold0.json');h=r['history'];
    for (name,k,met),co in zip([('Compression','1','lds'),('Decompression','0','event'),('Joint','2','event')],COL):ax.plot([q['ep'] for q in h],[pct(q['val'][k],met) for q in h],label=name,color=co)
    ax.axvline(r['pre_steps'],color='#666666',ls=':',lw=1);ax.axhline(95,ls='--',color='#888888',lw=.8);panel(ax,'B','Interleaved 128, fold 1');acc(ax);ax.set_xlabel('Update');leg(ax)
    ax=axs[1,0]
    for g,co in [('B2',COL[0]),('C2',COL[1])]:
        offset=0
        for seg in (['400','1000','1600','pre'] if g=='B2' else ['400','1000','1600']):
            r=get(root,B+g+'_'+seg+'.json');h=r['history'];xs=np.array([q['ep'] for q in h])+offset
            ax.plot(xs,[pct(q['val']['0'],'event') for q in h],marker='o',ms=3,color=co,label=g+' dec.' if offset==0 else None)
            ax.plot(xs,[pct(q['val']['1'],'lds') for q in h],ls='--',color=co,label=g+' comp.' if offset==0 else None);offset+=r['steps']
    ax.axhline(95,ls=':',color='#777777');panel(ax,'C','Independent tasks, dual-teacher vs task-only');acc(ax);ax.set_xlabel('Cumulative update (separate resume segments)');leg(ax,ncol=2)
    ax=axs[1,1]
    for g,co in [('B2',COL[0]),('C2',COL[1])]:
        h=get(root,B+g+'_joint.json')['history'];ax.plot([q['ep'] for q in h],[pct(q['val']['2'],'event') for q in h],marker='o',color=co,label=g+' joint');ax.plot([q['ep'] for q in h],[pct(q['val']['0'],'event') for q in h],ls='--',color=co,label=g+' dec.')
    panel(ax,'D','Joint phase after independent-task gate');acc(ax);ax.set_xlabel('Joint-phase update');leg(ax,ncol=2)
    return finish(fig,'Learning under different supervision regimes','A: archived standard evaluations. B–D: validation trials; one initialization seed. Loss objectives and update budgets differ.')

def heat(ax,a,rows,cols,letter,title,fmt=lambda v:f'{v:.0f}',vmin=0,vmax=100):
    a=np.asarray(a,float);im=ax.imshow(a,cmap='Blues',vmin=vmin,vmax=vmax,aspect='auto');ax.set_xticks(range(len(cols)),cols);ax.set_yticks(range(len(rows)),rows);ax.tick_params(length=0);panel(ax,letter,title)
    for i in range(len(rows)):
        for j in range(len(cols)):
            v=a[i,j];ax.text(j,i,'—' if not np.isfinite(v) else fmt(v),ha='center',va='center',fontsize=8,color='white' if v>(vmax+vmin)*.62 else '#222222')
    return im

def F02_generalization(root,out):
    fig,axs=plt.subplots(1,3,figsize=(12,4.4),gridspec_kw={'width_ratios':[1,1.05,1.1]});ax=axs[0];
    for k in range(6):
        vs=[pct(get(root,I+f'{g}_fold{k}_seed42.json')['seen_standard']['1'],'lds') for g in ['C1','C2']];ax.plot([0,1],vs,'o-',color=COL[k],alpha=.78,label=f'Fold {k+1}')
    ax.set_xticks([0,1],['C1','C2']);ax.set_xlim(-.25,1.25);acc(ax);panel(ax,'A','Seen LDS, 64 units');leg(ax,ncol=2,fontsize=7)
    mat=[]
    for g in ['C1','C2']:
        mat.append([pct(get(root,I+f'{g}_fold{k}_seed42.json')['test_standard']['2'],'event') for k in range(6)])
    mat.append([pct(get(root,I+f'large_staged_fold{k}.json')['test_standard']['2'],'event') if k<3 else np.nan for k in range(6)])
    heat(axs[1],mat,['C1 64','C2 64','Staged 128'],[str(i+1) for i in range(6)],'B','Held-out joint (%)');axs[1].set_xlabel('Fold; 4 trials/fold')
    mat=[]
    for nm in ['holdout_readout','holdout_tied','prior_holdout']:
        mat.append([pct(x['test'],'exact') for x in get(root,F+nm+'.json')])
    heat(axs[2],mat,['Frozen / free Y','Frozen / tied Y','Prior / refit'],[str(i+1) for i in range(6)],'C','E5 held-out readout (%)');axs[2].set_xlabel('Fold; 20 trials/fold')
    fig.subplots_adjust(left=.09,right=.98,top=.76,bottom=.17,wspace=.72);fig.suptitle('Compositional holdout: separate the training protocol from the readout',x=.035,y=.98,ha='left',fontsize=14,fontweight='bold');fig.text(.035,.90,'B: strict task holdout. C: frozen cores already saw all conditions; prior refit knows the rule graph. Missing folds are not zero.',fontsize=8,color='#555555');return fig

def replay(root,out):
    p=out/'derived'/'final128_replay.npz';p.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([sys.executable,str(root/'visualization/replay_dynamics.py'),'--source',str(root/'experiments/06_stage3_e3_e5_fusion'),'--output',str(p)],check=True,cwd=root)
    return p

def F03_dynamics(root,out):
    x=np.load(out/'derived/final128_replay.npz');idx=np.flatnonzero((x['conditions']==[0,1,2]).all(1))[0];t=x['encoding_time'];r=x['retrieval_time'];c=x['encoding'][idx];d=x['retrieval'][idx];target=x['target'][idx];fig,axs=plt.subplots(3,2,figsize=(10.5,8),gridspec_kw={'width_ratios':[1.32,1]})
    ax=axs[0,0];ax.imshow(x['input'][idx].T,aspect='auto',extent=[t[0],t[-1],5.5,-.5],cmap='Greys',vmin=0,vmax=1,interpolation='nearest');ax.set_yticks(range(6));ax.set_ylabel('Input position');panel(ax,'A','Sequential input')
    ax=axs[1,0];
    for p in range(6):ax.plot(t,c[:,p],color=COL[p],label=f'L{p}',alpha=1 if p==0 else .45)
    ax.set_ylabel('Rate');panel(ax,'B','Location memory');leg(ax,ncol=3)
    ax=axs[2,0];
    for j,name in enumerate(['D−','D+','S1','S2']):ax.plot(t,c[:,6+j],color=COL[j],ls='--' if j%2==0 else '-',label=name)
    ax.set_ylabel('Rate');panel(ax,'C','Rule memory formation');leg(ax,ncol=2);ax.set_xlabel('Encoding time (model units)')
    for ax in axs[:,0]:
        ax.set_xlim(t[0],t[-1]);ax.axvspan(x['ends'][idx,-1],t[-1],color='#999999',alpha=.10)
        if ax is not axs[2,0]:ax.tick_params(labelbottom=False)
    ax=axs[0,1];
    for j,name in enumerate(['D−','D+','S1','S2']):ax.plot(r,d[:,6+j],color=COL[j],ls='--' if j%2==0 else '-',label=name)
    panel(ax,'D','Persistent shared rule activity');ax.set_ylabel('Rate')
    ax=axs[1,1];
    for j,p in enumerate(target):ax.plot(r,x['stage'][idx,:,j,p],color=COL[j],label=f'R{j+1}: P{p}')
    panel(ax,'E','Target-position E activity');ax.set_ylabel('Summed rate');leg(ax,ncol=2)
    ax=axs[2,1];p=x['readout'][idx];im=ax.imshow(p.T,aspect='auto',extent=[r[0],r[-1],6.5,-.5],vmin=0,vmax=1,cmap='Blues',interpolation='nearest');fig.colorbar(im,cax=ax.inset_axes([1.025,0,.035,1]),label='Probability',ticks=[0,.5,1]);ax.set_yticks(range(7),['0','1','2','3','4','5','Blank']);panel(ax,'F','Tied Y readout probability');ax.set_ylabel('Output');ax.set_xlabel('Retrieval time (model units)')
    for ax in axs[:,1]:
        ax.set_xlim(0,32);ax.axvspan(0,16,color='#999999',alpha=.08)
        if ax is not axs[2,1]:ax.tick_params(labelbottom=False)
    fig.subplots_adjust(left=.10,right=.90,top=.84,bottom=.08,wspace=.32,hspace=.42);fig.suptitle('Final 128-unit model: encoding and autonomous position transitions',x=.035,y=.99,ha='left',fontsize=14,fontweight='bold');fig.text(.035,.945,'Checkpoint replay, L=0, D=+1, S=2. Shading: delay (left) and one retrieval cue (right). Y is observational.',fontsize=8,color='#555555');return fig

def F04_mechanism(root,out):
    x=np.load(out/'derived/final128_replay.npz');fig,axs=plt.subplots(2,3,figsize=(12,7.4));ax=axs[0,0]
    r=get(root,A+'diagnostics.json');vals=[r[g]['unique_stable_roots'] for g in ['B','C','D']]+[get(root,A+'B_refined_diagnostics.json')['B_refined']['unique_stable_roots']]+[get(root,B+g+'_diag.json')['distinct_roots'] for g in ['B2_pre','B2_joint','B2P_joint','C2_joint']]+[get(root,E+'E2_diagnostics.json')['roots']['correct_stable'],get(root,F+'diagnostics128.json')['roots']['correct_stable']];names=['B','C','D','B+','B2 pre','B2 joint','B2-P','C2 joint','E2','128 OV'];ax.scatter(vals,np.arange(len(vals)),c=[COL[4]]*4+[COL[0]]*4+[COL[2]]*2,s=28);ax.set_yticks(range(len(vals)),names);ax.invert_yaxis();ax.set_xlim(-1,25);ax.set_xlabel('Roots (count)');ax.axvline(24,color='#888888',ls=':');panel(ax,'A','Stable roots found')
    ax=axs[0,1];names=['B2 pre','B2 joint','B2-P'];
    for j,(k,lab) in enumerate([('comp_1','Comp. activity'),('dec_0','Dec. activity')]):
        rr=[get(root,B+g+'.json')['dyn'][k] for g in ['B2_pre','B2_joint','B2P_joint']];ax.plot(range(3),[v['r2'] for v in rr],'o-',color=COL[j],label=lab);ax.plot(range(3),[v['velocity_r2'] for v in rr],'o--',color=COL[j],label=lab.replace('activity','difference'))
    ax.set_xticks(range(3),names,rotation=15);ax.axhline(0,color='#777777',lw=.8);ax.set_ylabel('$R^2$');panel(ax,'B','Teacher fit vs state differences');leg(ax,fontsize=7)
    ax=axs[0,2];z=x['roots'];_,s,v=np.linalg.svd(z-z.mean(0),full_matrices=False);p=(z-z.mean(0))@v[:2].T;cond=x['conditions'];
    for di,co in [(-1,COL[0]),(1,COL[1])]:
        for st,marker in [(1,'o'),(2,'^')]:
            m=(cond[:,1]==di)&(cond[:,2]==st);ax.scatter(p[m,0],p[m,1],c=[co],marker=marker,s=42,edgecolors='#333333',linewidths=.35)
            mid=p[m].mean(0);ax.annotate(f'D={di:+d}, S={st}',mid,xytext=(0,8 if mid[1]<0 else -12),textcoords='offset points',ha='center',fontsize=7)
    ax.set_xlabel(f'PC1 ({s[0]**2/(s*s).sum():.1%})');ax.set_ylabel(f'PC2 ({s[1]**2/(s*s).sum():.1%})');panel(ax,'C','24 roots, replay PCA');ax.set_xlim(-.78,.78);ax.set_ylim(-.83,.83);ax.text(.02,.02,'Six L values overlap per D/S pair',transform=ax.transAxes,fontsize=7)
    ax=axs[1,0];eig=x['eigenvalues'];ax.scatter(eig.real.ravel(),eig.imag.ravel(),s=5,alpha=.25,color=COL[0],edgecolors='none',rasterized=True);ax.axvline(0,ls='--',color='#555555');ax.set_xlabel('Real part');ax.set_ylabel('Imaginary part');panel(ax,'D','Jacobian eigenvalues (24 roots)')
    ax=axs[1,1];t=x['recovery_time'];dist=x['recovery_distance'];
    for v in dist:ax.semilogy(t,np.maximum(v,1e-15),color=COL[4],alpha=.24,lw=.8)
    ax.semilogy(t,np.maximum(np.median(dist,axis=0),1e-15),color=COL[0],label='Median');ax.axhline(1e-3,ls=':',color='#777777');ax.set_xlabel('Time (model units)');ax.set_ylabel('Distance to target root');panel(ax,'E','10% mixed-state recovery');leg(ax)
    ax=axs[1,2];ax.axis('off');d=get(root,F+'diagnostics128.json');txt=f"ARCHIVED 128-UNIT DIAGNOSTICS\n\nStable roots       {d['roots']['correct_stable']}/24\nMax residual      {d['roots']['max_residual']:.2e}\nMax Re(λ)           {d['roots']['max_real_eigenvalue']:.4f}\nMin separation  {d['roots']['min_distance']:.4f}\nPair recovery     {d['recovery']['correct']}/{d['recovery']['total']}\n\nReplay: 24 example perturbations\nFull 576-pair test: archived result";ax.text(0,.92,txt,va='top',fontsize=9,linespacing=1.5);panel(ax,'F','Numerical evidence')
    return finish(fig,'Mechanism evidence: trajectory fit is not sufficient for stable memory','A: finite searches, protocols differ. C–E: replayed full 128-D checkpoint. PCA is descriptive; stability is tested in the full space.')

def F05_resource_causality(root,out):
    fig,axs=plt.subplots(1,3,figsize=(12,4.5),gridspec_kw={'width_ratios':[1.05,1,1.05]});ax=axs[0];r=get(root,F+'results.json');d=get(root,F+'deeper.json');ns=[192,180,168,156,144,138,132,128,120,114,108];ys=[pct(get(root,E+'E2_diagnostics.json')['independent_dec'],'original_decode')]+[100*r[str(n)]['initial']/24 for n in ns[1:7]]+[100*pct(get(root,F+'final128_tied.json')['tests']['standard'],'staged')/100]+[100*d[str(n)]['exact']/24 for n in ns[8:]];ax.scatter(ns[:8],ys[:8],color=COL[2],label='Passed',marker='o');ax.scatter(ns[8:],ys[8:],color=COL[1],marker='x',s=55,label='Failed screen');ax.set_xticks([108,128,156,180,192]);ax.set_xlabel('Network units');acc(ax);panel(ax,'A','Internal sequence screening');leg(ax)
    diag=get(root,F+'diagnostics128.json');rows=['None','D cells','S cells','E control'];values=[[100]*4]+[[100*z/24 for z in diag['encoding_lesion'][k]['factor_correct']+[diag['encoding_lesion'][k]['LDS_correct']]] for k in ['D_cells','S_cells','control_E']];heat(axs[1],values,rows,['L','D','S','LDS'],'B','Encoding lesion (%)');
    rows=['None','Block D','Block S','Block D/S','I control'];vals=[[100,100]]+[[pct(diag['disconnect'][k],'comp'),pct(diag['disconnect'][k],'exact')] for k in ['D_channels','S_channels','all_rules','control_C_inhibitory']];heat(axs[2],vals,rows,['Memory','Recall'],'C','Retrieval disconnection (%)');
    fig.subplots_adjust(left=.08,right=.98,top=.76,bottom=.22,wspace=.52);fig.suptitle('Resource reduction and causal function of shared D/S units',x=.035,y=.98,ha='left',fontsize=14,fontweight='bold');fig.text(.035,.90,'60 units saved within decompression, 4 across phases. Failed sizes were not fully retrained. Lesion controls are not fully matched.',fontsize=8,color='#555555');cf=diag['counterfactual'];dd=cf['reverse_D'];ss=cf['flip_S'];fig.text(.08,.065,f"Projection swaps: reverse D {dd['correct']}/{dd['total']}; flip S {ss['correct']}/{ss['total']}; original memory {dd['original_memory_correct']}/{dd['total']} and {ss['original_memory_correct']}/{ss['total']}.",fontsize=9);return fig

def notebook_rows(root):
    nb=get(root,FF+'R4_EI_fullforce_clean.ipynb');text=''.join(nb['cells'][12]['outputs'][0]['text']);return {ln.split(' ',1)[0]:ast.literal_eval(ln.split(' ',1)[1]) for ln in text.splitlines() if ln.strip()}

def S01_teacher(root,out):
    nb=get(root,FF+'R4_EI_fullforce_clean.ipynb');rows=notebook_rows(root);text=''.join(nb['cells'][16]['outputs'][0]['text']);fig,axs=plt.subplots(1,3,figsize=(10.5,4.1));
    for ax,typ,letter,label in zip(axs[:2],['tauI','I_to_E'],['A','B'],['Inhibitory time constant','I→E scale']):
        vv=[ln.split() for ln in text.splitlines() if len(ln.split())>2 and ln.split()[0]=='Teacher' and ln.split()[1]==typ];x=[float(v[2]) for v in vv];ax.plot(x,[100*int(v[3])/24 for v in vv],'o-',color=COL[0],label='Task');ax.plot(x,[100*int(v[4])/24 for v in vv],'s--',color=COL[1],label='Terminal');acc(ax);panel(ax,letter,label);ax.set_xlabel('Parameter value');leg(ax)
    ax=axs[2];names=list('ABCD');ax.scatter([rows[k]['weight_error']*100 for k in names],range(4),color=COL[0]);ax.set_yticks(range(4),names);ax.invert_yaxis();ax.set_xlabel('Relative weight error (%)');panel(ax,'C','Student reconstruction');fig.subplots_adjust(left=.10,right=.97,top=.77,bottom=.18,wspace=.48);fig.suptitle('R4 teacher archive: sensitivity and reconstruction',x=.035,y=.98,ha='left',fontsize=14,fontweight='bold');fig.text(.035,.90,'Stored notebook outputs. All four students share the plotted response curves; task and terminal stability differ.',fontsize=8,color='#555555');return fig

def S02_compression(root,out):
    fig,axs=plt.subplots(1,3,figsize=(11,4.2));a=get(root,C+'results.json');ax=axs[0];names=['trajectory_only','unconstrained','Dale'];
    for j,k in enumerate(names):ax.scatter(a[k]['weight_error']*100,a[k]['dale_violations'],color=COL[j],label=k,s=40)
    ax.set_xlabel('Relative weight error (%)');ax.set_ylabel('Dale violations');panel(ax,'A','Current-fit trade-off');leg(ax,fontsize=7)
    ax=axs[1];r=list(csv.DictReader((root/(C+'basin_validation_search.csv')).open()));
    for v in sorted({int(z['self']) for z in r}):
        y=[int(z['recover30']) for z in r if int(z['self'])==v];ax.scatter(np.full(len(y),v),y,color=COL[0],alpha=.25,s=14)
    panel(ax,'B','Parameter grid: 30% recovery');ax.set_xlabel('Self-excitation');ax.set_ylabel('Recovered conditions (count)')
    ax=axs[2];r=list(csv.DictReader((root/(C+'bptt_training.csv')).open()));
    for j,k in enumerate(sorted({z['model'] for z in r})):
        for stage in sorted({z['stage'] for z in r if z['model']==k}):
            v=[z for z in r if z['model']==k and z['stage']==stage];ax.plot([int(z['epoch']) for z in v],[float(z['loss']) for z in v],color=COL[j],marker='o',ms=2,label=k.replace('_',' ') if stage=='1' else None)
    ax.set_xlabel('Update (stage segments)');ax.set_ylabel('Training loss');panel(ax,'C','Exploratory BPTT (failed)');leg(ax,fontsize=7);fig.subplots_adjust(left=.08,right=.98,top=.77,bottom=.18,wspace=.5);fig.suptitle('Compression experiments: parameter search and training diagnostics',x=.035,y=.98,ha='left',fontsize=14,fontweight='bold');fig.text(.035,.90,'Current-fit variants all pass standard tasks; grid points are configurations, not independent replicates. BPTT pilots fail.',fontsize=8,color='#555555');return fig

def T01_task_metrics(root,out):
    rows=[]
    def add(group,model,split,metric,k,n,source):
        if k is None or n is None:return
        assert 0<=k<=n and n>0,(group,model,split,metric,k,n)
        rows.append(dict(experiment=group,model=model,condition=split,metric=metric,correct=k,total=n,percent=round(100*k/n,6),source=source))
    p=FF+'R4_EI_fullforce_clean.ipynb'
    for name,v in notebook_rows(root).items():
        for met in ['task','terminal','full_roots']:add('FF-TEACHER',name,'standard',met,v[met],24,p+'#cell12')
    p=C+'results.json';r=get(root,p)
    for name in ['Teacher','trajectory_only','unconstrained','Dale']:
        for k,n in [('standard',24),('jitter',240),('long_delay',24)]:add('COMP-56',name,k,'LDS',r[name][k],n,p)
    p=A+'a_results.json';r=get(root,p)
    for k,v in r.items():
        for m in ['compression','dec_exact','shared_winner_exact']:add('S3-ABCD','A',k,m,v[m],v['n'],p)
    for name in ['B','C','D','B_refined']:
        p=A+name+'_results.json';r=get(root,p)
        for k in ['standard','jitter','long_delay','extra_delay']:
            if k not in r:continue
            v=r[k]
            for m in ['lds','event_exact','slot_exact']:add('S3-ABCD',name,k,m,v[m],v['n'],p)
    for file in [*[f'{g}_fold{i}_seed42.json' for g in ['C1','C2'] for i in range(6)],*[f'large_staged_fold{i}.json' for i in range(3)],'large_control_fold0.json']:
        p=I+file;r=get(root,p)
        for k in ['seen_standard','seen_jitter','seen_long','test_standard','test_jitter','test_long']:
            v=r[k];name=file[:-5]
            for task,tid,met in [('comp','1','lds'),('dec','0','event'),('joint','2','event'),('joint','2','slot')]:add('S3-INTERLEAVED',name,k,task+'_'+met,v[tid][met],v[tid]['n'],p)
    for name in ['B2_pre','B2_joint','B2P_joint','C2_joint']:
        p=B+name+'.json';r=get(root,p)
        for k,v in r['test'].items():
            for task,tid,met in [('comp','1','lds'),('dec','0','event'),('joint','2','event'),('joint','2','slot')]:add('S3-B2',name,k,task+'_'+met,v[tid][met],v[tid]['n'],p)
    p=E+'E2_results.json';r=get(root,p)
    for k,v in r['test'].items():
        for m in ['compression','shared_exact','causal_time_exact']:add('S3-E0-E2','E2',k,m,v[m],v['n'],p)
    for k,v in [('perturb',r['perturb_test']['E2']),('independent',get(root,E+'E2_diagnostics.json')['independent_dec'])]:add('S3-E0-E2','E2',k,'shared_exact',v['shared_exact'],v['n'],p if k=='perturb' else E+'E2_diagnostics.json')
    for name,file in [('132','final.json'),('128 tied','final128_tied.json')]:
        p=F+file;r=get(root,p);r=r.get('tests',r)
        for k,v in r.items():
            for m in ['comp','exact','timing','early']:add('S3-E3-E5',name,k,m,v[m],v['n'],p)
    for nm in ['holdout_readout','holdout_tied','prior_holdout']:
        p=F+nm+'.json'
        for v in get(root,p):
            k='heldout_fold'+str(v['fold']+1); add('S3-E3-E5',nm,k,'exact',v['test']['exact'],v['test']['n'],p)
            if 'test_comp' in v:add('S3-E3-E5',nm,k,'comp',v['test_comp'],v['test']['n'],p)
    path=out/'tables'/'T01_task_metrics.csv';path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return path
