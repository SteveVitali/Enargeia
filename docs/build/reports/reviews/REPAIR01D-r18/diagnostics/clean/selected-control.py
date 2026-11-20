import hashlib, os, shutil, subprocess
from pathlib import Path
d=Path(__file__).resolve().parent; wt=Path.cwd(); dist=wt/'frontend/dist'
prior=d/'actual-build'; assert not dist.is_symlink() and not prior.exists()
def dig(path):return hashlib.sha256(path.read_bytes()).hexdigest()
before={f.name:dig(f) for f in dist.iterdir()}
dist.rename(prior)
try:
 dist.mkdir()
 for filename in before:
  original=(d/'css/neutralized/compiled.css') if filename=='workbench.css' else prior/filename
  shutil.copyfile(original,dist/filename); assert dig(dist/filename)==dig(original)
 run=subprocess.run(['npm','--prefix','frontend','run','test:browser','--','--grep','^.*same browser account lifecycle$','--output',str(d/'selected-control-results')],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 (d/'selected-control-raw.log').write_bytes(run.stdout)
 print('actual changed test exit',run.returncode,'uses same JS',before['workbench.js'],'css',dig(dist/'workbench.css'))
 for check in [b'1 failed',b'retry document width at 320',b'complete request ID inside the alert at 320']:
  assert run.returncode==1 and check in run.stdout,check
 print('only the two expected soft failures for 320px required reflow and request-label bounds:',run.stdout.count(b'Error: '),'error headers')
 assert run.stdout.count(b'Error: ')==2
finally:
 dist.rename(d/'selected-control-assets')
 prior.rename(dist)
 assert before=={f.name:dig(f) for f in dist.iterdir()}
