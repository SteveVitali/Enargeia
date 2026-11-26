import os,sys,subprocess
from pathlib import Path
c=Path(os.environ['REVIEW_CONTROL']).resolve();d=c/'diagnostics/independent';w=c/'diagnostics/locked/worktree'
old='405cfd63f584b6ff3e2205afa651eecdf77d898d'
pkg='engine/admin/admin01a1'
copy=d/'error-only-base'
for p in ['engine','engine/admin',pkg]:
    out=copy/p;out.mkdir(parents=True,exist_ok=True)
    for child in (w/p).iterdir():
        if child.name in ('__pycache__','admin','admin01a1'):continue
        if p==pkg and child.name in ('accounts.py','reader.py'):
            data=subprocess.check_output(['git','show',old+':'+p+'/'+child.name],cwd=w)
            (out/child.name).write_bytes(data)
        else:(out/child.name).symlink_to(child)
for p in ('tests','docs'): (copy/p).symlink_to(w/p)
env=dict(os.environ,PYTHONPATH=str(copy),PYTHONDONTWRITEBYTECODE='1')
py=w/'.venv/bin/python'
origin=subprocess.check_output([py,'-c','from engine.admin.admin01a1 import reader,accounts;print(reader.__file__,accounts.__file__,sep="\\n")'],cwd=copy,env=env,text=True).splitlines()
assert all(Path(x).is_relative_to(copy) for x in origin);print(*origin,sep='\n')
for name,case in [('terms','test_mount.py::test_signup_terms_conversion_uses_the_safe_form_error'),('subject','test_reader.py::test_dependency_failure_uses_the_unavailable_problem[TimeoutError-subject]')]:
    result=subprocess.run([py,'-m','pytest','-c',w/'pyproject.toml','-q','--tb=short',str(w/'tests/engine/admin/admin01a1'/case)],cwd=copy,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (d/f'prior-{name}.log').write_text(result.stdout);print(name,result.returncode,result.stdout.splitlines()[-1])
    assert result.returncode==1 and '1 failed' in result.stdout and ('500 == '+('400' if name=='terms' else '503')) in result.stdout
