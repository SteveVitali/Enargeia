"""Inert template and pure data comparisons. No account operation or HTTP submission."""
from pathlib import Path
import sys,os,inspect,subprocess,json,hashlib,ast
from html.parser import HTMLParser
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
import django
django.setup()
from django.template import Engine, Context
from engine.admin.admin01a1 import accounts
from engine.foundation.fund02 import cjson
from engine.foundation.fund03 import passwords
class Fields(HTMLParser):
 def __init__(self):super().__init__();self.fields=[]
 def handle_starttag(self,tag,attrs):
  d=dict(attrs)
  if tag=='input' and d.get('id')=='account-password':self.fields.append(d)
base='ca356c24888b9083f2207c934fd5178151dcb18b'
root=Path.cwd();d=root.parent;template_path=Path('engine/admin/admin01a1/templates')
def sha(b):return hashlib.sha256(b).hexdigest()
mode=sys.argv[1]
assert root==Path(os.environ['PYTHONPATH'])==Path(accounts.__file__).resolve().parents[3]
for m in (accounts,passwords,cjson):
 print(m.__name__,Path(m.__file__).resolve(),sha(Path(m.__file__).read_bytes()))
if mode in ('pre','field-copy','final'):
 names=['account.html','password_entry_help.html']+([] if mode=='pre' else ['password_input.html'])
 templates={n:(subprocess.check_output(['git','show',base+':'+str(template_path/n)]).decode() if mode=='pre' else (template_path/n).read_text()) for n in names}
 if mode=='field-copy':
  name='password_input.html';src=templates[name];assert src.count('name="password_json"')==1
  templates[name]=src.replace('name="password_json"','name="{{ field_name }}"')
 eng=Engine(loaders=[('django.template.loaders.locmem.Loader',templates)])
 def render(escaped):
  s=eng.get_template('account.html').render(Context(dict(path='/signup',escaped_entry=escaped,max_escaped_length=1538,password_pattern=r'[\s\S]{15,128}',terms_text='fixture',csrf_token='fixture'),use_l10n=False))
  parsed=Fields();parsed.feed(s);assert len(parsed.fields)==1
  return parsed.fields[0]
 ordinary=render(False);assert ordinary['name']=='password' and ordinary['type']=='password' and ordinary['autocomplete']=='new-password'
 chosen=render(True);assert chosen['type']=='password'
 print('ordinary and mask neighbors passed; selected field name',chosen['name'])
 assert chosen['name']=='password_json','escaped route must render password_json'
 assert chosen['pattern']=='.{2,1538}' and chosen['autocomplete']=='off'
elif mode in ('decode-copy','decode-intact'):
 fn=accounts._decoded_password
 if mode=='decode-copy':
  src=inspect.getsource(fn);assert src.count('return value')==1;src=src.replace('return value',r'return value.replace("\r\n", "\n")')
  where=d/'decode-only.py';where.write_text(src)
  ns=dict(vars(accounts));exec(compile(src,str(where),'exec'),ns);fn=ns[fn.__name__]
 print('function source',fn.__code__.co_filename)
 original='fixture transport A\\n"🪷\r\nend'
 for s in [original.replace('\r\n','\r'),original.replace('\r\n','\n'),'🪷'*128,'x'*15]:
  assert fn(json.dumps(s))==s
 for v in ['[]','"incomplete','"\\ud800"',json.dumps('a'*129)]:
  try:fn(v)
  except accounts.PasswordEntryError:pass
  else:raise AssertionError('invalid input was accepted')
 print('neighbor CR, LF, literals, scalar bounds and invalid representations passed')
 assert fn(json.dumps(original))==original,'CRLF must remain two original code points'
else:raise ValueError(mode)
