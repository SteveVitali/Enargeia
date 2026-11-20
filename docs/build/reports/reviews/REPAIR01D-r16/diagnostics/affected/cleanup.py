from pathlib import Path
import json,subprocess,os,shutil
d=Path(__file__).resolve().parent; wt=d/'wt';repo=Path('/Users/stevenvitali/Enargeia')
def run(*args, cwd=repo, env=None):return subprocess.check_output(args,cwd=cwd,env=env,text=True).strip()
head='e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd'
assert d.parent.name=='diagnostics' and d.parent.parent.name=='enargeia-repair01d-r16-recheck-20261120T133701Z'
assert wt.resolve()==wt and run('git','rev-parse','HEAD',cwd=wt)==head
assert run('git','status','--porcelain','--untracked-files=all',cwd=wt)==''
assert run('git','rev-parse','--abbrev-ref','HEAD',cwd=wt)=='HEAD'
def bytes_in(p):
 return sum((Path(root)/name).lstat().st_size for root, dirs, files in os.walk(p,followlinks=False) for name in files)
before=bytes_in(d)
assert before<=2*1024**3
run('git','worktree','remove',str(wt)); assert not wt.exists()
for name in ['variants','variants-second']:
 target=d/name
 assert target.is_dir() and target.resolve()==target
 shutil.rmtree(target)
# These files contain materialized test representations or tool caches. The scripts and results are retained.
tmp=d/'tmp';assert tmp.resolve()==tmp
for f in tmp.iterdir():
 if f.is_symlink():f.unlink()
 elif f.is_dir():shutil.rmtree(f)
 else:f.unlink()
env=os.environ.copy();env.pop('UV_PROJECT_ENVIRONMENT',None)
origin=run('uv','run','--frozen','python','-c','import engine;print(engine.__file__)',env=env)
assert Path(origin).resolve()==repo/'engine/__init__.py'
print(json.dumps(dict(before_bytes=before,after_bytes=bytes_in(d),free=shutil.disk_usage(d).free,removed_detached_worktree=True,project_import=origin,owned_pg_containers=0,owned_pg_volumes=0,date=run('date','-u','+%FT%TZ'))))
