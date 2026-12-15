import subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_manager_list():
    p=subprocess.run([sys.executable,str(ROOT/"run.py"),"list"],cwd=ROOT,text=True,capture_output=True)
    assert p.returncode==0, p.stderr
    assert "S3-E3-E5" in p.stdout
def test_manager_validate():
    p=subprocess.run([sys.executable,str(ROOT/"run.py"),"validate","--hashes"],cwd=ROOT,text=True,capture_output=True)
    assert p.returncode==0, p.stdout+p.stderr

def test_visualization_plan():
    import json
    p=subprocess.run([sys.executable,str(ROOT/'run.py'),'visualize','--plan-only'],cwd=ROOT,text=True,capture_output=True)
    assert p.returncode==0,p.stderr
    assert len(json.loads(p.stdout))==8

def test_visualization_review():
    p=subprocess.run([sys.executable,str(ROOT/'run.py'),'visualize','--review'],cwd=ROOT,text=True,capture_output=True)
    assert p.returncode==0,p.stdout+p.stderr
