import subprocess, os, shutil, json
from pathlib import Path
d=Path(__file__).resolve().parent;wt=d/'wt';project=Path('/Users/stevenvitali/Enargeia')
assert wt.resolve()==wt and wt.exists()
checked=json.loads((d/'conserve.log').read_text())
g=lambda *args:subprocess.check_output(['git','-C',str(wt),*args])
assert g('rev-parse','HEAD').decode().strip()==checked['head']
assert not g('status','--porcelain','--untracked-files=all')
assert subprocess.run(['git','-C',str(wt),'symbolic-ref','--quiet','HEAD']).returncode==1
subprocess.run(['git','-C',str(project),'worktree','remove','--force',str(wt)],check=True)
assert not wt.exists() and str(wt).encode() not in subprocess.check_output(['git','-C',str(project),'worktree','list','--porcelain'])
for name in ['selected-control-assets','selected-control-results']:
 p=d/name
 if p.exists():shutil.rmtree(p)
env=os.environ.copy();env.pop('PYTHONPATH',None);env.pop('UV_PROJECT_ENVIRONMENT',None);env.pop('VIRTUAL_ENV',None);env['UV_OFFLINE']='1'
out=subprocess.check_output(['uv','run','--frozen','python','-c','import engine;print(engine.__file__)'],cwd=project,env=env,text=True).strip()
assert out==str(project/'engine/__init__.py')
print('own detached worktree removed; original editable import:',out)
print('own fixture/browser processes closed. No PostgreSQL container or volume created in this recheck.')
print('remaining clean diagnostic bytes:',sum(p.lstat().st_size for p in d.rglob('*') if p.is_file()),'free bytes:',shutil.disk_usage(d).free)
