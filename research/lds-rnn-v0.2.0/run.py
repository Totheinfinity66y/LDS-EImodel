#!/usr/bin/env python3
"""Unified manager for the LDS-EI-RNN research archive. Standard-library only."""
from __future__ import annotations
import argparse, csv, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = ROOT / "configs" / "experiment_registry.json"
RUNS = ROOT / "runs"

def load_registry():
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

def all_records():
    reg = load_registry()
    records = {x["id"]: x for x in reg.get("experiments", [])}
    custom_root = ROOT / "experiments" / "custom"
    if custom_root.exists():
        for p in sorted(custom_root.iterdir()):
            f = p / "experiment.json"
            if p.is_dir() and f.exists():
                try: records[p.name] = json.loads(f.read_text(encoding="utf-8"))
                except Exception: pass
    return records

def get_record(exp_id):
    records = all_records()
    if exp_id not in records:
        raise SystemExit(f"Unknown experiment ID: {exp_id}. Use `python run.py list`.")
    return records[exp_id]

def cmd_list(_):
    reg = load_registry()
    print(f"{reg['project']}\n")
    print(f"{'ID':<18} {'STAGE':<31} {'STATUS':<39} TITLE")
    print("-"*125)
    for r in reg['experiments']:
        print(f"{r['id']:<18} {r.get('stage',''):<31} {r.get('status',''):<39} {r.get('title','')}")
    custom = ROOT/'experiments'/'custom'
    if custom.exists():
        for p in sorted(custom.iterdir()):
            f=p/'experiment.json'
            if f.exists():
                r=json.loads(f.read_text(encoding='utf-8'))
                print(f"{r['id']:<18} {'custom':<31} {r.get('status','planned'):<39} {r.get('title','')}")

def cmd_show(args):
    r=get_record(args.id)
    print(json.dumps(r,ensure_ascii=False,indent=2))

def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def cmd_validate(args):
    reg=load_registry(); errors=[]; warnings=[]; nfiles=0
    for r in reg['experiments']:
        base=ROOT/r['path']
        if not base.is_dir():
            errors.append(f"Missing experiment directory: {r['path']}"); continue
        for rel in r.get('required_files',[]):
            if not (base/rel).exists(): errors.append(f"{r['id']}: missing required file {rel}")
        for jf in base.rglob('*.json'):
            try: json.loads(jf.read_text(encoding='utf-8'))
            except Exception as e: errors.append(f"Invalid JSON: {jf.relative_to(ROOT)} ({e})")
        nfiles += sum(1 for p in base.rglob('*') if p.is_file())
    for z in (ROOT/'archive'/'source_archives').glob('*.zip'):
        try:
            import zipfile
            with zipfile.ZipFile(z) as zz: bad=zz.testzip()
            if bad: errors.append(f"Archive CRC error: {z.name}:{bad}")
        except Exception as e: errors.append(f"Cannot read archive {z.name}: {e}")
    if args.hashes:
        manifest=ROOT/'results'/'provenance_manifest.csv'
        if not manifest.exists(): errors.append('Missing results/provenance_manifest.csv')
        else:
            with manifest.open(newline='',encoding='utf-8-sig') as f:
                for row in csv.DictReader(f):
                    p=ROOT/row['path']
                    if not p.is_file(): errors.append(f"Manifest file missing: {row['path']}")
                    elif sha256(p)!=row['sha256']: errors.append(f"SHA256 mismatch: {row['path']}")
    if errors:
        print(f"VALIDATION FAILED: {len(errors)} error(s), {nfiles} historical files scanned")
        for e in errors: print(' -',e)
        raise SystemExit(1)
    print(f"VALIDATION PASSED: {len(reg['experiments'])} historical experiments, {nfiles} files, {len(list((ROOT/'archive/source_archives').glob('*.zip')))} original archives.")
    if args.hashes: print('SHA256 provenance checks: passed')
    print('JSON syntax and required-file checks: passed')

