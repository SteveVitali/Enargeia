import json, os, shutil, subprocess
from pathlib import Path
d=Path(__file__).resolve().parent
repo=Path('/Users/stevenvitali/Enargeia')
wt=d/'wt'
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
def size():
    return sum((Path(root)/f).lstat().st_size for root,dirs,files in os.walk(d,followlinks=False) for f in files)
head='26bddcbc9f731087457c54de1e1451f6e0a708dc'
assert git('-C',str(wt),'rev-parse','HEAD')==head and not git('-C',str(wt),'branch','--show-current')
assert not git('-C',str(wt),'status','--porcelain','--untracked-files=all')
before=size()
git('-C',str(repo),'worktree','remove',str(wt))
assert not wt.exists() and str(wt) not in git('-C',str(repo),'worktree','list','--porcelain')
for name in ('base-expiry','base-form','status','config','record','render','conflict-output'):
    shutil.rmtree(d/('copy-'+name))
for q in (d/'tmp').iterdir():
    if q.is_dir() and not q.is_symlink():shutil.rmtree(q)
    else:q.unlink()
if (d/'__pycache__').exists():shutil.rmtree(d/'__pycache__')
(d/'pages.py').unlink()
env=os.environ.copy()
for key in ('UV_PROJECT_ENVIRONMENT','PYTHONPATH','VIRTUAL_ENV'):env.pop(key,None)
cmd=['uv','run','--frozen','python','-c','import engine;print(engine.__file__)']
out=subprocess.check_output(cmd,cwd=repo,env=env,text=True).strip()
independent=subprocess.check_output([str(repo/'.venv/bin/python'),'-I','-c','import engine;print(engine.__file__)'],cwd=d,env=env,text=True).strip()
assert Path(out)==Path(independent)==repo/'engine/__init__.py'
record=dict(owned_worktree=str(wt),head=head,removed=True,disposable_module_copies_removed=7,container_created=False,volume_created=False,worktree_import_at_setup=(d/'setup.log').read_text().splitlines()[-1],original_uv_import=out,original_isolated_import=independent,bytes_before_cleanup=before,scratch_bytes_after=size(),filesystem_free_bytes=shutil.disk_usage(d).free)
(d/'cleanup.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
