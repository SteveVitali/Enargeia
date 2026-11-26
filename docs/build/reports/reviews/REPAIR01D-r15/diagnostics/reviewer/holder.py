"""Legitimate holder comparison using the ordinary restricted signup and mounted sign-in."""
import os
from datetime import UTC,datetime
from uuid import uuid4
from pathlib import Path
import django
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
django.setup()
from django.test import Client
from engine.admin.admin01a1.runtime import runtime
from engine.admin.admin01a1.accounts import SESSION
from tests.engine.admin.admin01a1.test_mount import form,post
rt=runtime()
for label,separator in [('line-feed','\n'),('carriage-return','\r'),('pair','\r\n'),('single-line','\u2028')]:
 now=datetime.now(UTC); name=uuid4().hex+'@example.invalid';pw=uuid4().hex+separator+uuid4().hex
 proof=rt.identity.begin_signup(name,now,'fixture')
 ids=rt.identity.verify_mailbox(proof.code,pw,'holder-key',now)
 for version,candidate,expected in [('exact',pw,200),('browser-value',pw.replace('\r','').replace('\n',''),200 if label=='single-line' else 401)]:
  c=Client(enforce_csrf_checks=True, HTTP_HOST='localhost:8000',**{'wsgi.multiprocess':False})
  fields=form(c,'/signin')
  reply=post(c,'/signin',{**fields,'email':name,'password':candidate})
  assert reply.status_code==expected and (SESSION in c.session)==(expected==200)
  if expected==200:
   ctx=rt.identity.authenticate_session(c.session[SESSION],now)
   assert ctx.principal_id==ids['principal_id']
  print(label,version,reply.status_code,flush=True)
