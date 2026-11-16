"""Offline normative design/oracle checks. Not a runtime/API/source implementation.
Usage: python3 -B -I D203-check.py --design-dir PATH --owner-dir PATH
Only exact files below are read; no traversal, DB, network or provider calls.
"""
import sys, pathlib, json, hashlib, argparse, ssl, socket, copy, re
sys.path.insert(0,'/tmp/enargeia-g2-validation-20261111/packages')
import jsonschema
from jsonschema import Draft202012Validator, RefResolver
socket.socket=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('network forbidden'))
p=argparse.ArgumentParser();p.add_argument('--design-dir',required=True);p.add_argument('--owner-dir',required=True);a=p.parse_args()
d=pathlib.Path(a.design_dir); o=pathlib.Path(a.owner_dir)
names=['C201-contracts.json','C202-contracts.json','D201-contracts.json','D202-contracts.json','E201-contracts.json']
store={}; owners={}
for n in names:
 v=json.loads((o/n).read_text());owners[n]=v;store[n]=v;store[v['$id']]=v;store[(o/n).as_uri()]=v
contract=json.loads((d/'D203-contracts.json').read_text());fixtures=json.loads((d/'D203-fixtures.json').read_text());store[contract['$id']]=contract;store['D203-contracts.json']=contract
# Rebase local references to absolute owner URNs in memory only; schema meaning unchanged.
def rebase(x,root):
 if isinstance(x,dict):
  for k,v in x.items():
   if k=='$ref' and isinstance(v,str):
    if v.startswith('#'):x[k]=root+v
    elif v.split('#')[0] in owners:x[k]=owners[v.split('#')[0]]['$id']+('#'+v.split('#',1)[1] if '#' in v else '')
   else:rebase(v,root)
 elif isinstance(x,list):
  for v in x:rebase(v,root)
for v in list(owners.values())+[contract]:rebase(v,v['$id'])
store['urn:enargeia:schema:F2:1.0.0']={'$defs':{k[3:]:v for k,v in owners['C201-contracts.json']['$defs'].items() if k.startswith('F2_')}}
store['urn:enargeia:schema:F3:1.0.0']={'$defs':{k[3:]:v for k,v in owners['C202-contracts.json']['$defs'].items() if k.startswith('F3_')}}
checks=[]
def assert_check(name,b):
 if not b:raise AssertionError(name)
 checks.append(name)
def validate(schema,instance):
 fn,frag=schema.split('#');root=contract if fn=='D203-contracts.json' else owners[fn]
 node=root
 for bit in frag.lstrip('/').split('/'):node=node[bit]
 resolver=RefResolver(base_uri=root['$id'],referrer=root,store=store,handlers={'http':lambda u:(_ for _ in ()).throw(RuntimeError(u)),'https':lambda u:(_ for _ in ()).throw(RuntimeError(u))})
 resolver.resolve_remote=lambda uri: (_ for _ in ()).throw(RuntimeError('unregistered local schema: '+uri))
 Draft202012Validator(node,resolver=resolver).validate(instance)
Draft202012Validator.check_schema(contract)
for i,x in enumerate(fixtures['schema_instances']):validate(x['schema'],x['instance']);checks.append('owner-schema-'+str(i))
predicates={x['id']:x for x in contract['x_predicates']}
def relation(x):
 # Normative D203 guard order, distinct from schema validation.
 state,reason,phys,hist='supported','source_reference_only',False,False
 if not x['policy_allowed']:state,reason='restricted','current_policy'
 elif not x['metadata_match']:state,reason='incompatible','metadata_version_mismatch'
 elif x['predicate'] not in predicates or (x['left_type'],x['right_type'])!=(predicates[x['predicate']]['subject_type'],predicates[x['predicate']]['target_type']):state,reason='incompatible','predicate_signature'
 elif not x['namespace_match'] or not x['epoch_compatible']:state,reason='incompatible','namespace_or_epoch'
 elif x['sentinel'] or x['key_left'] is None or x['key_right'] is None:state,reason='unresolved','sentinel_or_missing_reference'
 elif x['key_left']!=x['key_right']:state,reason='contradicted','key_disagreement'
 elif predicates[x['predicate']]['relation_semantics']=='candidate':state,reason='candidate','candidate_predicate_never_occupancy'
 elif x['independent_reference_label']=='contradicted':state,reason='contradicted','independent_contradiction'
 elif x['independent_reference_label']!='supported':state,reason='candidate','independent_reference_truth_missing'
 elif x['claim']=='physical_membership' and x['physical_label']!='supported':state,reason='unresolved','physical_truth_missing'
 elif x['claim']=='historical_membership' and x['temporal_label']!='supported':state,reason='unresolved','historical_truth_missing'
 elif x['claim']=='physical_membership' and predicates[x['predicate']]['value_kind']!='object':state,reason='incompatible','relation_scope'
 elif x['claim']=='historical_membership':reason,phys,hist='qualified_historical_reference',False,True
 elif x['claim']=='physical_membership':reason,phys='qualified_physical_reference',True
 return dict(state=state,reason=reason,identity_effect=False,physical_claim=phys,historical_claim=hist)
