from pathlib import Path
import subprocess, hashlib, json
c=Path.cwd(); root=c/'diagnostics/detached'; wt=root/'worktree'; source='frontend/src/client.ts'
head='be1034e3d4b8abfd248e106b39a8ada2aa72c423'; base='c66b90dec9e6d9f553bc34ca52e178f32c2f0ae8'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=wt,text=True).strip()==head
s=(wt/source).read_bytes()
out={}
for name,old,new in [('success-removal',b'recordWait(result.info.observedAt, result.info.retryAfter);',b'void result.info.retryAfter;'),('problem-removal',b'validated?.(at, retryDelay(header, at), after);',b'void validated;'),('prior-client',None,None)]:
 d=root/name;d.mkdir();f=d/'client.ts';(d/'wire.generated.ts').symlink_to(wt/'frontend/src/wire.generated.ts');(d/'node_modules').symlink_to(wt/'frontend/node_modules')
 if old:
  assert s.count(old)==1; f.write_bytes(s.replace(old,new))
 else:
  f.write_bytes(s)
  patch=subprocess.check_output(['git','diff','--no-ext-diff','-R',base,head,'--',source],cwd=wt)
  subprocess.run(['patch','-s',str(f)],input=patch,cwd=d,check=True)
  assert subprocess.check_output(['git','hash-object',str(f)],cwd=wt)==subprocess.check_output(['git','rev-parse',base+':'+source],cwd=wt)
 out[name]={'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'remove':old.decode() if old else None,'replace':new.decode() if new else None}
print(json.dumps(out,indent=2))
