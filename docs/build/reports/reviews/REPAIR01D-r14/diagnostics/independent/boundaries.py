from pathlib import Path
import sys,os,subprocess as sp
import django
os.environ["DJANGO_SETTINGS_MODULE"]="engine.admin.admin01a1.settings"
django.setup()
from django.template import Context,Engine
from django.http import HttpResponse
from engine.foundation.fund03 import identity
from engine.admin.admin01a1.terms import TERMS_TEXT
assert Path(identity.__file__).resolve().is_relative_to(Path.cwd())
d=Path(sys.argv[1]);limit=sys.get_int_max_str_digits()
for revision,label in [('26bddcbc9f731087457c54de1e1451f6e0a708dc','base'),('HEAD','head')]:
 src=sp.check_output(['git','show',revision+':engine/admin/admin01a1/templates/account.html'],text=True)
 tmpl=Engine.get_default().from_string(src)
 for counter,fits in [(10**limit-1,True),(10**limit,False)]:
  assert identity._generation(counter)
  try:
   ctx=Context(dict(title='Account',path='/verify',done=True,message='Verified.',request_id='req_example',state='active',generation=counter))
   body=HttpResponse(tmpl.render(ctx)).content
  except ValueError as exc:
   assert not fits and 'integer string conversion' in str(exc)
   outcome='ValueError at decimal conversion'
  else:
   assert fits and ('data-generation="'+'9'*limit+'"').encode() in body
   outcome='exact'
  print(label,limit+int(not fits),'digits',outcome)
 # Real rendered text/CSS layout comparison only. No login or account request.
 ctx=Context(dict(title='Create your account',path='/signup',terms_text=TERMS_TEXT))
 html=tmpl.render(ctx)
 (d/('layout-'+label+'.html')).write_text(html)
