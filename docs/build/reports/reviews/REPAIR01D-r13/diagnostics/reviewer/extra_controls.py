import os,subprocess
from pathlib import Path
import controls
d=Path(__file__).resolve().parent
wt=controls.wt
def check(mode,module,before,after,test,expected):
    out=d/('copy-'+mode)
    out.mkdir()
    controls.project(wt/'engine',out/'engine',Path(module).parts[1:])
    for p in ['docs','tests']:(out/p).symlink_to(wt/p)
    src=(wt/module).read_text()
    assert src.count(before)==1
    (out/module).write_text(src.replace(before,after))
    env=dict(os.environ,WT=str(wt),ORIGIN_ROOT=str(out),PYTHONPATH=str(out))
    res=subprocess.run([str(wt/'.venv/bin/python'),'-m','pytest','--import-mode=importlib','-qs','--tb=short',str(d/'test_final_neighbors.py')+'::'+test],cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (d/(mode+'.log')).write_text(res.stdout)
    print(mode,res.returncode,expected in res.stdout)
    assert res.returncode==1 and expected in res.stdout and '1 failed' in res.stdout
check('render','engine/admin/admin01a1/accounts.py','json.dumps(_declared_reference(rt.terms))','(json.dumps(_declared_reference(rt.terms)) if _declared_reference(rt.terms) else "")','test_rendering_failure_category','AssertionError: rendered unavailable diagnostic')
check('conflict-output','engine/foundation/fund03/identity.py','return {**record, "state": "conflict"}, None','return {**record, "state": "conflict", "expected_principal_generation": None}, None','test_integer_record_edge','AssertionError: integer domain at returned record')
