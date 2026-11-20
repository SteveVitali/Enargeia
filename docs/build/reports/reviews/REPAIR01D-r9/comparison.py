import hashlib,json,os,shutil,subprocess
from pathlib import Path
c=Path(os.environ["CONTROL"]).resolve()
wt=c/"diagnostics/review-wt"; d=c/"diagnostics/comparison/guarded"; d.mkdir(exist_ok=False)
src=wt/"frontend/src/client.ts"; test=c/"recheck.test.mjs"
def run(args,**opts):
 return subprocess.run(args,check=True,**opts)
def sha(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
base="be1034e3d4b8abfd248e106b39a8ada2aa72c423"
rel="frontend/src/client.ts"
for label in ("base","remove-newer-join"):
 target=d/label
 target.mkdir()
 p=target/"client.ts"
 shutil.copyfile(src,p)
 (target/"wire.generated.ts").symlink_to(src.with_name("wire.generated.ts"))
 (target/"node_modules").symlink_to(wt/"frontend/node_modules")
 if label=="base":
  patch=run(["git","-C",str(wt),"diff","--no-ext-diff","-R",base,"HEAD","--",rel],capture_output=True).stdout
  run(["patch","-s",str(p)],input=patch,cwd=target)
  assert run(["git","hash-object",str(p)],capture_output=True).stdout==run(["git","-C",str(wt),"rev-parse",base+":"+rel],capture_output=True).stdout
 else:
  clause="read.startedAfter >= refresh"
  s=p.read_text();assert s.count(clause)==1
  p.write_text(s.replace(clause,"read.startedAfter === refresh"))
 names=["an earlier visibility"] if label!="base" else ["an earlier visibility","delayed projection: reversed order"]
 for j,pattern in enumerate(names):
  log=c/(label+"-"+str(j)+".log")
  args=["node","--test","--test-reporter=spec","--test-name-pattern",pattern,str(test)]
  with log.open("wb") as f:
   result=subprocess.run(args,cwd=wt,env=dict(os.environ,CLIENT_MODULE=str(p)),stdout=f,stderr=subprocess.STDOUT)
  print(json.dumps(dict(module=str(p),sha256=sha(p),pattern=pattern,command=args,exit=result.returncode,log=log.name)))
  expected=0 if pattern.endswith("reversed order") else 1
  assert result.returncode==expected and (expected==0 or "one resumed GET should satisfy both visibility requests" in log.read_text()),log
