"""Isolated copied modules. Only classification or returned record projections differ."""
import os, subprocess, sys
from pathlib import Path
d=Path(__file__).resolve().parent
wt=(d/'wt').resolve()
cases=[
 ('base-expiry','engine/admin/admin01a1/reader.py',None,None,'test_dependency[True-reset-headers]','known expiry versus unknown snapshot'),
 ('base-form','engine/admin/admin01a1/accounts.py',None,None,'test_current_config_scalar','configuration refusal classification'),
 ('status','engine/admin/admin01a1/reader.py','raise ReadFailure("unauthenticated", 401, "identity") from cause','raise ReadFailure("current_authority_unknown", 503, "identity") from cause','test_dependency[True-timeout-headers]','known expiry versus unknown snapshot'),
 ('config','engine/admin/admin01a1/accounts.py','if declaration is None:\n        raise SafeFailure("current_authority_unavailable", 503)','if declaration is None:\n        raise SafeFailure("invalid_request", 400)','test_unavailable_render[bad1]','configuration refusal classification'),
 ('record','engine/foundation/fund03/identity.py','return {**record, "state": "conflict"}, None','return {**record, "state": "conflict", "expected_principal_generation": None}, None','test_action_domain','conflict record preserves the supplied integer'),
]
def project(src,dst,parts):
    dst.mkdir()
    if len(parts)==1:
        for p in src.iterdir():
            if p.name not in (parts[0],'__pycache__'): (dst/p.name).symlink_to(p)
    else:
        for p in src.iterdir():
            if p.name==parts[0]:project(p,dst/p.name,parts[1:])
            elif p.name!='__pycache__':(dst/p.name).symlink_to(p)
def run(name,path,old,new,test,reason):
    sub=d/('copy-'+name)
    sub.mkdir()
    project(wt/'engine',sub/'engine',Path(path).parts[1:])
    (sub/'docs').symlink_to(wt/'docs')
    (sub/'tests').symlink_to(wt/'tests')
    if old is None:
        raw=subprocess.check_output(['git','-C',str(wt),'show','66e62a1667bef6902201013467338d0d6d81a3f6:'+path])
        (sub/path).write_bytes(raw)
    else:
        s=(wt/path).read_text()
        assert s.count(old)==1
        (sub/path).write_text(s.replace(old,new))
    env=dict(os.environ,WT=str(wt),ORIGIN_ROOT=str(sub),PYTHONPATH=str(sub))
    r=subprocess.run([str(wt/'.venv/bin/python'),'-m','pytest','--import-mode=importlib','-q','-s','--tb=short',str(d/'test_surfaces.py')+'::'+test],cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (d/(name+'.log')).write_text(r.stdout)
    # The pre-correction form previously sent 400 on a rendered invalid declaration
    # or raised a native TypeError on redisplay. Require an actual observed outcome.
    print(name,r.returncode,reason in r.stdout,flush=True)
    return r.returncode==1 and reason in r.stdout and 'AssertionError' in r.stdout and '1 failed' in r.stdout
if __name__=='__main__':
    sys.exit(0 if all([run(*c) for c in cases]) else 1)
