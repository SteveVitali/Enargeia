"""Forty-four independent single-field documentary control pairs checked at the comparison that owns each value."""
from pathlib import Path
import sys,copy,json
sys.path.insert(0,str(Path.cwd()/'docs/build/planning/v09/admin01a-split'))
import registry_inputs as orig
from engine.admin.admin01a1.catalog import catalog
def at(node,path):
 for k in path:node=node[k]
 return node
def raw(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def check(name,actual,original,path):
 def compare(candidate):
  if raw(actual)!=raw(candidate):raise ValueError(name)
 compare(original)
 mutant=copy.deepcopy(original);old=at(mutant,path);parent=at(mutant,path[:-1])
 if isinstance(old,str):parent[path[-1]]=old+' (substitution)'
 elif isinstance(old,list):parent[path[-1]]=list(reversed(old)) if len(old)>1 and old!=list(reversed(old)) else ['different']
 elif isinstance(old,dict):parent[path[-1]]={**old,'fixture-substitution':'changed'}
 elif old is None:parent[path[-1]]='unexpected'
 else:raise TypeError(type(old))
 assert raw(old)!=raw(at(mutant,path))
 try:compare(mutant)
 except ValueError as e:assert str(e)==name
 else:raise AssertionError(name)
 print(name,'=> exact original projection mismatch','/'.join(map(str,path)))
n=0
for i,stage in enumerate(orig.STAGES):
 c=catalog(stage);book=orig.stages('E201-capabilities')[i];schema=orig.stages('E201-contracts')[i];http=orig.original_http_oracle()[i][1]
 for group,path in [('descriptor route',['capabilities',0,'ui_route']),('ordered membership',['capabilities',0,'operation_ids']),('resource renderer',['resource_registry',0,'renderers']),('resource family',['resource_registry',0,'resource_families']),('manual duty landing',['inherited_manual_duties',0,'landing']),('alias target',['operation_aliases',next(iter(book['operation_aliases']))]),('study binding',['study_protocol_binding'])]:
  check(stage+' '+group,c.manifest(),book,path);n+=1
 for op,path in [('e201_ops_2',['method']),('e201_precondition_read',['path']),('e201_ops_2',['operation','x-effect-contract','current_checks']),('e201_authoring_read',['operation','x-kind-permissions','KnowledgeDefinition']),('e201_authoring_create',['operation','x-current-permission']),('sem_c07_4',['operation','x-mandatory-handler-guards']),('e201_result_part_bytes',['operation','responses','200','content'])]:
  check(stage+' '+op+' '+str(path),c.operation(op).http(),json.loads(http[op]),path);n+=1
for i,stage in enumerate(orig.STAGES[1:],1):
 c=catalog(stage);book=orig.stages('E201-capabilities')[i]
 check(stage+' milestone protocol',c.manifest(),book,['milestone_protocol_binding']);n+=1
assert n==44
print('44 independent field substitutions, 44 exact intact neighbors')

