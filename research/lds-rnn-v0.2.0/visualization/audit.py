"""Inventory historical assets and their parse status without modifying the archive."""
import csv, json, hashlib
from collections import Counter
from pathlib import Path
from .plan import PLAN

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def audit(root,out):
    reg=json.loads((root/'configs/experiment_registry.json').read_text(encoding='utf8'));rows=[];summary=[]
    sources={s for d in PLAN for s in d['sources']}
    for rec in reg['experiments']:
        counts=Counter()
        for f in sorted((root/rec['path']).rglob('*')):
            if not f.is_file() or '__pycache__' in f.parts:continue
            rel=f.relative_to(root).as_posix();ext=f.suffix.lower();counts[ext]+=1;status='inventoried'
            if ext=='.json':json.loads(f.read_text(encoding='utf8'));status='JSON parsed'
            elif ext=='.csv':
                with f.open(encoding='utf-8-sig',newline='') as h: n=sum(1 for _ in csv.reader(h));status=f'CSV {max(n-1,0)} data rows'
            elif ext=='.ipynb':status=f'Notebook {len(json.loads(f.read_text(encoding="utf8"))["cells"])} cells'
            rows.append(dict(experiment=rec['id'],path=rel,format=ext,bytes=f.stat().st_size,status=status,selected=rel in sources))
        summary.append(dict(id=rec['id'],files=sum(counts.values()),formats=dict(counts),limitations=rec['limitations']))
    for f in sources:
        if not (root/f).is_file():raise FileNotFoundError(f)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'data_audit.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/'audit_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(f'Audit: {len(rows)} historical files; {len(sources)} selected direct source paths; {len(summary)} experiment groups')
    return summary
