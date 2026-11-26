from pathlib import Path
import os,json,subprocess as sp,hashlib,sys
c=Path(__file__).resolve().parents[2]; early=c/'early'; a=json.loads((c/'admission.json').read_bytes())
w=c/'diagnostics/locked/checkout';os.chdir(w)
git=lambda *args:sp.check_output(['git',*args])
base,head=a['base'],a['head']
assert git('rev-parse','HEAD').decode().strip()==head
assert git('status','--porcelain','--untracked-files=normal')==b''
same=['frontend','.github','Makefile','tools','pyproject.toml','uv.lock','.node-version','.python-version','tests/harness','tests/test_pg_teardown.py','tests/conftest.py','tests/test_harness_config.py','docs/design','docs/research','docs/build/planning','engine/data','engine/semantics','engine/foundation/fund02','engine/foundation/fund04','engine/foundation/fund02_1','engine/foundation/fund01_2','engine/foundation/fund01_1','engine/foundation/amend01']
for path in same: assert git('rev-parse',base+':'+path)==git('rev-parse',head+':'+path)
out=lambda n:json.loads((early/f'{n:03}.txt').read_bytes())
g3=json.loads(Path('docs/design/G3_artifacts/P01_contract.json').read_bytes())
j1=json.loads(Path('docs/research/J1_artifacts/P01_contract.json').read_bytes())
assert [out(x) for x in [74,75,76,82]]==[g3['design_schema']['$defs']['AccountAction'],g3['design_schema']['$defs']['RecoveryRequest'],g3['proposed_limits'],j1['design_schema']['$defs']['MailboxVerification']]
sys.path.insert(0,str(w/'docs/build/planning/v09/admin01a-split'));import inputs,smaller_inputs as sm,registry_inputs as reg
eq=lambda x,y: json.dumps(x,ensure_ascii=False,separators=(',',':'))==json.dumps(y,ensure_ascii=False,separators=(',',':'))
assert eq(out(83),inputs.contribution_clauses('A1'))
for i,n in [(84,'requirements-owner.json'),(85,'requirements.json')]: assert eq(out(i),inputs.requirements('A1',n))
assert eq(out(86),reg.semantic_registration()['shapes']);assert eq(out(87),sm.account_shapes(sm.ACCOUNT_OPS))
schema,neg=out(9)
assert schema==reg.stages('E201-contracts')[-1]['$defs']['Problem']
assert neg==json.loads(Path('docs/design/engine-phase2/E201-journeys.json').read_bytes())['authorization_negative_cases']
for stage,view in zip(reg.stages('E201-openapi'),out(11),strict=True):
 rows=reg.operation_rows(stage)
 for key,port in view.items():assert all(rows[key]['operation'][k]==v for k,v in port.items())
for i in [77,78,81]:
 row=a['inventory'][i-1]; words=row['source'].split(); path=Path(words[1]);lo,hi=map(int,words[-1].split('-'))
 raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==words[3] and (early/row['file']).read_bytes()==b''.join(raw.splitlines(keepends=True)[lo-1:hi])
for i,path in [(79,'docs/design/engine-phase2/10_admin_api.md'),(80,'docs/design/engine-phase2/E201-corrections.md')]:
 data=Path(path).read_bytes();view=(early/f'{i:03}.txt').read_bytes()
 for section in view.split(b'\n## '):
  assert section.strip() in data
for i in [72,73]:
 v=(early/f'{i:03}.txt').read_text().splitlines()
 files=Path('engine/foundation/'+('amend01' if i==72 else 'fund04'))
 bodies=[p.read_text() for p in files.glob('*.py')]
 assert all(any(line in body for body in bodies) for line in v)
repo_contract='docs/tickets/115d_REPAIR01D__atomic-account-transitions-and-current-registration-reads.md'
assert (w/repo_contract).read_bytes().startswith((early/'005.txt').read_bytes())
tests=git('diff','--name-status',base,head,'--','tests').decode().splitlines()
assert len(tests)==3 and len([s for s in tests if s.startswith('M')])==1
print(json.dumps(dict(base=base,head=head,equal_tree_or_blob_id_for=same,tests=tests,original_views='G3, J1, E201, seven account projections, governance and linked source views checked',contract_prefix_equal=True,clean=True),indent=2))
