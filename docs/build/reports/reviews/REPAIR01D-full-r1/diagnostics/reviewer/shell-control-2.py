import os,shutil,subprocess,json,hashlib
from pathlib import Path
r=Path(os.environ['REVIEW_ROOT']);tree=r/'tree';d=r/'shell-control-2';d.mkdir(exist_ok=True)
for f in ['index.tsx','client.ts','wire.generated.ts','workbench.css']:
 b=(tree/'frontend/src'/f).read_bytes()
 if f=='index.tsx':
  assert b.count(b'client.dispose();')==1;b=b.replace(b'client.dispose();',b'client.close();')
 (d/f).write_bytes(b)
(d/'node_modules').symlink_to(tree/'frontend/node_modules',target_is_directory=True)
assets=tree/'frontend/dist';js=assets/'workbench.js';css=assets/'workbench.css'
priorjs=js.read_bytes();priorcss=css.read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
try:
 subprocess.run([str(tree/'frontend/node_modules/.bin/esbuild'),str(d/'index.tsx'),'--tsconfig='+str(tree/'frontend/tsconfig.json'),'--bundle','--minify','--format=esm','--target=es2022','--outfile='+str(js)],check=True)
 digest=sha(js.read_bytes());assert digest!=sha(priorjs) and css.read_bytes()==priorcss
 with (r/'shell-removal-2.log').open('w') as f:
  result=subprocess.run([str(tree/'frontend/node_modules/.bin/playwright'),'test','--grep','same browser account lifecycle'],cwd=tree/'frontend',stdout=f,stderr=subprocess.STDOUT)
 log=(r/'shell-removal-2.log').read_text()
 print('installed source',d/'index.tsx','served digest match',digest in log,'exit',result.returncode)
 print('control location', 'peer_closed' in log, 'Received: false' in log)
 assert result.returncode==1 and digest in log and 'peer_closed' in log and 'false' in log
finally:
 js.write_bytes(priorjs);css.write_bytes(priorcss);assert sha(js.read_bytes())==sha(priorjs)
print('restored intact bundle',sha(priorjs))

