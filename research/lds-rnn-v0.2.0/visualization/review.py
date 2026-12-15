"""Machine checks are not visual inspection. Manual review must inspect rendered pages."""
import csv,json
from .audit import digest

def review(root,out):
    manifest=json.loads((out/'figure_manifest.json').read_text(encoding='utf8'));errors=[]
    for entry in manifest['artifacts']:
        for item in entry['files']:
            p=out/item['path']
            if not p.is_file() or digest(p)!=item['sha256']:errors.append(f'Missing or changed artifact: {p}')
        for item in entry['source_hashes']:
            p=root/item['path']
            if not p.is_file() or digest(p)!=item['sha256']:errors.append(f'Missing or changed source: {p}')
    p=out/'tables/T01_task_metrics.csv'
    if p.exists():
        for i,r in enumerate(csv.DictReader(p.open(encoding='utf8')),2):
            k,n=float(r['correct']),float(r['total']);v=float(r['percent'])
            if n<=0 or k<0 or k>n or abs(v-100*k/n)>1e-5:errors.append(f'Invalid count/rate at table line {i}')
    report={'status':'failed' if errors else 'passed','artifact_count':len(manifest['artifacts']),'errors':errors,'scope':'File existence, source/output SHA256, exact counts; not a substitute for manual visual review.'}
    (out/'review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8');print(json.dumps(report,indent=2));return not errors
