import hashlib, os, subprocess
from pathlib import Path
import django
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
django.setup()
from django.template import Context, Template
from engine.admin.admin01a1.accounts import form_data
from engine.admin.admin01a1.runtime import runtime
from django.test import RequestFactory
d=Path(__file__).resolve().parent
t=d/'tree'; rel='engine/admin/admin01a1/templates/account.html'
head=(t/rel).read_text()
old=subprocess.check_output(['git','show','52d1128498cb6748feb27ace747888e1ca0704fd:'+rel],cwd=t,text=True)
for label,v in [('head',head),('before',old),('narrow',head.replace('pattern="{{ password_pattern }}"','pattern="{{ password_pattern }}" maxlength="128"'))]:
 assert label!='narrow' or head!=v
 req=RequestFactory().get('/workbench/reauth'); req.session={}
 ctx=form_data(req,runtime())
 out=d/'render-controls'/label;out.mkdir(parents=True,exist_ok=True)
 (out/'form.html').write_text(Template(v).render(Context(ctx)))
 print(label,hashlib.sha256(v.encode()).hexdigest(),out)
