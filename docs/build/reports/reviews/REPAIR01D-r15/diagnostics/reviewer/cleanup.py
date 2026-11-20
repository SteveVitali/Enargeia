import pathlib, subprocess, os, shutil, json, hashlib
P=pathlib.Path; d=P(__file__).resolve().parent;c=d.parents[1];repo=P('/Users/stevenvitali/Enargeia').resolve();w=d/'tree'
assert 'UV_PROJECT_ENVIRONMENT' not in os.environ
assert w.resolve()==w and w.is_dir()
def git(p,*args):return subprocess.check_output(['git','-C',str(p),*args],text=True)
f=json.loads((c/'freeze.json').read_text())
assert git(w,'rev-parse','HEAD').strip()==f['head'] and not git(w,'status','--porcelain','--untracked-files=all')
assert git(w,'rev-parse','--git-common-dir').strip()==str(repo/'.git')
for name,h in f['file_sha256'].items():assert hashlib.sha256((w/name).read_bytes()).hexdigest()==h
for name,h in f['evidence_sha256'].items():assert hashlib.sha256((c/name).read_bytes()).hexdigest()==h
git(repo,'worktree','remove',str(w))
assert not w.exists() and str(w) not in git(repo,'worktree','list','--porcelain')
for name in ('record-control','transport-control','transport-control-v2','render-controls','shell-control'):
 p=d/name;assert p.parent==d and p.resolve()==p and p.is_dir();shutil.rmtree(p)
# These cache directories were created by this review inside its dedicated tmp.
for name in ('pytest-of-stevenvitali','playwright-transform-cache-501','node-compile-cache'):
 p=d/'tmp'/name
 if p.exists():
  assert p.resolve()==p;shutil.rmtree(p)
origin=subprocess.check_output(['uv','run','--frozen','python','-c','import engine;print(engine.__file__)'],cwd=repo,text=True).strip()
assert origin==str(repo/'engine/__init__.py')
assert git(repo,'rev-parse','HEAD').strip()==f['head']
r=dict(utc=subprocess.check_output(['date','-u','+%FT%TZ'],text=True).strip(),original_import=origin,original_tracked_status=git(repo,'status','--porcelain','--untracked-files=no').strip(),removed_worktree=str(w),removed_worktree_registered=False,reviewer_pg_resources_created=False,free_bytes=shutil.disk_usage(d).free,reviewer_retained_bytes_before_cleanup_record=sum(p.lstat().st_size for p in d.rglob('*') if p.is_file()),processes='fixture servers, browser and diagnostics exited')
(d/'cleanup.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
