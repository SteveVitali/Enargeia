from pathlib import Path
import os,subprocess,sys
root=Path(os.environ['REVIEW_CONTROL']).resolve()
d=root/'diagnostics/independent';w=root/'diagnostics/locked/worktree';copy=d/'classification-copy'
target={
'engine/admin/admin01a1/reader.py':('raise ReadFailure("current_authority_unknown", 503, "dependency")','raise ReadFailure("dependency_unavailable", 503, "dependency")'),
'engine/admin/admin01a1/accounts.py':('except (CodecError, InstanceError, ValueError, UnicodeError):','except InstanceError:\n        raise SafeFailure("proof_required", 403) from None\n    except (CodecError, ValueError, UnicodeError):'),
'engine/foundation/fund03/identity.py':('return {**record, "state": "conflict"}, None','return {**record, "state": "conflict", "expected_principal_generation": str(expected_principal_generation)}, None')
}
def project(folder):
    src=w/folder;dest=copy/folder;dest.mkdir(parents=True)
    for p in src.iterdir():
        rel=p.relative_to(w).as_posix()
        if p.name=='__pycache__':continue
        to=copy/rel
        if rel in target:
            original=p.read_text();a,b=target[rel];assert original.count(a)==1
            to.write_text(original.replace(a,b))
        elif any(k.startswith(rel+'/') for k in target):
            project(rel)
        else:to.symlink_to(p)
project('engine')
for name in ('docs','tests','pyproject.toml'): (copy/name).symlink_to(w/name)
env=dict(os.environ,PYTHONPATH=str(copy),PYTHONDONTWRITEBYTECODE='1')
python=w/'.venv/bin/python'
cmd=[str(python),'-c','from engine.admin.admin01a1 import reader,accounts;from engine.foundation.fund03 import identity;print(reader.__file__,accounts.__file__,identity.__file__,sep="\\n")']
origins=subprocess.check_output(cmd,cwd=copy,env=env,text=True).splitlines()
assert set(map(Path,origins))=={copy/k for k in target}
print('mutant imported source:',*origins,sep='\n')
probes=d/'test_public_contracts.py'
origtests=w/'tests/engine/admin/admin01a1/test_mount.py'
cases=[(str(probes)+'::test_subject_disconnect[response]','dependency_unavailable'),(str(origtests)+'::test_signup_terms_conversion_uses_the_safe_form_error','403'),(str(probes)+'::test_pure_stale_record[0]',"'str'")]
for i,(case,reason) in enumerate(cases):
    call=subprocess.run([str(python),'-m','pytest','-c',str(w/'pyproject.toml'),'-q','--tb=short',case],cwd=copy,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (d/f'control-{i+1}.log').write_text(call.stdout)
    print(i+1,call.returncode,call.stdout.strip().splitlines()[-1],flush=True)
    assert call.returncode==1 and '1 failed' in call.stdout and reason in call.stdout
