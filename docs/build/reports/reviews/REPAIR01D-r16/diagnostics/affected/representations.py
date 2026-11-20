import json, os, sys
from pathlib import Path
import django
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
django.setup()
from django.http import HttpResponse
from django.template.loader import render_to_string
from engine.admin.admin01a1 import accounts
from engine.admin.admin01a1.terms import FIXTURE_TERMS, TERMS_TEXT
from engine.foundation.fund03 import identity as ID, passwords
from engine.foundation.fund03.identity import SafeFailure
from hashlib import sha256
from types import SimpleNamespace
assert Path(ID.__file__).resolve().is_relative_to(Path.cwd())
schema=json.loads(Path('docs/design/platform_v0_5/activation.schema.json').read_text())['$defs']
assert schema['AccountResult']['properties']['generation']=={'type':'integer','minimum':0}
assert sha256(TERMS_TEXT.encode()).hexdigest()==FIXTURE_TERMS[-1]
samples=[]
cap=sys.get_int_max_str_digits()
for id_value, gen, expected in [
 ('req_plain',0,True),('req_\t\n&<"\'🦋',17,True),('req_'+'🌗'*252,10**(cap-1),True),
 ('req_\x00',2,False),('req_\r',3,False),('req_\udfff',19,False),('req_'+'a'*253,21,False),('req_',True,False),('req_normal',-1,False),('req_normal',10**cap,False)
]:
 supported=ID._public_result_supported(id_value,gen)
 assert supported==expected
 if expected:
  raw=HttpResponse(render_to_string('account.html',{'done':True,'request_id':id_value,'generation':gen})).content
  samples.append({'html':raw.decode(),'id':id_value,'generation':str(gen)})
Path(os.environ['TMPDIR'],'render.json').write_text(json.dumps(samples))
kind,i,v,digest=FIXTURE_TERMS; n=0
for k in schema['ArtifactRef']['properties']['kind']['enum']:
 r=dict(kind=k,id=i,version=v,digest=digest)
 assert accounts.valid_signup_reference(r)
 try: ret=accounts._terms(json.dumps(r),SimpleNamespace(terms=FIXTURE_TERMS)); status=202
 except SafeFailure as e: status=e.status
 assert status==(202 if k==kind else 403); n+=1
for key in (1,2):
 for item,good in [('🧭'*256,True),('x\r\ny\x00',True),('🧭'*257,False),('',False),('\udc00',False)]:
  ref=list(FIXTURE_TERMS);ref[key]=item; ref=tuple(ref);decl=accounts._declared_reference(ref)
  assert (decl is not None)==good
  if good: assert accounts._terms(json.dumps(decl),SimpleNamespace(terms=ref))==ref
for sep in ['\r','\n','\r\n','\u2028','\u2029','\x00','🌗','\t']:
 s='sample'+sep+'independent holder'; assert passwords.validate_password(s)==s
print('Owner domains: acknowledged IDs and counter limits checked, 3 render inputs including maximum decimal generation; complete %d reference-kind enum and declaration ID/version boundaries; 8 literal password separators accepted.'%n)
