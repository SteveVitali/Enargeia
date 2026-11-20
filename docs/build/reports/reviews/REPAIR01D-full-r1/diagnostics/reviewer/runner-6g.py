import os,sys,subprocess,json,secrets,time
from pathlib import Path
r=Path(os.environ['REVIEW_ROOT']); tree=r/'tree'; run=lambda *c,**kw:subprocess.run(c,check=True,**kw); out=lambda *c:subprocess.check_output(c,text=True).strip()
os.chdir(tree)
os.environ.update(UV_PROJECT_ENVIRONMENT=str(tree/'.venv'),UV_OFFLINE='1',npm_config_offline='true')
image='postgis/postgis:18-3.6@sha256:4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4'
def check(label,cmd):
 started=out('date','-u','+%FT%TZ')
 with (r/(label+'.log')).open('w') as f:
  code=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT).returncode
 with (r/'commands.jsonl').open('a') as f:f.write(json.dumps(dict(label=label,start=started,end=out('date','-u','+%FT%TZ'),argv=cmd,exit=code))+'\n')
 return code
if sys.argv[1]=='main':
 pw=secrets.token_hex(16)
 cid=out('docker','run','--pull=never','--detach','--rm','--platform','linux/amd64','--label','enargeia-independent=060906Z','--env','POSTGRES_PASSWORD='+pw,'--publish','127.0.0.1::5432','--tmpfs','/var/lib/postgresql:rw,size=6g',image)
 (r/'owned-main-6g-id').write_text(cid+'\n')
 try:
  port=out('docker','port',cid,'5432/tcp').split(':')[-1]
  os.environ['ENARGEIA_TEST_PG_DSN']=f'host=127.0.0.1 port={port} user=postgres dbname=postgres password={pw}'
  for _ in range(120):
   if subprocess.run(['docker','exec',cid,'pg_isready','-h','127.0.0.1'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:break
   time.sleep(1)
  else:raise RuntimeError('PG readiness')
  print(out('docker','exec',cid,'psql','-U','postgres','-d','postgres','-tAc','show server_version'))
  sys.exit(check('make-test-6g',['make','test']))
 finally:run('docker','rm','--force','--volumes',cid)
elif sys.argv[1]=='teardown':
 old=set(out('docker','volume','ls','-q').splitlines())
 rc=check('default-teardown',['make','test-pg-teardown']);assert rc==0,rc
 l=(r/'default-teardown.log').read_text().splitlines()
 volume=next(v.rsplit(' ',1)[1] for v in l if 'confirmed absent after session: volume ' in v)
 assert volume not in old
 print('Observed volume was new, preceding inventory size',len(old));print('\n'.join(l[-4:]))
else:sys.exit(check(sys.argv[1],sys.argv[2:]))
