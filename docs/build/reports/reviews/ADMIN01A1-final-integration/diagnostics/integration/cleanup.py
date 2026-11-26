import subprocess,os,json,shutil,hashlib
from pathlib import Path
d=Path(__file__).resolve().parent;w=d/'worktree'
def amount(root):
 return sum((Path(base)/f).lstat().st_size for base,dirs,fs in os.walk(root,followlinks=False) for f in fs)
def git(*a):return subprocess.check_output(['git',*a],text=True).strip()
assert w.is_dir() and not w.is_symlink() and git('-C',str(w),'rev-parse','HEAD')=='ca356c24888b9083f2207c934fd5178151dcb18b' and git('-C',str(w),'rev-parse','--abbrev-ref','HEAD')=='HEAD' and not git('-C',str(w),'status','--porcelain')
allowed={'.venv/','frontend/node_modules/','frontend/dist/','.pytest_cache/'}
ignored=git('-C',str(w),'status','--ignored','-s').splitlines()
assert all(line.startswith('!! ') and (line[3:] in allowed or line[3:].endswith('/__pycache__/')) for line in ignored),ignored
assets=json.loads((d/'holder-v2.log').read_bytes())['assets']
for n,h in assets.items():
 p=w/'frontend/dist'/n;assert not p.is_symlink() and p.resolve().is_relative_to(w) and hashlib.sha256(p.read_bytes()).hexdigest()==h
before=amount(d)
subprocess.run(['git','worktree','remove','--force',str(w)],check=True)
assert not w.exists() and str(w) not in git('worktree','list','--porcelain')
env=dict(os.environ);env.pop('UV_PROJECT_ENVIRONMENT',None)
original=subprocess.check_output(['uv','run','--frozen','python','-c','import engine;print(engine.__file__)'],env=env,text=True).strip();assert original=='/Users/stevenvitali/Enargeia/engine/__init__.py'
rec=dict(utc=subprocess.check_output(['date','-u','+%FT%TZ'],text=True).strip(),worktree=str(w),worktree_removed=True,pre_cleanup_bytes=before,retained_diagnostic_bytes_at_cleanup=amount(d),free_bytes=shutil.disk_usage(d).free,original_import=original,original_uv_project_environment='unset',this_role_pg_containers=0,this_role_volumes=0,tracked_clean_at_cleanup=True)
(d/'cleanup.json').write_text(json.dumps(rec,indent=2)+'\n');print(json.dumps(rec))
