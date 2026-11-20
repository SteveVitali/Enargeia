"""Original files, emitted bindings and unprivileged documentary comparison failures."""
import ast, contextlib, hashlib, io, json, re, subprocess, sys
from pathlib import Path
from collections import Counter
repo=Path.cwd().resolve()
c=Path(sys.argv[1]);a=json.loads((c/'admission.json').read_bytes())
sys.path.insert(0,str(repo/'docs/build/planning/v09/admin01a-split'))
import check_accounts,check_envelopes,inputs,registry_inputs as oracle,smaller_inputs
from engine.admin.admin01a1.catalog import catalog
from engine.admin.admin01a1.account_contract import account_operations
sha=lambda data:hashlib.sha256(data).hexdigest()
def file(path):
 p=Path(path).resolve()
 assert p.is_relative_to(repo) and not ('private' in p.relative_to(repo).parts or 'restricted_raw' in p.relative_to(repo).parts)
 return p.read_bytes()
index=json.loads(file('docs/build/planning/v09/effective-index.json'))
for row in index['files']:
 assert sha(file(row['path']))==row['original_sha256'],row['path']
print(len(index['files']),'original registered file digests match')
# Independent logical bodies through the existing primary-source utilities.
sem=oracle.semantic_registration()
def check_view(n,v):
 b=(c/'early'/f'{n:03}.txt').read_bytes()
 if isinstance(v,str): assert b.decode()==v
 else: assert oracle.raw(json.loads(b))==oracle.raw(v)
for n,v in [(130,inputs.contribution_clauses('A1')),(131,inputs.requirements('A1','requirements-owner.json')),(132,inputs.requirements('A1','requirements.json'))]:check_view(n,v)
for r in a['inventory'][132:146]:
 key=r['source'].split('()[')[-1][:-1];check_view(int(r['file'][:3]),sem[key])
rows=check_accounts.original('account-operations.json')['operations'][:7]
check_view(147,smaller_inputs.account_shapes([r['operation_id'] for r in rows]))
bindings=check_accounts.original('browser-permission-bindings.json')['operations'][18:25]
for row,wire in zip(rows,bindings,strict=True):
 k=row['operation_id'];op=account_operations()[k];assert (op.name,op.method,op.path,op.success_status,op.proof,op.current_checks,op.owner_required)==(k,row['method'].upper(),row['path'],row['success_status'],wire['permission_or_proof'],wire['current_checks'],row['owner_session_required'])
print('7 product account bindings agree with original source; generated requirement, semantic and account input views match')
owners=json.loads(file('docs/build/planning/v09/operation-owners.json'))
for stage,book,wire,contract in zip(oracle.STAGES,oracle.stages('E201-capabilities'),oracle.original_http_oracle(),oracle.stages('E201-contracts'),strict=True):
 cat=catalog(stage); rows=book['capabilities']; assert len(rows)==84 and len(cat.operation_ids)==478==len(owners)
 assert len(book['resource_registry'])==70 and len(book['inherited_manual_duties'])==28
 assert sum(len(r['operations']) for r in rows)==772
 assert oracle.raw(cat.manifest())==oracle.raw(book)
 assert oracle.raw(cat.http_metadata())==wire[0]
 for row in rows:
  for binding in row['operations']:
   key=binding['operation_id'];op=cat.operation(key)
   assert op.handler==owners[key] and op.permission==binding['permission']
   assert oracle.raw(op.binding())==oracle.raw(binding) and oracle.raw(op.http())==wire[1][key]
 for alias,target in book['operation_aliases'].items():assert cat.alias(alias) is cat.operation(target)
 assert oracle.raw(cat.study_enforcement())==oracle.raw(contract['x-study-enforcement'])
 assert oracle.raw(cat.kind_permissions())==oracle.raw(contract['x-authoring-kind-permissions'])
 assert cat.source_identities()==oracle.header()
 print(stage,'catalog, all descriptors/resources/memberships, operations, HTTP objects, study, kind and owner joins passed')
oracle.verify_adapter(catalog().bootstrap())
print('effective 7-definition reader and source-approved transport closure passed')
for checker,main in [(check_accounts,check_accounts.main),(check_envelopes,check_envelopes.run)]:
 records=[]
 def compare(label,fn):
  try: fn()
  except (KeyError,ValueError,IndexError) as e:records.append((label,type(e).__name__,str(e)));return label
  raise AssertionError(label)
 checker.reject=compare
 with contextlib.redirect_stdout(io.StringIO()):main()
 for row in records:print('DOC',*row,sep=' | ')
 print(checker.__name__,len(records),'comparison failures including additional assertions for the 23 HTTP substitutions')
# Source and existing closed behavior assertions are compared without reading commit subjects.
srcs=['docs/design','docs/research','docs/2_canonical_design_spec_v0.9.1.md','uv.lock','engine/data','engine/semantics','engine/foundation/fund02','engine/foundation/fund04']
for path in srcs: assert subprocess.run(['git','diff','--quiet',a['base'],a['head'],'--',path]).returncode==0,path
def func(body,name):
 text=body.decode().splitlines(True)
 n=next(x for x in ast.parse(body).body if getattr(x,'name',None)==name)
 start=min([n.lineno]+[w.lineno for w in n.decorator_list]);return ''.join(text[start-1:n.end_lineno])
for path,names in [('tests/engine/foundation/fund03/test_identity.py',['test_signup_cannot_be_pre_claimed_or_squatted']),('tests/engine/data/data00f0/test_repair01c_second_audit.py',['test_a_deep_invalid_ir_chain_completes_quickly'])]:
 base=subprocess.check_output(['git','show',a['base']+':'+path]);head=file(path)
 for name in names: assert func(base,name)==func(head,name);print('unchanged function',name)
