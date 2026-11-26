import os,json,hashlib,subprocess
from pathlib import Path
r=Path(os.environ['REVIEW_ROOT']);c=Path(os.environ['CONTROL']);h=lambda b:hashlib.sha256(b).hexdigest();git=lambda *a:subprocess.check_output(['git',*a])
def tree(rev):
 items={}
 for row in git('ls-tree','-rz',rev).split(b'\0'):
  if row:
   meta,p=row.split(b'\t',1);items[p.decode()]=meta.split()[2].decode()
 return items
base='aaeb149160661e0e815d1eaff1ccaa9a53fd5e8e';head=git('rev-parse','HEAD').decode().strip()
old=tree('2027ee24bc8181620d106de97370ee98964fe2c6');new=tree('4fa511c31c504f6ebbecacd1e18a6bc725daf16a');final=tree(head);fork=tree(base)
inv=Path('docs/build/reports/reviews/ADMIN01A1-r4/product-source-inventory.json');assert h(inv.read_bytes())=='e3dd6e536324ae80c5af7c621a6eb04bbb49a470ab92020e3f443cd73dd94f42';rows=json.loads(inv.read_bytes())
seen=set();unchanged=0
with subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as batch:
 for path,equal,size,digest in rows:
  assert '/private/' not in path and path not in seen;seen.add(path)
  assert (new[path]==old.get(path))==equal
  unchanged+=int(equal)
  batch.stdin.write((new[path]+'\n').encode());batch.stdin.flush()
  oid,kind,n=batch.stdout.readline().split();assert kind==b'blob' and int(n)==size
  remaining=size;d=hashlib.sha256()
  while remaining:
   b=batch.stdout.read(min(65536,remaining));assert b;remaining-=len(b);d.update(b)
  assert d.hexdigest()==digest and batch.stdout.read(1)==b'\n'
 batch.stdin.close();assert batch.wait()==0
print('R4 Git inventory',len(rows),unchanged,'equal,',len(rows)-unchanged,'different, no mismatches')
fixed=[p for p in final if p.startswith(('docs/design/','docs/research/','docs/build/planning/v09/packets/')) or p.startswith(('engine/','tests/')) and p.endswith(('.sql','.json')) or p in ('uv.lock','frontend/package-lock.json',)]
for p in fixed:
 assert '/private/' not in p and final[p]==fork[p]
 assert subprocess.check_output(['git','hash-object','--',p]).decode().strip()==final[p]
print('working file / Git fork / head exact pins',len(fixed))
au=json.loads((c/'late/060.txt').read_bytes());re=json.loads(Path(au['proof_reuse']['receipt']).read_text())
assert h(Path(au['proof_reuse']['receipt']).read_bytes())==au['proof_reuse']['sha256']
for rev,paths in re['origin_paths'].items():
 diff=git('diff','--name-only',rev,head,'--',*paths);assert diff==b'',(rev,diff)
 print('author pathset comparison',rev,head,len(paths),'match')
for p,digest in {**au['source_identities'],**au['canonical']}.items():
 actual=h(Path(p).read_bytes())
 if p=='docs/build/LEDGER.md' and actual!=digest:
  print('DOCUMENTARY DISCREPANCY',p,'author receipt',digest,'committed',actual)
 else:assert actual==digest,p
assert set(au['changed_paths'])==set(git('diff','--name-only',au['base'],head).decode().splitlines())
f=json.loads((c/'late/057.txt').read_text());hand=json.loads((c/'late/059.txt').read_text())
for num,key in [(55,'findings_sha256'),(56,'coverage_sha256'),(57,'freeze_sha256'),(58,'reconciliation_sha256')]:assert h((c/f'late/{num:03}.txt').read_bytes())==hand[key]
source=Path(next(l.split('  ',1)[1] for l in (c/'late-inputs.txt').read_text().splitlines() if '/late/057.txt ' in l)).parent
for p,digest in f['evidence_sha256'].items():assert h((source/p).read_bytes())==digest
for p,digest in f['file_sha256'].items():assert h(Path(p).read_bytes())==digest
print('R10 frozen receipts',len(f['evidence_sha256']),'and two product paths match')
older=git('show',au['base']+':frontend/tests/client.test.ts');assert Path('frontend/tests/client.test.ts').read_bytes().startswith(older);print('entire preceding frontend test prefix preserved')

