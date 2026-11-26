from pathlib import Path
import json, sys, hashlib, os
import django, engine
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
django.setup()
from engine.foundation.fund03 import passwords
from engine.foundation.fund03.identity import _public_result_supported,SafeFailure
from engine.admin.admin01a1.accounts import _declared_reference,_terms,safe_return
from engine.admin.admin01a1.routes import MODULES
from engine.admin.admin01a1.terms import FIXTURE_TERMS,TERMS_TEXT
from engine.admin.admin01a1.runtime import runtime
from django.template.loader import render_to_string
from html.parser import HTMLParser
root=Path(__file__).resolve().parent/'tree'
assert Path(engine.__file__).resolve()==root/'engine/__init__.py'
print('engine',engine.__file__)
for k,c in [('cr','\r'),('lf','\n'),('crlf','\r\n'),('tab','\t'),('ls','\u2028'),('ps','\u2029'),('nul','\x00'),('supplementary','🌷')]:
 v='local boundary'+c+'tail'
 assert passwords.validate_password(v)==v
 encoded=passwords.hash_password(v)
 assert passwords.verify_password(v,encoded)
 if c in ('\r','\n','\r\n'):assert not passwords.verify_password(v.replace(c,''),encoded)
 print('owner validates, hashes and verifies unchanged',k)
kind,origid,ver,dig=FIXTURE_TERMS
schema=json.loads((root/'docs/design/platform_v0_5/activation.schema.json').read_bytes())['$defs']
assert hashlib.sha256(TERMS_TEXT.encode()).hexdigest()==dig
r=runtime()
for id in (origid,'a','<'+'𝄞'*254+'&','line\r\n\0"<>','\u2028'):
 r.terms=(kind,id,id,dig)
 d=_declared_reference(r.terms);assert d
 assert _terms(json.dumps(d),r)==r.terms
 for k in schema['ArtifactRef']['properties']['kind']['enum']:
  if k==kind:continue
  try:_terms(json.dumps({**d,'kind':k}),r)
  except SafeFailure as e:assert e.status==403
  else:raise AssertionError('unmatched reference')
 for key,invalid in [('id',''),('id','\ud800'),('version','𝄞'*257),('digest','F'*64),('kind','x'),('id',4)]:
  try:_terms(json.dumps({**d,key:invalid}),r)
  except SafeFailure as e:assert e.status==400
  else:raise AssertionError('invalid reference')
for bad in [None,(),(kind,origid,ver),[kind,origid,ver,dig],(kind,'',ver,dig),(kind,'i','v','0'*64)]:
 r.terms=bad;assert _declared_reference(bad) is None
 try:_terms('null',r)
 except SafeFailure as e:assert e.status==503
 else:raise AssertionError('unavailable')
print('declarations, complete original kind enum, byte-bound disclosure and submitted neighbors agree')
for path in ['/workbench',*('/workbench/'+k for k in MODULES)]:assert safe_return(path)==path
for path in ['/signin','//elsewhere.invalid','https://elsewhere.invalid','/workbench/access?private=data','/workbench/logout','/workbench/registration']:assert safe_return(path)=='/workbench'
print('safe-return complete allowlist + non-destinations')
class ReadAttr(HTMLParser):
 def handle_starttag(self,tag,attr):
  if ('role','status') in attr:self.values=dict(attr)
for rid,allowed in [('req_Ω\n𝄞',True),('req_\x00x',False),('req_x\r',False),('req_\udfff',False),('req_'+'🟡'*252,True),('req_'+'🟡'*253,False)]:
 for n,ok in [(0,True),(10**sys.get_int_max_str_digits()-1,True),(10**sys.get_int_max_str_digits(),False),(True,False),(-1,False)]:
  assert _public_result_supported(rid,n)==(allowed and ok)
  if allowed and ok:
   html=render_to_string('account.html',{'done':True,'request_id':rid,'generation':n})
   p=ReadAttr();p.feed(html);assert p.values['data-request']==rid and p.values['data-generation']==str(n)
print('immutable data-only acknowledgement matrix + decimal/Django attribute boundaries')
