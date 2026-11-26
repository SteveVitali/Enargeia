import hashlib,json,os,shutil,stat,sys
from pathlib import Path
p,w=map(Path,sys.argv[1:]); a=p/'node_modules';b=w/'node_modules'
assert (p/'package-lock.json').read_bytes()==(w/'package-lock.json').read_bytes()
assert (p/'package.json').read_bytes()==(w/'package.json').read_bytes()
lk=json.loads((w/'package-lock.json').read_text())['packages']
h=json.loads((a/'.package-lock.json').read_text())['packages']
assert all(lk[k]==v for k,v in h.items()) and all(k=='' or k in h or v.get('optional') for k,v in lk.items())
actual=set()
def scan_pkgs(d):
 for f in d.iterdir():
  if f.name.startswith('.'):continue
  if f.name.startswith('@'):scan_pkgs(f);continue
  path=str(f.relative_to(p)); actual.add(path)
  rec=json.loads((f/'package.json').read_text());assert rec['version']==lk[path]['version'] and rec['name']==lk[path].get('name',path.split('node_modules/')[-1])
  if (f/'node_modules').is_dir():scan_pkgs(f/'node_modules')
scan_pkgs(a);assert actual==set(h)
def inventory(root):
 rows={}
 for path in root.rglob('*'):
  mode=path.lstat().st_mode
  if stat.S_ISLNK(mode):
   t=os.readlink(path);assert not os.path.isabs(t) and path.resolve(strict=True).is_relative_to(root); payload=t
  elif stat.S_ISREG(mode):payload=hashlib.sha256(path.read_bytes()).hexdigest()
  else:assert stat.S_ISDIR(mode);payload=''
  rows[str(path.relative_to(root))]=(mode,payload)
 return rows
src=inventory(a)
assert not b.exists() or not list(b.iterdir())
shutil.copytree(a,b,symlinks=True,dirs_exist_ok=True)
assert inventory(b)==src==inventory(a)
for rel in src:
 assert not os.path.samestat((a/rel).lstat(),(b/rel).lstat())
print('platform packages',len(actual),'file/directory/link entries',len(src),'metadata/versions/lock/bytes/modes/internal links/distinct inodes checked',hashlib.sha256(json.dumps(src,sort_keys=True).encode()).hexdigest())
