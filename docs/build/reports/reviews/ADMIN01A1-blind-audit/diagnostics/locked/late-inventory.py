import subprocess,json,hashlib,os
from pathlib import Path
def tree(r):
 data=subprocess.check_output(['git','ls-tree','-r','-z',r])
 return {s[1].decode():s[0].split()[-1].decode() for line in data.split(b'\0') if line for s in [line.split(b'\t',1)]}
def safe(path):
 p=Path(path);assert not p.is_absolute() and '..' not in p.parts and 'private' not in p.parts;return p
def working_object(path):
 p=safe(path);digest=hashlib.sha1(f'blob {p.stat().st_size}\0'.encode())
 with p.open('rb') as f:
  while chunk:=f.read(65536):digest.update(chunk)
 return digest.hexdigest()
head=tree('HEAD');fork=tree('aaeb149160661e0e815d1eaff1ccaa9a53fd5e8e');base=tree('97cb4401fb99e134b210343126d8c14946e0d92b')
pick=lambda p:p.startswith(('docs/design/','docs/research/','docs/build/planning/v09/packets/')) or p in ('uv.lock','frontend/package-lock.json') or p.startswith(('engine/','tests/')) and p.endswith(('.sql','.json'))
keys={p for p in head if pick(p)};assert len(keys)==1355 and keys=={p for p in fork if pick(p)}
for p in keys:
 obj=working_object(p);assert obj==head[p]==fork[p] and (obj==base.get(p) or p=='frontend/package-lock.json' and p not in base)
print('1355 final fixed source/config paths match working files and whole-repair fork; 1354 match original whole-A1 base and npm lock is new')
previous=tree('2027ee24bc8181620d106de97370ee98964fe2c6');reviewed=tree('4fa511c31c504f6ebbecacd1e18a6bc725daf16a')
p=Path('docs/build/reports/reviews/ADMIN01A1-r4/product-source-inventory.json');assert hashlib.file_digest(p.open('rb'),'sha256').hexdigest()=='e3dd6e536324ae80c5af7c621a6eb04bbb49a470ab92020e3f443cd73dd94f42'
rows=json.loads(p.read_bytes());seen=set();equal=now=0
for path,unchanged,size,digest in rows:
 q=safe(path);assert path not in seen;seen.add(path);obj=reviewed[path]
 assert (previous[path]==obj) is unchanged;equal+=unchanged
 if head.get(path)==obj:
  assert q.stat().st_size==size and working_object(path)==obj
  with q.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
  now+=1
 else:
  assert int(subprocess.check_output(['git','cat-file','-s',obj]))==size
  with subprocess.Popen(['git','cat-file','blob',obj],stdout=subprocess.PIPE) as proc:
   actual=hashlib.file_digest(proc.stdout,'sha256').hexdigest();assert proc.wait()==0
 assert actual==digest
print('historical rows',len(seen),'equal at historical pair',equal,'different',len(seen)-equal,'still equal to current',now)