for x in fixtures['relation_cases']:
 validate('D203-contracts.json#/$defs/RelationCase',x['input']);actual=relation(x['input']);validate('D203-contracts.json#/$defs/RelationDecision',actual);assert_check(x['input']['id'],actual==x['expected'])
def admission(x):
 for k in ['current_authority','metadata_match','all_required_bindings_verified','key_contract_verified','reviewed','program_evaluated']:
  if not x[k]:return 'blocked:'+k
 return 'eligible_for_owner_activation'
for x in fixtures['profile_cases']:
 validate('D203-contracts.json#/$defs/ProfileAdmissionCase',x['input']);assert_check(x['input']['id'],admission(x['input'])==x['expected'])
# Complete owner-shaped population and correction checks are loaded below.
# Closed inherited ABI source link is a coarse source-record transport envelope.
link={'kind':'EntityLinkValue','target':{'kind':'source_record','id':'synthetic-context-C-A'},'target_type':'SourceRecordHandle','relation_scope':'snapshot_reference_only'}
validate('C202-contracts.json#/$defs/F3_EntityLinkValue',link);checks.append('source-record-link-owner-abi')
wrong=dict(link,target_type='NYCPLUTOContext')
try:validate('C202-contracts.json#/$defs/F3_EntityLinkValue',wrong)
except jsonschema.ValidationError:checks.append('closed-inherited-link-type-rejects-new-name')
else:raise AssertionError('invalid inherited enum accepted')
# Registry compatibility uses actual SQL closed lists; static only, not installation.
sql=(o/'D201-schema.sql').read_text()
allowed_kinds=set(re.search(r'value_kind text NOT NULL CHECK\(value_kind IN \(([^)]+)\)',sql).group(1).replace("'",'').split(','))
allowed_relations=set(re.search(r'relation_semantics text NOT NULL CHECK\(relation_semantics IN \(([^)]+)\)',sql).group(1).replace("'",'').split(','))
for p in contract['x_predicates']:
 assert_check('registry-kind-'+p['id'],p['value_kind'] in allowed_kinds and p['relation_semantics'] in allowed_relations)
for q in fixtures['query_requests']:assert_check('query-no-extra-ast-'+q['idempotency_key'],q['ast']['op'] in ['scan','traverse','filter','valid_time'])
for x in fixtures['overture_projection_cases']:
 try:validate('D203-contracts.json#/$defs/OvertureSelectedProjection',x['input']);valid=True
 except jsonschema.ValidationError:valid=False
 assert_check('overture-'+x['id'],valid==x['valid'])
b=fixtures['business_cases']
assert_check('two-brands-same-point-distinct',len({x['id'] for x in b['two_brand_listings_same_point']})==b['expected_distinct_listings'])
assert_check('same-brand-two-branches-distinct',len({x['id'] for x in b['two_brand_listings_same_point']+b['one_brand_two_branches']})==3)
def business_location(x):
 return {'administrative_link':bool(x['application_reference']),'fixed_service_location':False if x['activity']=='mobile' or x['premises_role']!='independently_supported_service_site' else None}
assert_check('mobile-premises-scope',business_location(b['mobile_permission'])=={'administrative_link':True,'fixed_service_location':False})
def extension(x):
 for k in contract['x_evaluation_templates']['extension_obligation']['required']:
  if not x[k]:return 'unpassed:'+k
 return 'eligible_for_extension_readout'
