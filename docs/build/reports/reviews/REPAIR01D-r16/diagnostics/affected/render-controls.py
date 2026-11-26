import os,subprocess
from pathlib import Path
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
import django
django.setup()
from django.template import Context,Engine
from django.template.loader import render_to_string
from engine.admin.admin01a1.routes import MODULES
from engine.admin.admin01a1 import accounts
p=Path(__file__).parent/'variants';p.mkdir(exist_ok=True)
path='engine/admin/admin01a1/templates/account.html'
values=dict(path='/signup',title='Create your account',terms_text='Synthetic disclosure',password_pattern=r'[\s\S]{15,128}')
for name,raw in [('before',subprocess.check_output(['git','show','071489fbb8002f6e433c18f0195fb787ca8228c0:'+path],text=True)),('head',Path(path).read_text())]:
 (p/('signup-'+name+'.html')).write_text(Engine.get_default().from_string(raw).render(Context(values)))
(p/'workbench.html').write_text(render_to_string('workbench.html',dict(title='Knowledge',realm='fixture',scope='review',module='knowledge',catalog_stage='O208',catalog_version='review',modules=MODULES,csrf_token='fixture')))
print('Django',django.get_version(),'engine',accounts.__file__)
