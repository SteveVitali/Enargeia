import json,os,sys,threading
from pathlib import Path
from wsgiref.simple_server import make_server
from django.core.wsgi import get_wsgi_application
from engine.admin.admin01a1 import accounts
from engine.admin.admin01a1.__main__ import PrivateRequestHandler
from engine.admin.admin01a1.runtime import runtime
from engine.admin.admin01a1.terms import FIXTURE_TERMS
assert Path(accounts.__file__).resolve().is_relative_to(Path.cwd().resolve())
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
with make_server('localhost',0,None,handler_class=PrivateRequestHandler) as service:
 os.environ['ENARGEIA_WORKBENCH_PORT']=str(service.server_port)
 service.set_app(get_wsgi_application())
 rt=runtime()
 k,i,v,h=FIXTURE_TERMS
 configs={'alias':(k,'🌍'*256,'v\n<&',h),'other':(k,i,v,'a'*64),'absent':None,'original':FIXTURE_TERMS}
 thread=threading.Thread(target=service.serve_forever);thread.start()
 print(json.dumps({'origin':os.environ['ENARGEIA_TRUSTED_ORIGIN'] if 'ENARGEIA_TRUSTED_ORIGIN' in os.environ else f'http://localhost:{service.server_port}','accounts':accounts.__file__}),flush=True)
 try:
  for line in sys.stdin:
   cmd=line.strip()
   if cmd in configs: rt.terms=configs[cmd]
   else: assert cmd=='state'
   with rt.identity._lock:
    accepted=[r.accepted_terms for r in rt.identity._challenges.values()]
    data=dict(count=len(accepted),deliveries=len(rt.deliveries),signups=len(rt.identity._signups),matches=bool(accepted) and accepted[-1]==rt.terms,terms=rt.terms)
   print(json.dumps(data),flush=True)
 finally:service.shutdown();thread.join()
