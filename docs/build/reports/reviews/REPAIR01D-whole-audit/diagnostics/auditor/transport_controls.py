from pathlib import Path
import json,subprocess,os,hashlib
d=Path(__file__).resolve().parent
w=d/'tree'
p=w/'frontend/src/client.ts'
src=p.read_text()
cases={
 'unused':('if (mediaType(response) !== capabilityRead.problem)\n    void response.body?.cancel().catch(() => undefined);','if (mediaType(response) !== capabilityRead.problem)\n    void response.body;'),
 'late':('if (lifetime.signal.aborted) {\n            void response.body?.cancel().catch(() => undefined);','if (lifetime.signal.aborted) {\n            void response.body;'),
}
def run(module,case):
 return subprocess.run(['node',str(d/'transport.mjs'),str(module),case],capture_output=True,text=True,timeout=20)
results=[]
for test in ['unused','late','later']:
 positive=run(p,test)
 assert positive.returncode==0,(test,positive.stderr)
 results.append({'intact':json.loads(positive.stdout)})
 if test not in cases:continue
 before,after=cases[test];assert src.count(before)==1
 q=d/('frontend-control-'+test);q.mkdir(exist_ok=True)
 module=q/'client.ts';module.write_text(src.replace(before,after))
 (q/'wire.generated.ts').symlink_to(w/'frontend/src/wire.generated.ts')
 (q/'node_modules').symlink_to(w/'frontend/node_modules')
 result=run(module,test)
 assert result.returncode==1 and 'physical body cancelled exactly once' in result.stderr,(test,result.stderr)
 results.append({'control':test,'path':str(module),'hash':hashlib.sha256(module.read_bytes()).hexdigest(),'removed':before,'substituted':after,'exit':result.returncode,'decisive':'physical body cancelled exactly once, 0 != 1'})
 for f in q.iterdir():f.unlink()
 q.rmdir()
print(json.dumps(results,indent=2))
