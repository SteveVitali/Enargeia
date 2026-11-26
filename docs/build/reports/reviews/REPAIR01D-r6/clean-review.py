from pathlib import Path
import os,subprocess,json,shutil
c=Path(__file__).resolve().parent
envdir=c/'diagnostics/env'
w=envdir/'worktree'
repo=Path('/Users/stevenvitali/Enargeia')
head=json.loads((c/'runtime.json').read_text())['initial_head']
def total(p):
    return sum((Path(b)/f).lstat().st_size for b,_,fs in os.walk(p,followlinks=False) for f in fs)
def git(*args):
    return subprocess.check_output(['git','-C',w,*args],text=True).strip()
assert git('rev-parse','HEAD')==head and not git('status','--porcelain')
assert subprocess.run(['git','-C',w,'symbolic-ref','-q','HEAD'],capture_output=True).returncode==1
print("Environment bytes before cleanup",total(envdir))
names={'worktree','ordinary-visibility-base','ordinary-visibility-removal','mounted-check','pinned-visibility-base','pinned-visibility-removal','pinned-reporting-base','pinned-reporting-removal'}
assert {p.name for p in envdir.iterdir()}==names
live=[line for line in subprocess.check_output(['ps','-ax','-o','pid=,comm=,args='],text=True).splitlines() if 'browser_fixture.py' in line and (str(w) in line or str(w).replace('/private/tmp/','/tmp/') in line) and '.venv/bin/python -u' in line and 'bash -' not in line and 'zsh -' not in line]
assert not live, 'fixture still present'
subprocess.run(['git','-C',repo,'worktree','remove','--force',w],check=True)
for name in sorted(names-{'worktree'}):shutil.rmtree(envdir/name)
assert not w.exists() and not list(envdir.iterdir())
print('Owned worktree and temporary environments removed; fixture process absent; no PG container or volume created.')
print('Final environment bytes',total(envdir))
print('Available disk bytes',shutil.disk_usage(repo).free)
