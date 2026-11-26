import sys,hashlib,json,re,subprocess
from pathlib import Path
c,d=map(Path,sys.argv[1:3]); root=Path.cwd()
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip();a=json.loads((c/'admission.json').read_bytes());assert head==a['head']
sys.path.insert(0,str(root/'docs/build/planning/v09/admin01a-split'))
import registry_inputs as ri, smaller_inputs as sm, inputs as ip, check_accounts as ch
b=lambda i:(c/'early'/f'{i:03}.txt').read_bytes()
j=lambda i:json.loads(b(i))
def equal(i,obj):
 assert ri.raw(j(i))==ri.raw(json.loads(json.dumps(obj,ensure_ascii=False))),i
def mdparts(i,path):
 raw=Path(path).read_bytes()
 for part in re.split(rb'(?=\n## )',b(i)):
  assert part.strip() in raw, i
sha=lambda data:hashlib.sha256(data).hexdigest()
ri.check if hasattr(ri,'check') else None
problem=ri.stages('E201-contracts')[-1]['$defs']['Problem']
journey=json.loads(Path('docs/design/engine-phase2/E201-journeys.json').read_bytes())
equal(9,[problem,journey['authorization_negative_cases']])
for stage,view in zip(ri.stages('E201-openapi'),j(11),strict=True):
 rows=ri.operation_rows(stage)
 for op,selected in view.items():
  original=rows[op]['operation']
  assert selected=={k:original[k] for k in ('x-current-permission','x-browser-transport-contract','x-effect-contract','x-kind-permissions','x-mandatory-handler-guards') if k in original}
assert b(72).strip() in Path('engine/foundation/amend01/installer.py').read_bytes()
for part in re.split(rb'(?m)(?=^@dataclass|^def gate\(|^def release_policy\()',b(73)):
 assert part.strip() in Path('engine/foundation/fund04/evaluate.py').read_bytes()
for i in (74,75,76,82):
 loc=a['inventory'][i-1]['source'].removeprefix('view: ');path,ptr=loc.split('#')
 v=json.loads(Path(path).read_bytes())
 for key in ptr.split('/')[1:]:v=v[key]
 equal(i,v)
for i in (77,78,81):
 name=a['inventory'][i-1]['source']
 path,h,lo,hi=re.fullmatch(r'view: (.+) sha256 ([a-f0-9]+) lines (\d+)-(\d+)',name).groups()
 raw=Path(path).read_bytes();assert sha(raw)==h;assert b(i).strip()==b''.join(raw.splitlines(True)[int(lo)-1:int(hi)]).strip()
mdparts(79,'docs/design/engine-phase2/10_admin_api.md');mdparts(80,'docs/design/engine-phase2/E201-corrections.md')
equal(83,ip.contribution_clauses('A1'))
equal(84,ip.requirements('A1','requirements-owner.json'))
equal(85,ip.requirements('A1','requirements.json'))
equal(86,ri.semantic_registration()['shapes'])
ops=[r['operation_id'] for r in ch.original('account-operations.json')['operations'][:7]]
equal(87,sm.account_shapes(ops));ch.verify(j(87),sm.account_clauses())
rows=[]
for line in Path('docs/tickets/DEFERRALS.md').read_text().splitlines():
 if line.startswith('| D-'):
  cols=line.split('|');assert len(cols)==9; rows.append('| '+' | '.join(x.strip() for x in cols[1:6])+' |')
assert ('\n'.join(rows)+'\n').encode()==b(91)
for r in a['inventory']:assert sha((c/'early'/r['file']).read_bytes())==r['sha256']
assert subprocess.check_output(['git','diff','--name-only',a['base'],a['head'],'--','engine','frontend','tests','tools','.github','Makefile','uv.lock','pyproject.toml','.node-version','.python-version','docs/design','docs/research','docs/2_canonical_design_spec_v0.9.1.md','docs/build/planning/v09'],text=True).splitlines()==a['changed_code']
assert subprocess.check_output(['git','diff','--name-status',a['base'],head,'--','tests'],text=True).strip()=='A\ttests/engine/admin/admin01a1/test_account_disclosure.py'
assert not subprocess.check_output(['git','status','--porcelain','--untracked-files=normal'])
assert not (root/'frontend/dist').is_symlink() and not (root/'frontend/dist/workbench.css').is_symlink()
assert not subprocess.check_output(['git','ls-files','-m'])
print('All 100 inventories rehashed. Derived views 009,011,072–087 and 091 compared to originals. Original tests unchanged; one addition. Canonical design, evidence sources, DB, CI, harness, dependencies and frontend input trees pass correction-range equality. Detached checkout clean after build, real local output directory.')
print('bundle SHA256',sha(Path('frontend/dist/workbench.js').read_bytes()),'CSS',sha(Path('frontend/dist/workbench.css').read_bytes()))
