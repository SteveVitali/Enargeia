from pathlib import Path
import os,subprocess as sp,shutil
d=Path(__file__).resolve().parent;c=d.parents[1];w=c/'diagnostics/locked/checkout';tmp=d/'temporary-copy';assert not tmp.exists()
ids=['test_snapshot_initial[result]','test_form_boundary[string-400]','test_restricted_surface[empty-key-400]','test_restricted_surface[unknown-400]','test_restricted_surface[false-400]']
mods=[
 ('admin/admin01a1/reader.py','if problem[0] == "unavailable":\n            raise ReadFailure("current_authority_unknown", 503, "identity")','if problem[0] == "unavailable":\n            raise ReadFailure("unauthenticated", 401, "identity")','401',0),
 ('admin/admin01a1/accounts.py','if not valid_signup_reference(ref):\n        raise SafeFailure("invalid_request", 400)','if not valid_signup_reference(ref):\n        raise SafeFailure("proof_required", 403)','403 == 400',1),
 ('foundation/fund03/identity.py','not 1 <= len(idempotency_key) <= 256','not 0 <= len(idempotency_key) <= 256',"'conflict' == '400'",2),
 ('foundation/fund03/identity.py','or action not in ACCOUNT_ACTIONS','',"'refused' == '400'",3),
 ('foundation/fund03/identity.py','or not _generation(\n                expected_principal_generation\n            )','',"'conflict' == '400'",4),
]
def run(origin, chosen, suffix):
 env=dict(os.environ,REVIEW_INPUTS=str(c/'early'),REVIEW_ORIGIN=str(origin),PYTHONPATH=str(origin),PYTHONDONTWRITEBYTECODE='1')
 args=[str(w/'.venv/bin/python'),'-B','-m','pytest','-q','-s','-p','no:cacheprovider','--tb=line']+[str(d/'test_interfaces.py')+'::'+ids[i] for i in chosen]
 out=sp.run(args,cwd=d,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,text=True);(d/(suffix+'.log')).write_text(out.stdout)
 assert ('imported product from '+str(origin)) in out.stdout
 return out
assert run(w,range(len(ids)),'control-intact').returncode==0
try:
 shutil.copytree(w/'engine',tmp/'engine',ignore=shutil.ignore_patterns('__pycache__'))
 for name in ['docs','tests']:(tmp/name).symlink_to(w/name,target_is_directory=True)
 for path,old,new,signal,i in mods:
  dest=tmp/'engine'/path;before=dest.read_text();assert before.count(old)==1
  dest.write_text(before.replace(old,new))
  out=run(tmp,[i],f'control-{i+1}')
  assert out.returncode==1 and '1 failed' in out.stdout and signal in out.stdout, (i,out.stdout[-1300:])
  if i==0: assert 'At index 0 diff: 401 != 503' in out.stdout
  print(i+1,ids[i],signal,'exit',out.returncode,flush=True)
  dest.write_text(before)
finally:
 if tmp.exists():shutil.rmtree(tmp)
