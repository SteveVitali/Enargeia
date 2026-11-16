#!/usr/bin/env python3
"""Offline bounded O208 schema/owner-composition and synthetic relation oracle. Not engine implementation."""
import argparse,copy,datetime,hashlib,json,sys,ssl,socket
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--design-dir',required=True);p.add_argument('--owner-dir',required=True);p.add_argument('--packages',required=True);p.add_argument('--output',required=True);a=p.parse_args()
sys.path.insert(0,a.packages)
from jsonschema import Draft202012Validator,RefResolver
class DeniedSocket:
 def __init__(self,*a,**kw):raise RuntimeError('offline checker network denied')
socket.socket=DeniedSocket;socket.create_connection=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('offline checker network denied'))
D=Path(a.design_dir);B=Path(a.owner_dir);P='docs/design/engine-phase2/'
def read(p):return json.loads(p.read_text())
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dg(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def at(x,p):
 for k in p.strip('/').split('/')if p else []:x=x[int(k)]if isinstance(x,list)else x[k.replace('~1','/').replace('~0','~')]
 return x
checks=[]
def ck(n,x,detail=''):checks.append({'id':n,'pass':bool(x),'detail':detail})
f=read(D/'O208-fixtures.json');ov=read(D/'O208-owner-overlay.json');sch=read(D/'O208-contracts.json');imports={}
for x in f['imports']:
 path=B/x['path'];ck('import-'+x['name'],h(path)==x['sha256']);imports[x['name']]=at(read(path),x['selector'])
ck('predecessor-pin',h(B/ov['predecessor']['path'])==ov['predecessor']['sha256'])
for x in ov['immutable_inputs']:ck('owner-pin-'+x['path'],h(B/x['path'])==x['sha256'])
effective={}
def apply(ch,label):
 file=ch['file'];effective.setdefault(file,read(B/file));body=effective[file]
 if 'baseline_sha256'in ch:ck(label+'-base-'+file,h(B/file)==ch['baseline_sha256'])
 bits=ch['selector'].strip('/').split('/');parent=at(body,'/'+'/'.join(bits[:-1]))if len(bits)>1 else body;k=bits[-1].replace('~1','/').replace('~0','~')
 exists=int(k)<len(parent)if isinstance(parent,list)else k in parent;old=parent[int(k)]if isinstance(parent,list)else parent.get(k)
 ck(label+'-exact-old-'+ch['selector'],exists==ch['old_exists'] and (not exists or old==ch['old_value']))
 if isinstance(parent,list):parent[int(k)]=copy.deepcopy(ch['new_value'])
 else:parent[k]=copy.deepcopy(ch['new_value'])
for ch in imports['prior_overlay']['changes']:apply(ch,'O207')
prior=copy.deepcopy(effective)
for ch in ov['changes']:apply(ch,'O208')
# Schema registration retains exact immutable owner inputs and documentary aliases; no filesystem/network fallback.
store={};owners={}
for x in imports['schema_inputs']['inputs']:
 ck('schema-pin-'+x['owner'],h(B/x['path'])==x['sha256']);s=copy.deepcopy(effective.get(x['path'],at(read(B/x['path']),x['selector'])));s.setdefault('$id',x['base']);owners[x['owner']]=s
 for alias in x['aliases']+[s['$id']]:store[alias]=s
owners['O207']=effective[P+'O207-contracts.json'];owners['O208']=sch
for name in ['O207','O208']:store[owners[name]['$id']]=owners[name]
for name,s in owners.items():
 def normalize(x):
  if isinstance(x,dict):
   if '$ref'in x:
    rr=x['$ref']
    if rr.startswith('#'):x['$ref']=s['$id']+rr
    elif not rr.startswith('urn:')and '#'in rr:
     head,tail=rr.split('#',1)
     if head in store:x['$ref']=store[head]['$id']+'#'+tail
   for v in x.values():normalize(v)
  elif isinstance(x,list):
   for v in x:normalize(v)
 normalize(s)
def deny(uri):raise RuntimeError('unregistered schema '+uri)
resolver=RefResolver('',{},store=store,handlers={'http':deny,'https':deny,'file':deny,'urn':deny})
def errs(owner,kind,body):return list(Draft202012Validator({'$ref':owners[owner]['$id']+'#/$defs/'+kind},resolver=resolver).iter_errors(body))
def shape(name,owner,kind,body,want=True):
 ee=errs(owner,kind,body);ck(name,(not ee)==want,'; '.join(e.message[:240]+' @ '+str(list(e.path))for e in ee[:3]));return not ee
for name in ['O208','O207']:
 try:Draft202012Validator.check_schema(owners[name]);ck('metaschema-'+name,True)
 except Exception as e:ck('metaschema-'+name,False,str(e))
shape('positive-pending-protocol','O207','MilestoneProtocolV1',f['protocol']);shape('positive-pending-readout','O207','MilestoneReadoutV1',f['readout'])
business=f['business_study']
for body,kind in [('frame','FrameDraft'),('split','EvaluationSplitPolicy'),('opportunities','EvaluationOpportunityManifest'),('rubric','EvaluationRubric'),('metric_policy','EvaluationMetricPolicy'),('protocol','StudyProtocolV1'),('charter','EvaluationCharter'),('run','EvaluationRunRequest'),('readout','StudyReadout')]:shape('business-owner-'+body,'E201',kind,business[body])
for body,kind in [('task_policy','TaskPolicyVersion'),('binding','EvaluationBinding')]:shape('business-owner-'+body,'C202',kind,business[body])
for x in f['labels']:shape('label-'+x['ref']['id'],'E201','LabelDecision',x['body']);ck('label-hash-'+x['ref']['id'],x['ref']['digest']==dg(x['body']))
# Exact changed study chain. Unchanged upstream C202 program is imported, never reconstructed.
for body,rf in [('frame','frame_ref'),('split','split_ref'),('opportunities','opportunities_ref'),('rubric','rubric_ref'),('metric_policy','metric_ref'),('protocol','protocol_ref'),('charter','charter_ref'),('run','run_ref'),('readout','readout_ref')]:ck('study-hash-'+body,business[rf]['digest']==dg(business[body]))
def artdigest(x):
 xx=copy.deepcopy(x);xx['artifact'].pop('digest',None);return dg(xx)
for body in ['task_policy','binding']:ck('native-c202-digest-'+body,business[body]['artifact']['digest']==artdigest(business[body]))
for x in ['charter','run']:ck('business-stored-role-'+x,business[x]['milestone_role']=='business' and business[x]['milestone_protocol_ref']==f['protocol_ref'])
ck('business-task-role',business['task_policy']['task_kind']==business['binding']['eligible_scope']['task_kind']==business['charter']['task_kind']=='milestone_business_relationship')
ck('business-run-charter',business['run']['charter_ref']==business['charter_ref'])
ck('business-study-readout',business['readout']['protocol']==business['protocol']and business['readout']['study_protocol_ref']==business['protocol_ref']and business['readout']['charter_ref']==business['charter_ref']and business['readout']['run_ref']==business['run_ref'])
ck('business-binding-charter',business['binding']['charter_ref']['digest']==business['charter_ref']['digest'])
ck('business-binding-readout',business['readout']['c202_evaluation_binding_ref']['digest']==business['binding']['artifact']['digest']==f['readout']['business_readout']['evaluation_binding_ref']['digest'])
ck('business-not-identity-role',f['readout']['business_readout']['evaluation_binding_ref']!=f['readout']['resolution_evaluation_binding_ref'])
# Every inherited guard route/capability cell survives; only the new business conjunct is appended.
api=effective[P+'E201-openapi.json'];caps=effective[P+'E201-capabilities.json'];routes={v['operationId']:v for methods in api['paths'].values()for v in methods.values()if isinstance(v,dict)and 'operationId'in v};base_routes={v['operationId']:v for methods in prior[P+'E201-openapi.json']['paths'].values()for v in methods.values()if isinstance(v,dict)and 'operationId'in v};ops={x['operation_id']:x for c in caps['capabilities']for x in c['operations']}
ck('route-set-preserved',routes.keys()==base_routes.keys())
for op,r in base_routes.items():
 old=r.get('x-mandatory-handler-guards',[])
 if old:ck('inherited-route-guards-'+op,set(old)<=set(routes[op].get('x-mandatory-handler-guards',[])))
for g in ov['handler_guards']:
 for op in g['operations']:ck('business-route-capability-'+op,g['id']in routes[op].get('x-mandatory-handler-guards',[])and g['id']in ops[op].get('milestone_guards',[]))
ck('SP-LOCK-preserved',effective[P+'E201-contracts.json']['x-study-enforcement']==prior[P+'E201-contracts.json']['x-study-enforcement'])
ck('readout-not-client-authorable',all(x['properties']['kind']['const']!='MilestoneReadoutV1'for x in owners['E201']['$defs']['AuthoringArtifactInput']['oneOf']))
# Bounded trusted-fixture refusal oracle: resolves exact labels, study, current dependency state.
# It does not implement owner source/runtime/permission/evaluation methods or certify a complete empirical graph.
required=['full_J01','ER06_draft','ER07_resolution','controlled_reversal','applicable_gates','business_extension_disposition','actual_business_relationship']
def reasons(ff):
 rr=ff['readout'];pp=ff['protocol'];out=[]
 if errs('O207','MilestoneReadoutV1',rr)or errs('O207','MilestoneProtocolV1',pp):out.append('closed_required_schema')
 if 'business_readout'not in rr or 'business_protocol'not in pp:return out+['missing_business_proof']
 bb=rr['business_readout'];bp=pp['business_protocol'];ds=[x['duty']for x in rr['duties']]
 if sorted(ds)!=sorted(required):out.append('seven_unique_duties_required')
 if rr['protocol']!=pp or rr['protocol_ref']['digest']!=dg(pp)or bb['protocol_digest']!=dg(bp):out.append('stale_protocol')
 if rr['current_dependency_refs']!=f['readout']['current_dependency_refs']or pp['current_dependency_refs']!=rr['current_dependency_refs']:out.append('stale_current_dependencies')
 if bb['study_readout_ref']!=business['readout_ref']or bb['evaluation_binding_ref']!=business['binding_ref']:out.append('wrong_business_role_chain')
 if bb['evaluation_binding_ref']==rr['resolution_evaluation_binding_ref']:out.append('association_as_identity')
 obs=bb['observations'];frame=[x['opportunity_id']for x in business['opportunities']['opportunities']]
 if sorted(x['opportunity_id']for x in obs)!=sorted(frame):out.append('relation_denominator_mismatch')
 lm={x['ref']['id']:x for x in ff['labels']};truth=[]
 for x in obs:
  ll=lm.get(x['label_ref']['id'])
  if ll is None or x['label_ref']!=ll['ref']or ll['ref']['digest']!=dg(ll['body']):out.append('unresolved_label');continue
  if ll['body']['rubric_ref']!=bp['rubric_ref']:out.append('wrong_truth_scope')
  opp=next((v for v in business['opportunities']['opportunities']if v['opportunity_id']==x['opportunity_id']),None)
  if not opp or ll['body']['opportunity_ref']['id']!=x['opportunity_id']or ll['body']['opportunity_ref']['digest']!=dg(opp):out.append('wrong_label_opportunity')
  stored=next((v for v in f['labels']if v['ref']['id']==ll['ref']['id']),None)
  if not stored or stored['ref']!=ll['ref']:out.append('stale_truth_dependency')
  truth.append(ll['body']['original_truth_verdict'])
  if ll['body']['truth_basis']=='model_proxy':out.append('model_is_not_independent_truth')
 if not {'supported','contradicted','uncertain'}<=set(truth):out.append('missing_truth_strata')
 q=bb['query_increment'];c=bb['correction'];u=bb['api_admin']
 if any(not v for v in q.values()):out.append('query_increment_ablation_unproved')
 if any(not v for v in c.values()):out.append('actual_supported_correction_unproved')
 if any(not v for v in u.values()):out.append('api_admin_unproved')
 if not bb['cost_readout_ref']:out.append('all_attempt_cost_unproved')
 # Authoritative imported provenance is fixed by exact fixture hashes, never a mutable client flag.
 if imports['business_execution']['policy_authority']['real_sources_allowed']is not True or business['binding']['evidence_class']=='design_expected_unexecuted':out.append('synthetic_not_actual')
 if business['readout']['current_eligibility']!='eligible_scoped'or not business['readout']['locked']:out.append('business_study_not_eligible_locked')
 if any(x['state']!='satisfied_scoped'for x in rr['duties']):out.append('unpassed_inherited_or_business_duty')
 if rr['current_validity']!='eligible_scoped':out.append('current_scope_not_eligible')
 return sorted(set(out))
ck('formal-complete-conjunction',ov['complete_claim_predicate']['operator']=='all'and ov['complete_claim_predicate']['required_unique_duties']==required)
ck('formal-business-proof-dimensions',set(x['id']for x in ov['complete_claim_predicate']['business_requirements'])=={'B-SCOPE','B-TRUTH','B-QUERY','B-CORRECTION','B-ADMIN','B-COST','B-CURRENT'})
base_reasons=reasons(f);ck('pending-readout-no-actual-pass',bool(base_reasons)and 'actual_supported_correction_unproved'in base_reasons and 'synthetic_not_actual'in base_reasons)
mutations={
 'missing_business_protocol':('missing_business_proof',lambda x:x['protocol'].pop('business_protocol')),
 'missing_business_readout':('missing_business_proof',lambda x:x['readout'].pop('business_readout')),
 'duplicate_business_duty':('seven_unique_duties_required',lambda x:x['readout']['duties'].append(copy.deepcopy(x['readout']['duties'][-1]))),
 'missing_business_duty':('seven_unique_duties_required',lambda x:x['readout']['duties'].pop()),
 'stale_protocol_digest':('stale_protocol',lambda x:x['readout']['business_readout'].__setitem__('protocol_digest','0'*64)),
 'stale_label_digest':('unresolved_label',lambda x:x['labels'][0]['body'].__setitem__('active_seconds',999)),
 'omit_missed_positive':('relation_denominator_mismatch',lambda x:x['readout']['business_readout'].__setitem__('observations',[y for y in x['readout']['business_readout']['observations']if y['retrieval']!='missed'])),
 'association_as_identity':('association_as_identity',lambda x:x['readout']['business_readout'].__setitem__('evaluation_binding_ref',x['readout']['resolution_evaluation_binding_ref'])),
 'swapped_label_opportunity':('wrong_label_opportunity',lambda x:x['readout']['business_readout']['observations'][0].__setitem__('label_ref',x['labels'][1]['ref'])),
 'stale_current_dependencies':('stale_current_dependencies',lambda x:x['readout']['current_dependency_refs'][0].__setitem__('version','stale'))}
for name,(expected,mut)in mutations.items():
 ff=copy.deepcopy(f);mut(ff);ck('adverse-'+name,expected in reasons(ff),expected)
ff=copy.deepcopy(f);ff['labels'][0]['body']['truth_basis']='model_proxy';ff['labels'][0]['ref']['digest']=dg(ff['labels'][0]['body']);ff['readout']['business_readout']['observations'][0]['label_ref']=copy.deepcopy(ff['labels'][0]['ref']);ck('adverse-model-truth-rehashed','model_is_not_independent_truth'in reasons(ff))
ff=copy.deepcopy(f)
for x in ff['readout']['duties']:x['state']='satisfied_scoped'
ff['readout']['current_validity']='eligible_scoped';ff['readout']['business_readout']['shortfall']['state']='none'
shape('adverse-client-success-with-empty-proof','O207','MilestoneReadoutV1',ff['readout'],False)
for why in ['query_increment_ablation_unproved','actual_supported_correction_unproved','api_admin_unproved','all_attempt_cost_unproved','synthetic_not_actual','business_study_not_eligible_locked']:ck('client-pass-cannot-bypass-'+why,why in reasons(ff))
legacy=imports['prior_milestone']['wire_journey'];legacy_ro=next(x['body']['milestone_readout']for x in legacy if x['id']=='readout');shape('adverse-legacy-readout-current-schema','O207','MilestoneReadoutV1',legacy_ro,False)
# Actual graph-shaped positive design oracle, independent of pending aggregate pass metadata.
j=imports['business_execution'];population=imports['business_population'];contract=imports['business_population_contract']
for i,x in enumerate(j['accepted_assertions']):shape('import-accepted-assertion-'+str(i),'D201','AcceptedAssertionEnvelope',x)
q=population['components']['permission_paths'];shape('import-business-query','D201','QueryRequest',q['request']);shape('import-business-result','D201','EngineResultManifest',q['manifest'])
for i,fetch in enumerate(q['fetches']):shape('import-business-page-'+str(i),'E201','QueryResultPage',fetch['page'])
def relation_pairs(records,ablate=None):
 edges=[]
 for a in records:
  pp=a['proposal'];pred=pp['predicate']['id'];vv=pp['value']['value']
  if ablate==pred:continue
  if pred not in ['nyc:permission_references_footprint','nyc:footprint_represented_by_context']:continue
  if vv.get('target_type')!='SourceRecordHandle'or vv.get('relation_scope')!='snapshot_reference_only':raise ValueError('association_scope_or_identity_substitution')
  if not pp['support']or not pp['approved_join_ref']:raise ValueError('unsupported_source_link')
  edges.append((pp['subject']['id'],pred,vv['target']['id']))
 return sorted({(a,c)for a,p,b in edges for bb,pp,c in edges if p=='nyc:permission_references_footprint'and pp=='nyc:footprint_represented_by_context'and b==bb})
before=relation_pairs(j['accepted_assertions']);after_map={x['assertion_id']:x for x in j['accepted_assertions']};after_map.update({x['assertion_id']:x for x in j['correction']['accepted_assertions']});after=relation_pairs(list(after_map.values()))
ck('positive-business-full-query-composition',before==[('LIC-1','C-A')]);ck('positive-business-relationship-ablation',relation_pairs(j['accepted_assertions'],'nyc:permission_references_footprint')==[]);ck('positive-context-contribution-ablation',relation_pairs(j['accepted_assertions'],'nyc:footprint_represented_by_context')==[])
ck('positive-business-supported-correction',after==[('LIC-1','C-B')]and before!=after and [list(x)for x in after]==j['correction']['expected_business_pairs_after']);ck('positive-old-known-remains',relation_pairs(j['accepted_assertions'])==before)
rows=[row for fetch in q['fetches']for row in fetch['page']['rows']];ck('query-actual-row-pairs',sorted({tuple(s['id']for s in row['subjects'])for row in rows})==before)
index={(x['assertion_id'],x['version'],x['record_digest']):x for x in j['accepted_assertions']}
for i,row in enumerate(rows):
 for z,path in enumerate(row['paths']):
  r=path['assertion_ref'];aa=index.get((r['id'],r['version'],r['digest']));ck(f'query-edge-witness-{i}-{z}',aa is not None and aa['proposal']['subject']==path['from']and aa['proposal']['value']['value']['target']==path['to']and aa['proposal']['predicate']==path['predicate']and path['valid_membership']=='unknown')
ck('query-no-decorative-business',bool(before)and len(rows)>0 and relation_pairs(j['accepted_assertions'],'nyc:permission_references_footprint')!=before)
ck('correction-preserves-negative-dependencies',{'zero-context-buckets','query-cache','evaluation-readouts','permission-context-paths'}<=set(j['correction']['barrier']['obligations']))
ck('interrupted-repair-old-coherent-cut',j['correction']['barrier']['interrupted_visible_cut']==j['correction']['barrier']['old_cut'])
for name,mut in [('unsupported_source_link',lambda aa:aa['proposal'].__setitem__('support',[])),('association_physical_identity',lambda aa:aa['proposal']['value']['value'].__setitem__('target_type','Building'))]:
 recs=copy.deepcopy(j['accepted_assertions']);mut(recs[6])
 try:relation_pairs(recs);ok=False
 except ValueError:ok=True
 ck('adverse-'+name,ok)
ck('adverse-no-actual-correction',j['policy_authority']['real_sources_allowed']is False and 'actual_supported_correction_unproved'in reasons(f))
accepted_index={(x['assertion_id'],x['version'],x['record_digest']):x for x in j['accepted_assertions']}
for obs in f['readout']['business_readout']['observations']:
 for rr in obs['accepted_assertion_refs']:
  aa=accepted_index.get((rr['id'],rr['version'],rr['digest']));ck('observation-exact-accepted-relation-'+obs['opportunity_id'],rr['kind']=='AssertionVersion'and aa is not None and aa['proposal']['predicate']==f['protocol']['business_protocol']['relation']['predicate'])
known_positive={x['ref']['id']for x in f['labels']if x['body']['original_truth_verdict']=='supported'}
retrieved=sum(x['label_ref']['id']in known_positive and x['retrieval']=='retrieved'for x in f['readout']['business_readout']['observations'])
ck('candidate-recall-denominator-includes-missed-positive',len(known_positive)==2 and retrieved==1)
# A schema-compatible omission of the new route guard must still fail owner composition.
def route_guard_complete(rr):return all(g['id']in rr[op].get('x-mandatory-handler-guards',[])for g in ov['handler_guards']for op in g['operations'])
mutated_routes=copy.deepcopy(routes);op=ov['handler_guards'][0]['operations'][0];mutated_routes[op]['x-mandatory-handler-guards'].remove('BR-PROOF');ck('adverse-missing-business-route-guard',route_guard_complete(routes)and not route_guard_complete(mutated_routes))
ck('positive-retrieval-miss-remains',sum(x['retrieval']=='missed'for x in f['readout']['business_readout']['observations'])==1)
report={'schema':'O208-validation/1','evaluated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Offline exact owner/schema composition and exposed synthetic relation/query/ablation/correction oracle only','checks':checks,'passed':sum(x['pass']for x in checks),'total':len(checks),'actual_complete':False,'pending_reasons':base_reasons,'remaining':['Actual source admission/meaning and independent human truth','Actual useful baseline/ablation study','Actual supported correction and coherent deployed recovery','Real shared API/admin role/state/human/accessibility','All-attempt costs and adopted thresholds/budgets','Current authority, separate complete identity/draft/J01 proof and exact adoption']}
Path(a.output).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'passed':report['passed'],'total':report['total'],'actual_complete':False,'failures':[x for x in checks if not x['pass']]}));sys.exit(0 if report['passed']==report['total']else 1)
