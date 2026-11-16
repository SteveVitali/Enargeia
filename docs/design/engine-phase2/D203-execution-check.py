def r1_checks(j,validate,owners,owner_dir):
 import copy,json,hashlib,pathlib
 checks=[]
 def check(name,condition):
  if not condition:raise AssertionError('R1:'+name)
  checks.append('R1:'+name)
 def sha(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')).hexdigest()
 def refs(x):
  if isinstance(x,dict):
   if {'id','kind','version','schema_version','digest'}<=set(x):yield x
   for k,v in x.items():
    if k!='artifact':yield from refs(v)
  elif isinstance(x,list):
   for v in x:yield from refs(v)
 reg={};schemas={}
 for x in j['imports']:
  raw=(owner_dir/x['file']).read_bytes();check('import-file-'+x['ref']['id'],hashlib.sha256(raw).hexdigest()==x['file_sha256']);body=json.loads(raw)
  for token in x['selector'].lstrip('/').split('/'):body=body[int(token)] if isinstance(body,list) else body[token]
  check('import-ref-'+x['ref']['id'],body['artifact']==x['ref']);reg[x['ref']['id']]=body;schemas[x['ref']['id']]=x['schema_def']
 for x in j['artifacts']:
  validate(x['schema'],x['instance']);reg[x['id']]=x['instance'];schemas[x['id']]=x['schema'].split('/')[-1]
  payload=copy.deepcopy(x['instance']);h=payload['artifact'].pop('digest');check('artifact-digest-'+x['id'],sha(payload)==h)
 external={j['source_document']['id']:j['source_document']}
 check('source-document-hash',sha(j['source_registry'][j['source_document']['id']])==j['source_document']['digest'])
 for i,body in reg.items():
  for r in refs(body):
   target=reg.get(r['id']);actual=target['artifact'] if target else external.get(r['id']);check('reference-'+i+'-'+r['id'],actual==r)
 for n in j['native_observations']+j['correction']['native_observations']:validate('C201-contracts.json#/$defs/NativeObservationV2',n)
 validate('C201-contracts.json#/$defs/NativeAcceptedBatchV2',j['accepted_batch'])
 validate('C201-contracts.json#/$defs/NativeAcceptedBatchV2',j['correction']['accepted_batch'])
 validate('C201-contracts.json#/$defs/NativeBatchReady',j['parent_packet'])
 validate('C201-contracts.json#/$defs/ConsumerReceipt',j['consumer_receipt_boundary'])
 for att in j['correction']['native_handle_attachments']:validate('D201-contracts.json#/$defs/NativeHandleAttachment',att)
 validate('C202-contracts.json#/$defs/EmissionBatch',j['correction']['emission_batch'])
 for b in j['bindings']:validate('C202-contracts.json#/$defs/NativeSubjectBinding',b)
 for h in j['native_handles']:validate('D201-contracts.json#/$defs/SourceRecordHandleV2',h)
 validate('C202-contracts.json#/$defs/ExecutionRequest',j['execution_request'])
 validate('C202-contracts.json#/$defs/EmissionBatch',j['emission_batch'])
 for a in j['accepted_assertions']+j['correction']['accepted_assertions']:validate('D201-contracts.json#/$defs/AcceptedAssertionEnvelope',a)
 native={x['id']:x for x in j['native_observations']};bindings={x['source_subject']['id']:x for x in j['bindings']};handles={x['id']:x for x in j['native_handles']};subjects={x['source_record_id']:x for x in j['source_subject_rows']}
 for i,b in bindings.items():
  h=handles[i];n=native[b['observation_id']];check('trusted-binding-'+i,h['namespace']==b['namespace']==n['namespace'] and h['native_key_values']==b['ordered_key_values']==n['native_key_values'] and h['created_commit']['sequence']<10 and n['id'] in j['accepted_batch']['observation_refs'] and subjects[i]['registered_type']==b['registered_type'])
 execution=j['execution_request'];program=reg[execution['program_ref']['id']];manifest=reg[execution['dependency_manifest_ref']['id']];check('program-bound',program['artifact']==execution['program_ref'] and manifest['artifact']==program['dependency_manifest_ref'])
 available={e['ref']['id'] for e in manifest['entries']};reachable={r['id'] for r in refs(program) if r['id']!=manifest['artifact']['id']};check('program-manifest-closure',reachable<=available)
 # Interpret the actual closed join/condition/evidence/multiplicity/emission rules over trusted native bindings.
 def read(alias,selector,pair):
  b=bindings[pair[alias]];n=native[b['observation_id']]
  if selector=='$source_record':return b['source_subject']
  field=selector.removeprefix('/fields/');cell=n['fields'].get(field)
  return None if not cell or cell['state']!='present' else cell['native_value']
 def expr(e,pair):
  if e['op']=='read':alias,selector=e['selector'].split(':',1);return read(alias,selector,pair)
  raise AssertionError('unsupported-fixture-expression')
 def interpret(subject_registry):
  result=[]
  labels={(x['join'],x['left'],x['right']):x['verdict'] for x in j['independent_expected_reference_labels']}
  for jr in program['approved_join_refs']:
   join=reg[jr['id']];jid=jr['id'].removeprefix('join-');rule=reg['emit-'+jid]['action'];condition=reg[join['condition_rule_refs'][0]['id']]['body']['expression']
   null=reg[join['null_rule_ref']['id']]['body'];ambiguity=reg[join['ambiguity_rule_ref']['id']]['body'];mult=reg[join['multiplicity_rule_ref']['id']]['body']
   check('null-rule-'+jid,null['null_equals_null'] is False);check('ambiguity-'+jid,ambiguity['auto_select_first'] is False);check('multiplicity-'+jid,mult['aggregate']=='none')
   for left,b in bindings.items():
    if b['registered_type'] not in join['allowed_subject_types']:continue
    for right,rb in bindings.items():
     if rb['registered_type'] not in join['allowed_target_types']:continue
     pair={'left':left,'right':right};lv=expr(condition['left'],pair);rv=expr(condition['right'],pair)
     if lv is None or rv is None or lv!=rv:continue
     if labels.get((jid,left,right))!='supported':continue
     # Envelope SourceRecordHandle remains identical in wrong-actual-type mutation.
     if subject_registry[right]['registered_type'] not in join['allowed_target_types']:raise ValueError('actual_target_type_mismatch')
     if subject_registry[left]['registered_type'] not in join['allowed_subject_types']:raise ValueError('actual_subject_type_mismatch')
     result.append((expr(rule['subject_expression'],pair)['id'],rule['relation_ref']['id'],expr(rule['target_expression'],pair)['id']))
  return sorted(set(result))
 got=interpret(subjects);expected=sorted((q['subject']['id'],q['predicate']['id'],q['value']['value']['target']['id']) for q in j['emission_batch']['proposals']);check('interpreted-emission-exact',got==expected)
 original=copy.deepcopy(native['obs-P-1']['fields']['bin']);native['obs-P-1']['fields']['bin']['state']='null'
 check('native-null-reference-abstains',all(x[0]!='P-1' for x in interpret(subjects)))
 native['obs-P-1']['fields']['bin']=original
 wrong=copy.deepcopy(subjects);wrong['C-A']['registered_type']='Parcel'
 try:interpret(wrong)
 except ValueError as e:check('same-envelope-wrong-actual-target-rejected',str(e)=='actual_target_type_mismatch')
 else:raise AssertionError('same envelope wrong target accepted')
 # Each output is joined to typed acceptance and exact source_link sidecar, evidence selectors and immutable program.
 for a,index in zip(j['accepted_assertions'],j['source_link_index_rows']):
  q=a['proposal'];v=q['value']['value'];validate('C202-contracts.json#/$defs/F3_EntityLinkValue',v)
  check('accepted-projection-'+a['assertion_id'],q['knowledge_commit'] is None and a['knowledge_commit']['sequence']==10 and index['source_record_id']==q['subject']['id'] and index['target_record_id']==v['target']['id'] and index['target_type']==subjects[v['target']['id']]['registered_type'] and q['program_ref']==program['artifact'] and v['target_type']=='SourceRecordHandle' and index['semantic_digest']==a['semantic_digest']==sha(q))
  rule=reg[q['emission_rule_ref']['id']]['action'];extent=reg[rule['valid_extent_rule_ref']['id']]['body']['extent']
  check('emitted-time-rule-'+a['assertion_id'],q['inherited_valid_extent']==extent)
  selected={s for r in rule['support_selector_refs'] for s in reg[r['id']]['body']['cell_or_region_selectors']}
  check('emitted-evidence-rule-'+a['assertion_id'],{e['selector'] for e in q['support']}==selected)
  for e in q['support']:
   n=native[e['observation_ref']['id']];loc=j['locators'][e['locator_ref']['id']];field=e['selector'].removeprefix('/fields/');check('evidence-'+e['locator_ref']['id'],field in n['fields'] and sha(loc)==e['locator_ref']['digest'] and sha(j['source_registry'][n['evidence_object_ref']])==e['representation_digest'])
 def paths(cut,start_pred):
  active=[a for a in j['accepted_assertions'] if not any(z['assertion_id']==a['assertion_id'] and z['version']==a['version'] and z['known_to']<=cut for z in j['correction']['closures'])]
  active += [a for a in j['correction']['accepted_assertions'] if a['knowledge_commit']['sequence']<=cut]
  edges=[(a['proposal']['subject']['id'],a['proposal']['predicate']['id'],a['proposal']['value']['value']['target']['id']) for a in active]
  return [list(x) for x in sorted({(s,t2) for s,p,t in edges for s2,p2,t2 in edges if p==start_pred and s2==t and p2=='nyc:footprint_represented_by_context'})]
 for name,predicate in [('permit','nyc:permit_references_footprint'),('business','nyc:permission_references_footprint')]:
  check(name+'-query-before',paths(10,predicate)==j['correction']['expected_'+name+'_pairs_before']);check(name+'-query-after',paths(11,predicate)==j['correction']['expected_'+name+'_pairs_after']);check(name+'-old-known-preserved',paths(10,predicate)==j['correction']['expected_'+name+'_pairs_before'])
 check('no-entity-or-identity-effects',all(a['proposal']['subject']['kind']=='source_record' and a['proposal']['object'] is None for a in j['accepted_assertions']+j['correction']['accepted_assertions']))
 check('correction-no-new-permits',all(a['proposal']['predicate']['id']=='nyc:footprint_represented_by_context' for a in j['correction']['accepted_assertions']))
 # Recompute corrected native key pairs and support from new captured rows, not an arbitrary target rewrite.
 corrected={x['id']:x for x in j['correction']['native_observations']};all_native=dict(native,**corrected)
 for a in j['correction']['accepted_assertions']:
  q=a['proposal'];left=corrected['obs-'+q['subject']['id']+'-corrected'];right=native['obs-'+q['value']['value']['target']['id']]
  check('corrected-native-key-'+a['assertion_id'],left['fields']['MAPPLUTO_BBL']['native_value']==right['fields']['BBL']['native_value'])
  old=next(x for x in j['accepted_assertions'] if x['assertion_id']==a['assertion_id']);check('replaces-exact-'+a['assertion_id'],q['replaces'][0]['digest']==old['record_digest'])
  for e in q['support']:
   n=all_native[e['observation_ref']['id']];check('corrected-support-'+e['locator_ref']['id'],sha(j['source_registry'][n['evidence_object_ref']])==e['representation_digest'] and sha(j['locators'][e['locator_ref']['id']])==e['locator_ref']['digest'])
 check('packet-receipt-binding',j['consumer_receipt_boundary']['packet_fingerprint']==j['parent_packet']['fingerprint'] and j['consumer_receipt_boundary']['packet_id']==j['parent_packet']['envelope']['id'])
 for n in j['native_observations']+j['correction']['native_observations']:
  check('native-preservation-'+n['id'],sha(j['source_registry']['D203-preserve'])==n['native_preservation_profile_ref']['digest']['hex'])
  check('native-extraction-'+n['id'],sha(j['source_registry'][n['extraction_ref']['id']])==n['extraction_ref']['digest']['hex'])
 return checks