for x in fixtures['extension_cases']:assert_check(x['id'],extension(x['evidence'])==x['expected'])
# Validate exact existing route/operation membership against the pinned OpenAPI, not just analogous names.
openapi=json.loads((o/'E201-openapi.json').read_text())
for x in contract['x_api_admin_bindings']:
 route=x['route'];method=x['method'].lower()
 assert_check('api-'+x['operation_id'],route in openapi['paths'] and method in openapi['paths'][route] and openapi['paths'][route][method]['operationId']==x['operation_id'])
execution_ns={'__name__':'D203_execution'};exec(compile((d/'D203-execution-check.py').read_text(),'D203-execution-check.py','exec'),execution_ns)
journey=json.loads((d/'D203-execution-journey.json').read_text());checks.extend(execution_ns['r1_checks'](journey,validate,owners,o))
population_ns={'__name__':'D203_population'};exec(compile((d/'D203-population-check.py').read_text(),'D203-population-check.py','exec'),population_ns)
population_contract=json.loads((d/'D203-population-contract.json').read_text());population_fixtures=json.loads((d/'D203-population-fixtures.json').read_text());checks.extend(population_ns['run_checks'](population_contract,population_fixtures,validate))
# Exact synthetic scan profile refs and dependency vector resolve the producer profiles.
producer_profiles={x['instance']['artifact']['id']:{k:v for k,v in x['instance']['artifact'].items() if k!='schema_version'} for x in journey['artifacts'] if x['schema'].endswith('/SemanticMappingProfile')}
def query_profile_refs(x):
 if isinstance(x,dict):
  if x.get('kind')=='SemanticMappingProfile':yield x
  for v in x.values():yield from query_profile_refs(v)
 elif isinstance(x,list):
  for v in x:yield from query_profile_refs(v)
for name,request in population_contract['component_requests'].items():
 for ref in query_profile_refs(request):assert_check('integrated-profile-'+name,producer_profiles[ref['id']]==ref)
assert_check('integrated-profile-vector-complete',{json.dumps(x,sort_keys=True) for x in producer_profiles.values()}==set(population_fixtures['baseline']['expected_bindings']['dependency_bindings']['profiles']))
# Consumer-supported paths resolve the producer's exact accepted version and content hash.
accepted={(x['assertion_id'],x['version'],x['record_digest']):x for x in journey['accepted_assertions']+journey['correction']['accepted_assertions']}
for case in population_ns['expand_cases'](population_fixtures):
 if case['expected']['state']!='complete_in_declared_frame':continue
 for name in ['supported_paths','permission_paths']:
  actual=set()
  for fetch in case['components'][name]['fetches']:
   for row in fetch['page']['rows']:
    for edge in row['paths']:
     r=edge['assertion_ref'];a=accepted[(r['id'],r['version'],r['digest'])];q=a['proposal']
     assert_check('integrated-path-'+case['id']+'-'+row['row_id']+'-'+r['id'],q['subject']==edge['from'] and q['value']['value']['target']==edge['to'] and q['predicate']['id']==edge['predicate']['id'])
    actual.add((row['paths'][0]['from']['id'],row['paths'][1]['to']['id']))
  phase='after' if case['expected_bindings']['knowledge_vector'][0]['sequence']==11 else 'before'
  kind='business' if name=='permission_paths' else 'permit'
  assert_check('integrated-result-'+case['id']+'-'+name,actual=={tuple(x) for x in journey['correction']['expected_'+kind+'_pairs_'+phase]})
result={'status':'pass','layer':'offline owner-schema validation and invented execution/composition oracles; no engine/API/SQL/source execution','checks':len(checks),'check_names':checks,'historical_receipts':{'initial_264':'used FormatChecker, outside retained harness envelope','initial_271':'corrected harness, prior candidate before R1/R2 closure','intermediate_1028_and_1045':'authoring-stage R1 checks; diagnostic counts only'},'harness':'ssl preloaded; sockets denied; retained jsonschema4.17.3; no FormatChecker; explicit local URI store; missing schemas fail closed','inputs':{n:hashlib.sha256((o/n).read_bytes()).hexdigest() for n in names},'design_inputs':{n:hashlib.sha256((d/n).read_bytes()).hexdigest() for n in ['D203-contracts.json','D203-fixtures.json','D203-execution-journey.json','D203-execution-check.py','D203-population-contract.json','D203-population-fixtures.json','D203-population-check.py']},'remaining':['actual engine interpretation and database invariants','mounted API/admin parity and full stateful journey','actual source-produced profile and current permission','independent source/human truth and correction','runtime/performance/economics and adoption']}
print(json.dumps(result,indent=2))