def cmd_summary(args):
    p=ROOT/'results'/'experiment_summary.csv'
    with p.open(newline='',encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    if args.csv:
        print(p)
        return
    for r in rows:
        print(f"{r['experiment_id']:<18} {r['status']:<36} {r['headline']}")

def render_step(step):
    if step['type']=='copy': return f"COPY {step['src']} -> {step['dst']}  (cwd={step.get('cwd','.')})"
    argv=[sys.executable if x=='{python}' else x for x in step['argv']]
    return f"RUN  {' '.join(argv)}  (cwd={step.get('cwd','.')})"

def cmd_plan(args):
    r=get_record(args.id); rep=r.get('reproduction',{})
    print(f"Experiment: {r['id']} — {r['title']}")
    print(f"Status: {r.get('status','unknown')} | reproduction mode: {rep.get('mode','not-defined')}")
    if rep.get('notes'): print('\nNotes:',rep['notes'])
    steps=rep.get('steps',[])
    if not steps:
        print('\nNo command-line recipe. See the experiment README/notebook.'); return
    print('\nReproduction plan:')
    for i,s in enumerate(steps,1): print(f"{i:02d}. {render_step(s)}")
    if rep.get('mode')=='partial': print('\nWARNING: this is a partial historical protocol. Use --allow-partial to execute it.')
    print('\nExecution is isolated: the manager copies the historical workspace into runs/reproductions/ before running commands.')

def clean_workspace(workspace, patterns):
    for pattern in patterns:
        for p in workspace.glob(pattern):
            if p.is_dir(): shutil.rmtree(p)
            elif p.exists(): p.unlink()

def cmd_reproduce(args):
    r=get_record(args.id); rep=r.get('reproduction',{}); steps=rep.get('steps',[])
    cmd_plan(args)
    if not args.execute: return
    if not steps: raise SystemExit('This experiment has no executable command recipe.')
    if rep.get('mode')=='partial' and not args.allow_partial:
        raise SystemExit('Refusing to execute a partial historical recipe without --allow-partial.')
    src=ROOT/r['path']
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    run_name=args.name or f"{args.id}_{stamp}"
    dest=RUNS/'reproductions'/run_name
    if dest.exists(): raise SystemExit(f"Run directory already exists: {dest}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(src,dest)
    clean_workspace(dest,rep.get('clean_before',[]))
    logdir=dest/'_manager_logs';logdir.mkdir(exist_ok=True)
    meta={'experiment_id':args.id,'run_name':run_name,'started_at':datetime.now(timezone.utc).isoformat(),'source_workspace':r['path'],'steps':[],'status':'running'}
    (dest/'_manager_run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for i,s in enumerate(steps,1):
        cwd=dest/s.get('cwd','.')
        if not cwd.is_dir(): raise SystemExit(f"Step {i}: working directory missing: {cwd}")
        rec={'index':i,'description':s.get('description',''),'started_at':datetime.now(timezone.utc).isoformat(),'command':render_step(s)}
        if s['type']=='copy':
            a=cwd/s['src']; b=cwd/s['dst']; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(a,b); rc=0; out=f"Copied {a} -> {b}"
        else:
            argv=[sys.executable if x=='{python}' else x for x in s['argv']]
            proc=subprocess.run(argv,cwd=cwd,text=True,capture_output=True)
            rc=proc.returncode; out=proc.stdout; err=proc.stderr
            (logdir/f"step_{i:02d}.stdout.log").write_text(out,encoding='utf-8')
            (logdir/f"step_{i:02d}.stderr.log").write_text(err,encoding='utf-8')
        rec.update({'returncode':rc,'finished_at':datetime.now(timezone.utc).isoformat()})
        meta['steps'].append(rec)
        (dest/'_manager_run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(f"[{i}/{len(steps)}] returncode={rc}: {rec['command']}")
        if rc!=0:
            meta['status']='failed';meta['failed_step']=i;meta['finished_at']=datetime.now(timezone.utc).isoformat()
            (dest/'_manager_run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            raise SystemExit(f"Reproduction stopped at step {i}. Logs: {logdir}")
    meta['status']='completed';meta['finished_at']=datetime.now(timezone.utc).isoformat()
    (dest/'_manager_run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"\nReproduction completed. Outputs are isolated at: {dest.relative_to(ROOT)}")

def cmd_new(args):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{1,40}',args.id): raise SystemExit('ID must be 2–41 chars: letters, digits, _ or -; start with a letter/digit.')
    dest=ROOT/'experiments'/'custom'/args.id
    if dest.exists(): raise SystemExit(f"Experiment already exists: {dest}")
    dest.mkdir(parents=True)
    for d in ['data','outputs/checkpoints','outputs/metrics','outputs/figures','outputs/logs']: 
        (dest/d).mkdir(parents=True,exist_ok=True)
        (dest/d/'.gitkeep').write_text('',encoding='utf-8')
    exp={'id':args.id,'title':args.title,'parent':args.parent,'status':'planned','created_at':datetime.now(timezone.utc).isoformat(),'hypothesis':'','independent_variables':[],'dependent_variables':[],'controls':[],'protocol':'Edit experiment.json and config.json before running.','notes':[]}
    (dest/'experiment.json').write_text(json.dumps(exp,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    config={'seed':42,'device':'cpu','model':{'architecture':'','n_units':128},'training':{'optimizer':'Adam','learning_rate':0.001,'steps':1000,'losses':[]},'data':{'source_experiment_ids':[args.parent] if args.parent else [],'train_split':'','validation_split':'','test_split':''},'evaluation':{'metrics':[],'acceptance_criteria':[]}}
    (dest/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    template=(ROOT/'templates/custom_experiment/experiment.py').read_text(encoding='utf-8')
    (dest/'experiment.py').write_text(template,encoding='utf-8')
    (dest/'README.md').write_text(f"# {args.id}: {args.title}\n\nParent: `{args.parent or 'none'}`.\n\n1. Edit `experiment.json` to specify the hypothesis and design.\n2. Edit `config.json` to specify model, training, data splits and evaluation.\n3. Implement `experiment.py`.\n4. Run `python run.py run {args.id}`.\n5. Outputs are written to `runs/custom/{args.id}/<run-name>/`.\n",encoding='utf-8')
    print(f"Created: {dest.relative_to(ROOT)}")
    print(f"Next: edit {dest.relative_to(ROOT)}/experiment.json, config.json and experiment.py")

def cmd_run(args):
    dest=ROOT/'experiments'/'custom'/args.id
    if not dest.is_dir(): raise SystemExit('`run` is for new experiments under experiments/custom. For historical experiments use `reproduce`.')
    config=dest/'config.json';script=dest/'experiment.py'
    if not config.exists() or not script.exists(): raise SystemExit('Missing config.json or experiment.py')
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S');name=args.name or f"{args.id}_{stamp}"
    out=RUNS/'custom'/args.id/name
    if out.exists(): raise SystemExit(f"Run output exists: {out}")
    for d in ['checkpoints','metrics','figures','logs']: (out/d).mkdir(parents=True,exist_ok=True)
    cfg=out/'config_snapshot.json';shutil.copy2(config,cfg)
    meta={'experiment_id':args.id,'run_name':name,'started_at':datetime.now(timezone.utc).isoformat(),'status':'dry_run' if args.dry_run else 'running','config_sha256':sha256(cfg)}
    (out/'run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if args.dry_run:
        print(f"Dry run created: {out.relative_to(ROOT)}");return
    proc=subprocess.run([sys.executable,str(script),'--config',str(cfg),'--output',str(out)],cwd=ROOT,text=True,capture_output=True)
    (out/'logs/stdout.log').write_text(proc.stdout,encoding='utf-8');(out/'logs/stderr.log').write_text(proc.stderr,encoding='utf-8')
    meta.update({'status':'completed' if proc.returncode==0 else 'failed','returncode':proc.returncode,'finished_at':datetime.now(timezone.utc).isoformat()})
    (out/'run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"Run status: {meta['status']} | output: {out.relative_to(ROOT)}")
    if proc.returncode: print(proc.stderr[-3000:]);raise SystemExit(proc.returncode)


def cmd_archive_run(args):
    source=RUNS/'custom'/args.id/args.name
    if not source.is_dir(): raise SystemExit(f"Run not found: {source.relative_to(ROOT)}")
    target=ROOT/'experiments'/'custom'/args.id/'outputs'/'archived_runs'/args.name
    if target.exists(): raise SystemExit(f"Archived run already exists: {target.relative_to(ROOT)}")
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(source,target)
    expfile=ROOT/'experiments'/'custom'/args.id/'experiment.json'
    exp=json.loads(expfile.read_text(encoding='utf-8'))
    runmeta=json.loads((source/'run.json').read_text(encoding='utf-8')) if (source/'run.json').exists() else {'status':'unknown'}
    exp.setdefault('archived_runs',[]).append({'name':args.name,'path':str(target.relative_to(ROOT)),'status':runmeta.get('status','unknown'),'archived_at':datetime.now(timezone.utc).isoformat()})
    expfile.write_text(json.dumps(exp,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"Archived run into tracked workspace: {target.relative_to(ROOT)}")
    print('You can now review and commit this folder to Git.')

def main():
    p=argparse.ArgumentParser(description='Unified LDS-EI-RNN experiment manager')
    sub=p.add_subparsers(dest='action',required=True)
    a=sub.add_parser('list',help='List historical and custom experiments');a.set_defaults(func=cmd_list)
    a=sub.add_parser('show',help='Show experiment metadata');a.add_argument('id');a.set_defaults(func=cmd_show)
    a=sub.add_parser('validate',help='Validate registry, required files, JSON and source archives');a.add_argument('--hashes',action='store_true',help='Also verify SHA256 provenance manifest');a.set_defaults(func=cmd_validate)
    a=sub.add_parser('summary',help='Print consolidated historical results');a.add_argument('--csv',action='store_true');a.set_defaults(func=cmd_summary)
    a=sub.add_parser('plan',help='Print reproduction recipe without executing');a.add_argument('id');a.set_defaults(func=cmd_plan)
    a=sub.add_parser('reproduce',help='Reproduce a historical experiment in an isolated copy');a.add_argument('id');a.add_argument('--execute',action='store_true');a.add_argument('--allow-partial',action='store_true');a.add_argument('--name');a.set_defaults(func=cmd_reproduce)
    a=sub.add_parser('new',help='Create a new experiment workspace');a.add_argument('id');a.add_argument('--title',required=True);a.add_argument('--parent',default='');a.set_defaults(func=cmd_new)
    a=sub.add_parser('run',help='Run a custom experiment workspace');a.add_argument('id');a.add_argument('--name');a.add_argument('--dry-run',action='store_true');a.set_defaults(func=cmd_run)
    a=sub.add_parser('archive-run',help='Copy a custom run into the tracked experiment workspace');a.add_argument('id');a.add_argument('--name',required=True);a.set_defaults(func=cmd_archive_run)
    from visualization.cli import cmd_visualize
    a=sub.add_parser("visualize",help="Audit, plan, render and review historical scientific figures");a.add_argument("id",nargs="?");a.add_argument("--all",action="store_true");a.add_argument("--plan-only",action="store_true");a.add_argument("--review",action="store_true");a.add_argument("--output");a.set_defaults(func=cmd_visualize)
    args=p.parse_args();args.func(args)
if __name__=='__main__':main()
