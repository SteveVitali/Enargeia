import ast, json, sys, hashlib, re
from pathlib import Path as P
d=P(__file__).resolve().parent; early=d.parents[1]/'early'
sys.path.insert(0,str(P('docs/build/planning/v09/admin01a-split').resolve()))
import inputs,smaller_inputs as s,registry_inputs as reg, check_accounts as ca
def view(i):return (early/f'{i:03}.txt').read_text()
def body(i):return json.loads(view(i))
def eq(i,val):
 assert json.dumps(val,ensure_ascii=False,separators=(',',':'))==view(i).strip(),i
def pinlines(i,p,first,last):
 raw=P(p).read_bytes();sha=hashlib.sha256(raw).hexdigest()
 assert sha in ad[i-1]['source']
 assert view(i).strip()==''.join(raw.decode().splitlines(True)[first-1:last]).strip()
ad=json.loads((early.parent/'admission.json').read_bytes())['inventory']
book=reg.read_adapter()
journey=json.loads(P('docs/design/engine-phase2/E201-journeys.json').read_bytes())
eq(9,[book['definitions']['Problem'],journey['authorization_negative_cases']])
a=body(11)
vals=[]
for stage, row in zip(reg.stages('E201-openapi'),a,strict=True):
 ops=reg.operation_rows(stage);vals.append({name:{k:ops[name]['operation'][k] for k in sub} for name,sub in row.items()})
eq(11,vals)
for idx,name,classes in [(72,'engine/foundation/amend01/installer.py',['require_amended_installation']),(73,'engine/foundation/fund04/evaluate.py',['PolicySource','UseRequest','gate','release_policy'])]:
 lines=P(name).read_text().splitlines(True);nodes={n.name:n for n in ast.parse(''.join(lines)).body if isinstance(n,(ast.ClassDef,ast.FunctionDef))}
 out=''
 for nm in classes:
  n=nodes[nm];start=min([n.lineno]+[x.lineno for x in n.decorator_list]);out+=''.join(lines[start-1:n.end_lineno])
 assert out.strip()==view(idx).strip(),idx
for i in (74,75,76,82):
 name,pointer=ad[i-1]['source'][6:].split('#')
 val=json.loads(P(name).read_bytes())
 for seg in pointer[1:].split('/'):val=val[seg]
 eq(i,val)
for i,lo,hi in [(77,76,84),(78,88,90),(81,1,58)]:pinlines(i,ad[i-1]['source'].split(' ')[1],lo,hi)
for i,name in [(79,'10_admin_api'),(80,'E201-corrections')]:
 src=P('docs/design/engine-phase2/'+name+'.md').read_text()
 for piece in re.split('(?m)(?=^## )',view(i)):
  assert piece.strip() in src,i
for i,val in [(83,inputs.contribution_clauses('A1')),(84,inputs.requirements('A1','requirements-owner.json')),(85,inputs.requirements('A1','requirements.json')),(86,reg.semantic_registration()['shapes']),(87,s.account_shapes(s.ACCOUNT_OPS))]:eq(i,val)
print('18 inherited source views independently reproduced from current original selectors, values and source text.')
expected=['browser rows']*5+['browser rows']+['wire envelopes']*2+['owner rows']+['VerifyMailboxRequest','AccountResult','ArtifactRef','RecoveryRequest','CompleteRecoveryRequest','source digests']
# The documentary program varies a different original member for each named case.
expected_by_label={'same-path form rule':'browser rows','recover action':'browser rows','HTML sign in':'browser rows','GET class':'browser rows','neutral GET':'browser rows','proof':'browser rows','transport':'browser rows','logout method':'wire envelopes','reauth owner':'owner rows','signup status':'owner rows','verify request':'VerifyMailboxRequest','closed response':'AccountResult','privacy term':'ArtifactRef','purpose':'RecoveryRequest','reset password':'CompleteRecoveryRequest','source proof':'source digests'}
seen=[]
def observe(label,call):
 try:call()
 except ValueError as e:
  assert str(e)==expected_by_label.get(label,'documentary lifecycle'),(label,str(e))
  seen.append(label)
 else:raise AssertionError(label)
ca.reject=observe
ca.main();assert len(set(seen))==21
print('21 specific mismatches verified at the intended documentary comparisons.')
