from pathlib import Path
import os, shutil, subprocess as sp
d=Path(__file__).resolve().parent
c=d.parents[1]; w=c/'diagnostics/locked/checkout'; base='4514775beb1dfe29df7263a91812ab7c9a666fd5'
copy=d/'baseline-copy';assert not copy.exists()
cases=[
 ('engine/admin/admin01a1/reader.py','test_snapshot_initial[result]','401 != 503'),
 ('engine/admin/admin01a1/accounts.py','test_form_boundary[string-400]','403 == 400'),
 ('engine/foundation/fund03/identity.py','test_restricted_surface[empty-key-400]',"'conflict' == '400'"),
 ('engine/foundation/fund03/identity.py','test_restricted_surface[unknown-400]',"'refused' == '400'"),
]
try:
 shutil.copytree(w/'engine',copy/'engine',ignore=shutil.ignore_patterns('__pycache__'))
 for name in ['docs','tests']: (copy/name).symlink_to(w/name,target_is_directory=True)
 for index,(path,node,sig) in enumerate(cases,1):
  dest=copy/path;dest.write_bytes(sp.check_output(['git','-C',str(w),'show',base+':'+path]))
  env=dict(os.environ,REVIEW_ORIGIN=str(copy),PYTHONPATH=str(copy),REVIEW_INPUTS=str(c/'early'),PYTHONDONTWRITEBYTECODE='1')
  run=sp.run([str(w/'.venv/bin/python'),'-B','-m','pytest','-q','-s','-p','no:cacheprovider','--tb=line',str(d/'test_interfaces.py')+'::'+node],cwd=d,env=env,text=True,stdout=sp.PIPE,stderr=sp.STDOUT)
  (d/f'base-{index}.log').write_text(run.stdout)
  assert run.returncode==1 and '1 failed' in run.stdout and sig in run.stdout and f'imported product from {copy}' in run.stdout
  print(path,node,run.returncode,sig,flush=True);dest.write_bytes((w/path).read_bytes())
finally:
 if copy.exists():shutil.rmtree(copy)
