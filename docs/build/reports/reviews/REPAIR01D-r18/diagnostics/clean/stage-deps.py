from pathlib import Path
import hashlib, json, os, platform, shutil, subprocess
pool=Path('/Users/stevenvitali/Enargeia/frontend')
dst=Path('frontend').resolve(); src=pool/'node_modules'
lock=(dst/'package-lock.json').read_bytes();assert lock==(pool/'package-lock.json').read_bytes()
locked=json.loads(lock)['packages']; installed=json.loads((src/'.package-lock.json').read_bytes())['packages']
for name,meta in installed.items():
 assert locked[name]==meta or all(meta.get(k)==locked[name].get(k) for k in ('version','resolved','integrity'))
 assert json.loads((pool/name/'package.json').read_bytes())['version']==meta['version']
for name,meta in locked.items():
 if name and name not in installed:assert meta.get('optional') and ('os' in meta or 'cpu' in meta), name
def inventory(root):
 h=hashlib.sha256();n=0
 for f in sorted(root.rglob('*')):
  rel=f.relative_to(root); 
  if rel.parts[0]=='.cache':continue
  if f.is_symlink():
   assert f.resolve().is_relative_to(root); payload=b'link:'+os.readlink(f).encode()
  elif f.is_file():payload=f.read_bytes()
  else:continue
  h.update(str(rel).encode()+b'\0'+hashlib.sha256(payload).digest());n+=1
 return [n,h.hexdigest()]
before=inventory(src)
target=dst/'node_modules';target.mkdir(exist_ok=True)
for p in src.iterdir():
 if p.name=='.cache':continue
 q=target/p.name
 if p.is_dir():shutil.copytree(p,q,symlinks=True,dirs_exist_ok=True)
 else:shutil.copy2(p,q,follow_symlinks=False)
assert before==inventory(target)==inventory(src)
print('Verified lock, installed package metadata, missing optional platform dependencies and complete installed copy',len(installed),before,hashlib.sha256(lock).hexdigest(),src.resolve(),target.resolve())
