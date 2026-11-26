from pathlib import Path
import os,sys,stat,json,hashlib,shutil,subprocess
w=Path(sys.argv[1]);s=Path.cwd()/'frontend';dest=w/'frontend'
for n in ['package-lock.json','package.json']:
 assert (s/n).read_bytes()==(dest/n).read_bytes()
locked=json.loads((dest/'package-lock.json').read_bytes())['packages']
installed=json.loads((s/'node_modules/.package-lock.json').read_bytes())['packages']
platform,arch=subprocess.check_output(['node','-p','process.platform+" "+process.arch'],text=True).split()
for k,v in locked.items():
 if not k:continue
 if k not in installed:
  assert v.get('optional') and (platform not in v.get('os',[platform]) or arch not in v.get('cpu',[arch])),k
 else:
  assert v==installed[k] and json.loads((s/k/'package.json').read_bytes())['version']==v['version'],k
assert installed.keys()<=locked.keys()
def inventory(p):
 out={}
 for base,ds,fs in os.walk(p,followlinks=False):
  for n in ds+fs:
   f=Path(base)/n;st=f.lstat();mode=st.st_mode
   if stat.S_ISLNK(mode):
    val=os.readlink(f);assert not os.path.isabs(val) and f.resolve(strict=True).is_relative_to(p)
   elif stat.S_ISREG(mode):val=hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
   else:assert stat.S_ISDIR(mode);val=''
   out[str(f.relative_to(p))]=(mode,val,st.st_dev,st.st_ino)
 return out
src=s/'node_modules';tgt=dest/'node_modules'
original=inventory(src)
if tgt.exists():
 assert not list(tgt.iterdir());tgt.rmdir()
shutil.copytree(src,tgt,symlinks=True);copied=inventory(tgt)
assert original.keys()==copied.keys()
for k,v in original.items():assert v[:2]==copied[k][:2] and v[2:]!=copied[k][2:],k
seen={str(p.parent.relative_to(s)) for p in src.glob('**/package.json') if p.parent.parent.name=='node_modules' or (p.parent.parent.name.startswith('@') and p.parent.parent.parent.name=='node_modules')}
assert seen==set(installed),(seen-set(installed),set(installed)-seen)
print(json.dumps(dict(installed=len(installed),absent_optional=len(locked)-1-len(installed),paths=len(copied),tree_identity=hashlib.sha256(json.dumps(sorted((k,v[:2]) for k,v in original.items())).encode()).hexdigest(),distinct_inode=True,mode_link_and_bytes_equal=True)))
