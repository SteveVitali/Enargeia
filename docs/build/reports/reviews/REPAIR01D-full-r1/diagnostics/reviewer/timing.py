from pathlib import Path
import subprocess,os
r=Path(os.environ['REVIEW_ROOT']);t=r/'tree/frontend/src';d=r/'removal'
for title,old,new,pattern,comparison in [('order','    query.sort();','    // retain caller order','equivalent pending','pending reordered query must share exactly one read'),('timing','      delivery.timing.record(delivery.resource!, at, wait);','      // Leave the diagnostic untouched, omit the physical deadline.','new poll retains','new poll must honor original resource deadline')]:
 body=(t/'client.ts').read_text();assert body.count(old)==1
 altered=d/(title+'.ts');altered.write_text(body.replace(old,new))
 for tag,path,code in [('pre',r/'pre/client.ts',1),('removed',altered,1),('intact',t/'client.ts',0)]:
  cmd=['node','--test','--test-name-pattern',pattern,str(r/'timing.mjs')]
  p=subprocess.run(cmd,env={**os.environ,'CLIENT_UNDER_TEST':str(path)},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=10)
  (r/f'client-{title}-{tag}.log').write_text(p.stdout)
  print(title,tag,path,p.returncode,comparison in p.stdout)
  assert p.returncode==code and (not code or comparison in p.stdout)

