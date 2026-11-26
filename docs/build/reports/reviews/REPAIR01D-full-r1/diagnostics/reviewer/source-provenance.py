import os,json,sys,hashlib,re
from pathlib import Path
r=Path(os.environ['REVIEW_ROOT']);c=Path(os.environ['CONTROL']);sys.path.insert(0,str(Path.cwd()/'docs/build/planning/v09/admin01a-split'))
import registry_inputs as g,inputs as i,current_inputs as cur,smaller_inputs as small
a=json.loads((c/'admission.json').read_text());hashval=lambda b:hashlib.sha256(b).hexdigest()
sel=g.semantic_registration()
data=json.loads((i.PACKET/'normative.json').read_bytes())
keys=('arch_c01_4','e201_ops_2','e201_precondition_read','e201_authoring_create','e201_authoring_read','sem_c07_6')
own=('x-current-permission','x-effect-contract','x-kind-permissions','x-mandatory-handler-guards','x-browser-transport-contract')
derived={'009.txt':[data['roots'][1],data['roots'][4]],'011.txt':[{k:{f:v for f,v in g.operation_rows(api)[k]['operation'].items() if f in own} for k in keys} for api in g.stages('E201-openapi')],'107.txt':cur.authority()[0],'108.txt':cur.symbols('engine/foundation/amend01/installer.py','require_amended_installation'),'109.txt':(i.V09/'DEVIN_HANDOFF.md').read_text().split('### Resume changes',1)[1].split('### Measured context',1)[0],'110.txt':cur.authority()[1],'111.txt':cur.symbols('engine/foundation/fund04/evaluate.py','PolicySource UseRequest gate release_policy'),'123.txt':cur.select(small.H6,small.H6_HEADINGS),'128.txt':i.contribution_clauses('A1'),'129.txt':i.requirements('A1','requirements-owner.json'),'130.txt':i.requirements('A1','requirements.json'),'145.txt':small.account_shapes(small.ACCOUNT_OPS)}
for x in a['inventory']+a['aliases']:
 s=x['source'];name=x.get('file');b=(c/'early'/x.get('file',x.get('donor'))).read_bytes()
 if 'offset' in x:b=b[x['offset']:x['offset']+x['bytes']]
 if name in derived:value=derived[name]
 elif m:=re.fullmatch(r'view: registry_inputs.semantic_registration\(\)\[(.+)\]',s):value=sel[m[1]]
 elif m:=re.fullmatch(r'view: (docs/[^ ]+\.json)#(/.*)',s):
  value=json.loads(Path(m[1]).read_bytes())
  for k in m[2][1:].split('/'):value=value[k]
 elif m:=re.fullmatch(r'view: (docs/[^ ]+) sha256 ([a-f0-9]+) lines (\d+)-(\d+)',s):
  raw=Path(m[1]).read_bytes();assert hashval(raw)==m[2];value=b''.join(raw.splitlines(True)[int(m[3])-1:int(m[4])]).decode()
 elif m:=re.fullmatch(r'view: (docs/[^ ]+) :: (.+)',s):value=cur.select(Path(m[1]),m[2].split(' / '))
 elif m:=re.fullmatch(r'view: (tests/[^ ]+) :: (.+)',s):value=cur.symbols(m[1],m[2])
 elif name=='147.txt':
  value=''.join('| '+' | '.join(line.split('|')[k].strip() for k in (1,2,4,5))+' |\n' for line in Path('docs/tickets/DEFERRALS.md').read_text().splitlines() if line.startswith('| D-'))
 else:continue
 expected=value.encode() if isinstance(value,str) else i.encoded(value).encode()
 assert b==expected,(s,len(b),len(expected))
print('All derived raw original selectors, stage projections, scope/obligation views, authority sections, JSON pointers and aliases matched.')

