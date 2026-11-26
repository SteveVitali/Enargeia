from pathlib import Path
import json,sys,ast,subprocess
p=Path.cwd();c=Path(__file__).resolve().parents[2]; e=c/'early'
sys.path.insert(0,str((p/'docs/build/planning/v09/admin01a-split').resolve()))
import inputs as inp, registry_inputs as reg, smaller_inputs as sm, check_accounts as ck
def txt(n):return (e/f'{n:03}.txt').read_text()
def js(n):return json.loads(txt(n))
def equal(n,value):
 assert json.dumps(js(n),ensure_ascii=False)==json.dumps(json.loads(json.dumps(value)),ensure_ascii=False),n
def read(path):return json.loads(Path(path).read_bytes())
A='docs/design/engine-phase2/'
equal(7,[read(A+'E201-contracts.json')['$defs']['Problem'],read(A+'E201-journeys.json')['authorization_negative_cases']])
stages=reg.stages('E201-openapi')
for i,stage in enumerate(stages):
 rows=reg.operation_rows(stage)
 expected=js(9)[i]
 for op,projections in expected.items():
  for k,v in projections.items():assert rows[op]['operation'][k]==v
assert set(js(9)[0])==set(js(9)[1])==set(js(9)[2]) and len(js(9)[0])==6
for n,doc,ptr in [(71,'docs/design/G3_artifacts/P01_contract.json','/design_schema/$defs/AccountAction'),(72,'docs/design/G3_artifacts/P01_contract.json','/design_schema/$defs/RecoveryRequest'),(73,'docs/design/G3_artifacts/P01_contract.json','/proposed_limits'),(79,'docs/research/J1_artifacts/P01_contract.json','/design_schema/$defs/MailboxVerification')]:
 x=read(doc)
 for key in ptr[1:].split('/'):x=x[key]
 equal(n,x)
for n,doc,i,j in [(74,'docs/design/G3_security-tenancy-accounts-and-access.md',76,84),(75,'docs/design/G3_security-tenancy-accounts-and-access.md',88,90),(78,'docs/design/platform_v0_5/browser-security.md',1,58)]:
 assert txt(n).strip()==''.join(Path(doc).read_text().splitlines(True)[i-1:j]).strip()
for n,doc in [(76,A+'10_admin_api.md'),(77,A+'E201-corrections.md')]:
 raw=Path(doc).read_text()
 for part in txt(n).strip().split('\n## '):assert part.strip() in raw,n
def members(doc,names):
 raw=Path(doc).read_text();lines=raw.splitlines(True)
 return [''.join(lines[min([node.lineno]+[x.lineno for x in node.decorator_list])-1:node.end_lineno]) for node in ast.parse(raw).body if getattr(node,'name','') in names]
for n,doc,names in [(69,'engine/foundation/amend01/installer.py',{'require_amended_installation'}),(70,'engine/foundation/fund04/evaluate.py',{'PolicySource','UseRequest','gate','release_policy'})]:
 assert ''.join(members(doc,names)).strip()==txt(n).strip(),n
equal(80,inp.contribution_clauses('A1'))
equal(81,inp.requirements('A1','requirements-owner.json'));equal(82,inp.requirements('A1','requirements.json'))
equal(83,reg.semantic_registration()['shapes']);equal(84,sm.account_shapes([x['operation_id'] for x in ck.original('account-operations.json')['operations'][:7]]))
print('18 inherited early projections independently matched original bytes, syntax-tree selections or regenerated ordered JSON. Six operation views at all three stages.')
expected=['browser rows']*4+['browser rows']*2+['browser rows']*2+['owner rows']*2+['VerifyMailboxRequest','AccountResult','ArtifactRef','RecoveryRequest','CompleteRecoveryRequest','source digests']+['documentary lifecycle']*5
seen=[]
def record(label,f):
 try:f()
 except (ValueError,KeyError,IndexError) as ex:
  seen.append((label,str(ex)));assert str(ex)==expected[len(seen)-1],(label,str(ex));return label
 raise RuntimeError('comparison unexpectedly passed: '+label)
ck.reject=record;ck.main();assert len(seen)==21
print('All 21 substitutions raised the expected comparison, including seven operation authorities, six wire/schema/pin changes and five lifecycle removals.')
