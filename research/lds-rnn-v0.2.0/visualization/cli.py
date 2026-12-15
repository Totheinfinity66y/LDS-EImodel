"""CLI: audit, plan, render and verify a curated historical figure set."""
import json, os
from pathlib import Path
from .plan import PLAN
from .audit import audit,digest
from .review import review

def cmd_visualize(args):
    root=Path(__file__).resolve().parents[1];out=root/'figures' if args.output is None else Path(args.output).resolve()
    if args.id and args.all:raise SystemExit('Select an experiment ID or --all, not both.')
    ids={i for d in PLAN for i in d['experiments']}
    if args.id and args.id not in ids:raise SystemExit('No curated figure plan for this ID. New experiments require a new plan entry and renderer; use the skill templates.')
    if args.review:
        if args.id or args.plan_only:raise SystemExit('--review checks the existing manifest, not a new selection.')
        if not review(root,out):raise SystemExit(1)
        return
    selected=[d for d in PLAN if not args.id or args.id in d['experiments']]
    if args.plan_only:
        print(json.dumps(selected,ensure_ascii=False,indent=2));return
    if args.id and args.output is None:out=root/'runs'/'visualization'/args.id
    out.mkdir(parents=True,exist_ok=True);audit(root,out)
    (out/'visualization_plan.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
    from . import render as r
    r.setup(root)
    need=any(d['id'] in ['F03_dynamics','F04_mechanism'] for d in selected)
    if need:r.replay(root,out)
    artifacts=[]
    for d in selected:
        print('Render:',d['id'],flush=True);fn=getattr(r,d['id']);files=[]
        if d['kind']=='table':files.append(fn(root,out))
        else:
            fig=fn(root,out);dest=out/d['kind'];dest.mkdir(exist_ok=True,parents=True)
            for ext in ['png','svg','pdf']:
                p=dest/(d['id']+'.'+ext);fig.savefig(p);files.append(p)
            r.plt.close(fig)
        sources=list(d['sources'])
        if d['id']=='F04_mechanism':sources+=next(x['sources'] for x in PLAN if x['id']=='F03_dynamics')
        if d['id'] in ['F03_dynamics','F04_mechanism']:files.append(out/'derived/final128_replay.npz')
        artifacts.append({**d,'files':[{'path':f.relative_to(out).as_posix(),'sha256':digest(f),'bytes':f.stat().st_size} for f in files], 'source_hashes':[{'path':s,'sha256':digest(root/s)} for s in sorted(set(sources))]})
    (out/'figure_manifest.json').write_text(json.dumps({'schema_version':1,'artifacts':artifacts,'note':'Archive immutable; replay is new evaluation, not training. No statistical inference implied.'},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if not review(root,out):raise SystemExit(1)
    print('Outputs:',out)
