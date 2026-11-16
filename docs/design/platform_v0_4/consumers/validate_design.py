"""Exact-path static design checks only. Not a JSON Schema/OpenAPI/SQL engine."""
from pathlib import Path
import json,hashlib,re
ROOT=Path(__file__).resolve().parent
CORE=ROOT.parent if (ROOT.parent/'core.schema.json').is_file() else Path('/tmp/enargeia-platform-contracts-20261112')
STORAGE=ROOT.parent/'storage' if (ROOT.parent/'storage/platform_overlay.sql').is_file() else Path('/tmp/enargeia-platform-storage-20261112')
checks=[]
def ck(name,ok): checks.append({'name':name,'pass':bool(ok)})
def read(n):return json.loads((ROOT/n).read_text())
s=read('evaluation.schema.json');defs=s['$defs'];core=json.loads((CORE/'core.schema.json').read_text());profiles=[json.loads((CORE/n).read_text()) for n in ['permit-profile.schema.json','licence-profile.schema.json']]
registry={x['$id']:x for x in [s,core]+profiles}
def walk(x,path):
 if isinstance(x,dict):
  if x.get('type')=='object':ck('closed '+path,x.get('additionalProperties') is False and set(x.get('required',[]))==set(x.get('properties',{})))
  if '$ref' in x:
   base,fragment=x['$ref'].split('#',1);target=registry.get(base or s['$id']);ok=target is not None
   try:
    for part in fragment.strip('/').split('/'):target=target[part.replace('~1','/').replace('~0','~')]
   except (KeyError,TypeError):ok=False
   ck('ref '+path,ok)
  for k,v in x.items():walk(v,path+'/'+k)
 elif isinstance(x,list):
  for i,v in enumerate(x):walk(v,path+'/'+str(i))
walk(s,'schema')
ops=json.loads((CORE/'operations.json').read_text());inter=read('interactions.json')['operations'];ck('all18 exact operations',len(inter)==18 and {o['operation_id'] for o in inter}=={o['operation_id'] for o in ops})
for x,y in zip(ops,inter):
 ck('exact wire '+x['operation_id'],all(y[k]==v for k,v in x.items()))
 if x['request_schema']:ck('request fields '+x['operation_id'],set(y['request_fields'])==set(core['$defs'][x['request_schema']]['required']))
auth=json.loads((CORE/'authority-joins.json').read_text())['joins'];ck('all authority joins',all(i['authority_join'].split('/')[-1] in auth for i in inter))
sc=read('scenario-matrix.json')['platform_applications'];ck('scenario operation closure',all(o in {x['operation_id'] for x in ops} for row in sc for o in row['operations']));ck('scenario all18 coverage',set(o for row in sc for o in row['operations'])=={x['operation_id'] for x in ops})
manual=read('operator-duties.json')['manual_duties'];ck('manual28 preserved',len(manual)==28 and [x['id'] for x in manual]==['M%02d'%i for i in range(1,29)])
leg=read('legacy-evaluation-preservation.json');ck('counterexample24 primary rows',len(leg['counterexample_original_primary_rows'])==24);ck('scenario48 originals',len(leg['original_scenarios'])==48);ck('originalX1toX5',set(['X1','X2','X3','X4','X5']).issubset({x['id'] for x in leg['original_protocols']}));ck('six decisions',len(leg['decision_stages'])==6)
for unit,pin in read('predecessor-bindings.json').items():ck('predecessor '+unit,hashlib.sha256((Path('/Users/stevenvitali/Enargeia')/pin['path']).read_bytes()).hexdigest()==pin['sha256'])
sql=(ROOT/'evaluation_overlay.sql').read_text();ck('no opaque JSON declaration',not re.search(r'\bbody\s+jsonb',sql));ck('scoped policy guard declarations',all(x in sql for x in ['legacy readout requires policy','not_adopted_descriptive_only','D-QUALITY','D-LAUNCH','D-SCALE','platform_readout_policy_guard','platform_reliance_policy_guard','IS DISTINCT FROM']))
# Foreign-key relation existence only, not parse/constraint enforcement.
all_sql=(Path('/Users/stevenvitali/Enargeia/docs/research/J1_artifacts/P01_schema.sql').read_text()+'\n'+(STORAGE/'platform_overlay.sql').read_text()+'\n'+sql)
known=set(re.findall(r'CREATE TABLE\s+([a-z0-9_.]+)',all_sql,re.I))
for rel in re.findall(r'REFERENCES\s+([a-z0-9_.]+)',sql,re.I):ck('FK relation '+rel,rel in known or rel.startswith('g2_contract.'))
report={'status':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':len(checks),'failed':[x for x in checks if not x['pass']],'checks_detail':checks,'scope':'Exact JSON parsing; closed object/declared local reference structure; operation/request/authority identity; scenario coverage; preserved count/exact file hash; SQL FK relation-name/guard text presence only. No schema standards engine, SQL parser/DDL/runtime, trigger/RLS/race, mounted UI, source, human, public or commercial validation.','not_run':['JSON Schema standards validation','OpenAPI validation','PostgreSQL parse/application/constraints/triggers/RLS/races','mounted consumers/accessibility/AT','source/human/public/commercial evidence'],'permissions_renewed':False}
(ROOT/'static-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='checks_detail'}))
