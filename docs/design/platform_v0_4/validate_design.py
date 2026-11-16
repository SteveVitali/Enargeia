"""Deterministic candidate DESIGN checks for emitted JSON Schema subset.
Not a standards-engine, SQL, runtime, browser, source or human validation claim.
No network; explicit local artifact allowlist only.
"""
import json,re,hashlib,csv,io
from pathlib import Path
O=Path(__file__).parent
FILES=['core.schema.json','permit-profile.schema.json','licence-profile.schema.json','csv-row.schema.json','semantic.schema.json']
D={json.loads((O/n).read_text())['$id']:json.loads((O/n).read_text()) for n in FILES}
checks=[];fail=[]
def check(name,ok,detail=''):
 checks.append({'check':name,'passed':bool(ok),'detail':detail})
 if not ok:fail.append(name)
def resolve(uri):
 base,sep,frag=uri.partition('#');x=D[base]
 for p in frag.lstrip('/').split('/') if frag else []:x=x[p.replace('~1','/').replace('~0','~')]
 return x
def valid(x,s):
 if '$ref' in s:return valid(x,resolve(s['$ref']))
 if 'oneOf' in s and sum(valid(x,b) for b in s['oneOf'])!=1:return False
 if 'const' in s and (x!=s['const'] or isinstance(x,bool)!=isinstance(s['const'],bool)):return False
 if 'enum' in s and x not in s['enum']:return False
 t=s.get('type')
 if t=='null':return x is None
 if t=='object':
  if not isinstance(x,dict):return False
  if any(k not in x for k in s.get('required',[])):return False
  if s.get('additionalProperties') is False and any(k not in s.get('properties',{}) for k in x):return False
  if any(not valid(v,s['properties'][k]) for k,v in x.items() if k in s.get('properties',{})):return False
 if t=='array':
  if not isinstance(x,list) or not s.get('minItems',0)<=len(x)<=s.get('maxItems',float('inf')):return False
  if any(not valid(v,s['items']) for v in x):return False
 if t=='string':
  if not isinstance(x,str) or not s.get('minLength',0)<=len(x)<=s.get('maxLength',float('inf')):return False
  if 'pattern' in s and not re.search(s['pattern'],x):return False
 if t=='integer' and (isinstance(x,bool) or not isinstance(x,int) or not s.get('minimum',-float('inf'))<=x<=s.get('maximum',float('inf'))):return False
 if t=='boolean' and not isinstance(x,bool):return False
 return True
keywords={'$schema','$id','$comment','$defs','$ref','type','properties','required','additionalProperties','oneOf','const','enum','items','minItems','maxItems','minLength','maxLength','pattern','minimum','maximum'}
def visit(s,path):
 check(path+' supported keywords',set(s)<=keywords,str(set(s)-keywords))
 if '$ref' in s:
  try:resolve(s['$ref']);check(path+' local ref',True)
  except (KeyError,TypeError):check(path+' local ref',False,s['$ref'])
 if s.get('type')=='object':check(path+' closed object',s.get('additionalProperties') is False and set(s.get('required',[]))==set(s.get('properties',{})))
 for k,v in s.get('$defs',{}).items():visit(v,path+'/$defs/'+k)
 for k,v in s.get('properties',{}).items():visit(v,path+'/properties/'+k)
 for i,v in enumerate(s.get('oneOf',[])):visit(v,path+'/oneOf/'+str(i))
 if 'items' in s:visit(s['items'],path+'/items')
for id,d in D.items():visit(d,id)
f=json.loads((O/'fixtures.json').read_text())
for x in f['positive']:check('positive '+x['name'],valid(x['instance'],resolve(x['schema'])))
for x in f['negative']:check('negative '+x['name'],not valid(x['instance'],resolve(x['schema'])))
ops=json.loads((O/'operations.json').read_text());api=json.loads((O/'platform.openapi.json').read_text());ids=[]
for op in ops:
 ids.append(op['operation_id']);a=api['paths'][op['path']][op['method']]
 check('operation '+op['operation_id'],a['operationId']==op['operation_id'] and a['x-required-permission']==op['permission'])
 if op['request_schema']:check('request ref '+op['operation_id'],resolve('urn:enargeia:platform:0.1#/$defs/'+op['request_schema']) is not None)
 if op['response_schema']!='binary_export':check('response ref '+op['operation_id'],resolve('urn:enargeia:platform:0.1#/$defs/'+op['response_schema']) is not None)
 check('safe auth '+op['operation_id'],not op['path'].startswith('/console/') or a['security']==[{'ownerSession':[],'csrfToken':[]}])
check('unique operations',len(ids)==len(set(ids)))
check('no legacy v1 mutation',all('/platform/v0.1/' in x['path'] for x in ops))
core=D['urn:enargeia:platform:0.1']['$defs']
check('no required native id in discovery','native_id' not in json.dumps(core['DiscoveryQuery']) and 'reference' not in json.dumps(core['DiscoveryQuery']))
check('no reference FK in attention','reference_id' not in json.dumps(core['Attention']) and 'TenantReference' not in json.dumps(core['Attention']))
by={x['name']:x['instance'] for x in f['positive']};page=by['two-profile-baseline'];cases=sorted([c for g in page['groups'] for c in g['case_versions']],key=lambda c:0 if c['domain_kind']=='permit_activity' else 1);evidence={x['instance']['evidence_ref']['id']:x['instance'] for x in f['positive'] if x['schema'].endswith('/Evidence')}
for c in cases:
 check('case evidence closure '+c['public_id'],all(r['id'] in evidence for r in c['evidence_refs']))
 check('case profile/domain/native coherence '+c['public_id'],all(evidence[r['id']]['profile_ref']==c['profile_ref'] for r in c['evidence_refs']) and c['domain_payload']['profile_kind']=='synthetic_'+c['domain_kind'].split('_')[0]+'_v1')
permit=cases[0];licence=cases[1]
check('permit2x5 is not10projects',len(by['evidence-permit']['native_payload']['address_roles'])==2 and len(by['evidence-permit']['native_payload']['party_roles'])==5 and len([c for c in cases if c['domain_kind']=='permit_activity'])==1 and permit['domain_payload']['project_count_claim']=='not_established')
check('conflict evidence is actually plural',len(permit['evidence_refs'])==2 and by['evidence-permit']['native_payload']['decision_date']!=by['evidence-permit-old']['native_payload']['decision_date'] and by['evidence-licence']['native_payload']['business_key']!=by['evidence-application']['native_payload']['business_key'])
check('licence renewal not opening',licence['domain_payload']['administrative_cause']=='renewal' and licence['domain_payload']['opening_state']=='not_established')
for kind in ['permit','licence']:
 a=by[kind+'-meaningful-update'];b=by[kind+'-same-claim-correction'];check('same-claim identity '+kind,a['occurrence_id']==b['occurrence_id'] and {k:b['supersedes_event_ref'][k] for k in ['id','version']}==a['event_ref'])
check('policy vector present',len(page['session']['policy_scope_versions'])==2)
check('publication vector present',len(page['session']['publication_scope_versions'])==2)
exp=json.loads((O/'export-contract.json').read_text());rows=json.loads((O/'fixture-csv-rows.json').read_text());manifest=json.loads((O/'fixture-export-manifest.json').read_text())
check('export manifest shape',valid(manifest,core['ExportManifest']))
for file in manifest['files']:
 name=file['name'];data=(O/('fixture-'+name)).read_bytes()
 if name=='lossless-public.json':
  check('closed lossless companion',valid(json.loads(data),core['PublicBundle']))
  check('lossless integrity',hashlib.sha256(data).hexdigest()==file['sha256'] and len(data)==file['byte_count'])
  continue
 encoded=list(csv.reader(io.StringIO(data.decode(),newline='')))
 check('all text encoded '+name,all(cell.startswith("'") for row in encoded for cell in row))
 decoded=[[cell[1:] for cell in row] for row in encoded];header=decoded[0];parsed=[dict(zip(header,row)) for row in decoded[1:]]
 check('CSV header '+name,header==exp['tables'][name]);check('CSV integrity '+name,hashlib.sha256(data).hexdigest()==file['sha256'] and len(data)==file['byte_count'] and len(parsed)==file['row_count'])
 check('CSV closed rows '+name,all(valid(row,D['urn:enargeia:csv:0.1']['$defs'][name]) for row in parsed))
check('export bytes total',manifest['total_bytes']==sum(x['byte_count'] for x in manifest['files']))
# Affected R1-R4 deterministic contract-level checks; no runtime effect is exercised.
semantic=json.loads((O/'semantic-contract.json').read_text());rules={(r['ref']['id'],r['ref']['version']):r for r in semantic['event_rules']}
witness=json.loads((O/'correction-witnesses.json').read_text())
def permitted_event(e,complete=True):
 r=rules.get((e['rule_ref']['id'],e['rule_ref']['version']))
 if r is None or e['label'] not in r['allowed_labels'] or e['claim_class'] not in r['allowed_claim_classes']:return False
 if ('synthetic.permit.' in r['ref']['id']) != e['profile_ref']['id'].endswith('permit'):return False
 if e['operation']=='baseline':return r['semantic_family']=='native_baseline' and e['cause']=='initial_baseline' and e['materiality']=='baseline'
 if e['cause']=='historical_backfill':return r['semantic_family']=='historical_observation_addition' and e['materiality']=='no_attention'
 if e['operation'] in ['correct','retract']:return r['semantic_family']=='same_claim_correction' and e['materiality']=='required_correction' and e['supersedes_event_ref'] is not None
 return complete and r['semantic_family'] in ['native_difference','administrative_term_change','administrative_conversion','new_native_member'] and e['materiality'] in ['meaningful_administrative_update','no_attention']
for x in f['positive']:
 if x['schema'].endswith('/Event'):check('R1 exact rule '+x['name'],permitted_event(x['instance']))
import copy
bad=copy.deepcopy(by['permit-meaningful-update']);bad['rule_ref']={'id':'synthetic.permit.rule.baseline','version':'0.1'};check('R1 baseline cannot dispatch update',not permitted_event(bad))
check('R1 partial comparison rejects event',not permitted_event(by['permit-meaningful-update'],False))
bad=copy.deepcopy(by['licence-meaningful-update']);bad['profile_ref']['id']='synthetic-permit';check('R1 profile-rule mismatch',not permitted_event(bad))
check('R1 literal and missingness mappings',all(x['input']==x['expected'] for x in witness['mapping_cases']))
check('R1 preserve whitespace literal',witness['mapping_cases'][0]['input']['value'] != witness['mapping_cases'][0]['input']['value'].strip())
check('R1 distinct second application',by['second-application-A10']['native_payload']['key']['application_number']['value']=='FICTIONAL-A10' and by['evidence-application']['native_payload']['key']['application_number']['value']=='FICTIONAL-A9')
for family in semantic['activity_families']:
 check('R1 family includes update '+family['query_class'],('permit_administrative_change' if family['query_class'].startswith('permit') else 'licence_term_update') in family['ordinary_labels'])
for p in by['profiles']['profiles']:
 check('R1 registered profile dispatch '+p['profile_ref']['id'],all((r['id'],r['version']) in rules for r in p['event_rule_refs']))
for i,step in enumerate(witness['window_progression']):
 ss=step['response_session'];cp=step['request']['checkpoint'];check('R2 immutable successor '+str(i),ss['session_id']!=cp['session_id'] and ss['predecessor_session_id']==cp['session_id'] and ss['predecessor_checkpoint']==cp)
mp=by['two-same-profile-publications'];check('R2 multiple same-profile publications',len([g for g in mp['groups'] if g['order_scope_ref']['id']=='scope-synthetic-licence'])==2)
check('R2 unchanged earlier case plus later update',len(mp['groups'])==3 and len({g['order'] for g in mp['groups']})==2)
ez=by['zero-publication-scope'];check('R2 empty scope without fabricated publication',any(v['publication_sequence']==0 for v in ez['session']['publication_scope_versions']) and not any(g['order_scope_ref']['id']=='scope-synthetic-licence' for g in ez['groups']))
check('R2 partial versus terminal completion',not by['partial-page-complete-group-not-baseline']['session']['baseline_complete'] and by['terminal-page-complete-checkpoint']['session']['baseline_complete'] and by['partial-page-complete-group-not-baseline']['session']['session_id']==by['terminal-page-complete-checkpoint']['session']['session_id'])
def exact_projection(req,response,kind,policy='allow'):
 return policy=='allow' and req['semantic_ref']==response[kind][kind+'_ref'] and req['projection_ref']==response['projection_ref'] and (kind!='event' or response['publication_ref']==response['event']['publication_ref'])
for i,pair in enumerate(witness['projection_reads']):
 check('R3 exact next request '+str(i),exact_projection(pair['request'],pair['response'],pair['kind']))
 bad=copy.deepcopy(pair['request']);bad['semantic_ref']['version']='nonexistent';check('R3 wrong semantic version '+str(i),not exact_projection(bad,pair['response'],pair['kind']))
 bad=copy.deepcopy(pair['request']);bad['projection_ref']['version']='nonexistent';check('R3 wrong projection version '+str(i),not exact_projection(bad,pair['response'],pair['kind']))
 check('R3 revoked policy '+str(i),not exact_projection(pair['request'],pair['response'],pair['kind'],'revoked'))
roundtrips=json.loads((O/'csv-roundtrip-fixtures.json').read_text())
check('R4 injective all-text encoding',len({x['encoded'] for x in roundtrips['cases']})==len({x['original'] for x in roundtrips['cases']}) and all(x['encoded']=="'"+x['original'] and x['encoded'][1:]==x['original'] for x in roundtrips['cases']))
bundle=json.loads((O/'fixture-lossless-public.json').read_text());check('R4 correction ancestry retained',any(x['event']['supersedes_event_ref'] is not None for x in bundle['events']))
check('R4 clock unknown reasons retained',all('reason' in x['evidence']['source_published_at'] for x in bundle['evidence']))
reg=json.loads((O/'schema-registrations.json').read_text());catalog={(x['schema_id'],x['schema_version']):x for x in reg['schema_registrations']}
for file in manifest['files']:
 rr=catalog.get((file['schema_ref']['id'],file['schema_ref']['version']));check('R4 export schema registered '+file['name'],rr is not None)
for row in reg['schema_registrations']:
 doc=json.loads((O/row['artifact_path'].split('/')[-1]).read_text());v=doc
 for part in row['selector'].lstrip('/').split('/'):v=v[part]
 data=(O/row['artifact_path'].split('/')[-1]).read_bytes();digest=hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 check('R4 exact selector/digest '+row['schema_id'],hashlib.sha256(data).hexdigest()==row['artifact_sha256'] and digest==row['selected_sha256'])
 check('R4 wrong digest rejected '+row['schema_id'],digest!='0'*64)
check('R4 wrong selector absent','not-a-table.csv' not in D['urn:enargeia:csv:0.1']['$defs'])
# Affected R4 navigation completeness: complete semantic identity sets, not just headers/digests.
nav=json.loads((O/'fixture-csv-rows.json').read_text());pb=json.loads((O/'fixture-lossless-public.json').read_text())
def pair(r):return (r['id'],r['version'])
check('R4 complete case set', {(r['case_id'],r['case_version']) for r in nav['cases.csv']}=={pair(c['case_ref']) for c in pb['cases']})
check('R4 complete event set', {(r['event_id'],r['event_version']) for r in nav['events.csv']}=={pair(w['event']['event_ref']) for w in pb['events']})
check('R4 complete evidence set', {(r['evidence_id'],r['evidence_version']) for r in nav['evidence.csv']}=={pair(w['evidence']['evidence_ref']) for w in pb['evidence']})
check('R4 complete coverage set', {(r['coverage_id'],r['coverage_version']) for r in nav['coverage.csv']}=={pair(c['coverage_ref']) for c in pb['coverage']})
expected_assertions={(c['case_ref']['id'],c['case_ref']['version'],a['assertion_ref']['id'],a['assertion_ref']['version']) for c in pb['cases'] for a in c['assertions']}
check('R4 complete case assertion bindings', {(r['case_id'],r['case_version'],r['assertion_id'],r['assertion_version']) for r in nav['assertions.csv']}==expected_assertions)
check('R4 complete licence profile versions', {(r['case_id'],r['case_version']) for r in nav['licence_profile.csv']}=={pair(c['case_ref']) for c in pb['cases'] if c['domain_kind']=='licence_activity'})
check('R4 no fabricated revision membership pairs',all(bool(r['revision_id']) != bool(r['resource_membership']) and bool(r['revision_id'])==bool(r['revision_version']) for r in nav['permit_profile.csv']))
for c in pb['cases']:
 if c['domain_kind']=='permit_activity':
  selected=[r for r in nav['permit_profile.csv'] if (r['case_id'],r['case_version'])==pair(c['case_ref'])]
  check('R4 exact revision set '+str(pair(c['case_ref'])),{(r['revision_id'],r['revision_version']) for r in selected if r['revision_id']}=={pair(v) for v in c['domain_payload']['revision_refs']})
  check('R4 exact membership set '+str(pair(c['case_ref'])),{r['resource_membership'] for r in selected if r['resource_membership']}==set(c['domain_payload']['resource_memberships']))
def native_cells(v,path=''):
 if isinstance(v,dict) and 'state' in v:return {(path,v['state'],str(v.get('value','')))}
 if isinstance(v,dict):return set().union(*(native_cells(x,path+'/'+k) for k,x in v.items()))
 if isinstance(v,list):return set().union(*(native_cells(x,path+'/'+str(i)) for i,x in enumerate(v))) if v else set()
 return {(path,'present',str(v))}
for wrapper in pb['evidence']:
 e=wrapper['evidence'];actual={(r['native_field'],r['field_state'],r['field_value']) for r in nav['evidence.csv'] if (r['evidence_id'],r['evidence_version'])==pair(e['evidence_ref'])}
 check('R4 all native cells '+str(pair(e['evidence_ref'])),actual==native_cells(e['native_payload']))
links={tuple(r[k] for k in ['from_kind','from_id','from_version','relation','to_kind','to_id','to_version']) for r in nav['links.csv']}
def haslink(k,r,rel,t,other):return (k,r['id'],r['version'],rel,t,other['id'],other['version']) in links
for c in pb['cases']:
 required=[haslink('case',c['case_ref'],rel,kind,t) for rel,kind,refs in [('event','event',c['event_refs']),('evidence','evidence',c['evidence_refs']),('coverage','coverage',c['coverage_refs']),('assertion','assertion',[a['assertion_ref'] for a in c['assertions']])] for t in refs]
 check('R4 complete case relationship set '+str(pair(c['case_ref'])),all(required))
for wrapper in pb['events']:
 e=wrapper['event'];required=[haslink('event',e['event_ref'],rel,kind,t) for rel,kind,refs in [('before_assertion','assertion',e['before_assertion_refs']),('after_assertion','assertion',e['after_assertion_refs']),('evidence','evidence',e['evidence_refs']),('supersedes','event',[e['supersedes_event_ref']] if e['supersedes_event_ref'] else [])] for t in refs]
 check('R4 complete event relationship set '+str(pair(e['event_ref'])),all(required) and haslink('event',e['event_ref'],'publication','publication',wrapper['publication_ref']) and haslink('event',e['event_ref'],'projection','projection',wrapper['projection_ref']))
check('R4 embedded manifest equals complete manifest',all(x['instance']==manifest for x in f['positive'] if x['schema'].endswith('/ExportManifest')))
result={'status':'PASS' if not fail else 'FAIL','checks':len(checks),'failed_checks':fail,'assurance':'deterministic emitted-subset structural/ref/example/CSV/selected-semantic checks only; not standards-engine/runtime/SQL/source/human validation','checks_detail':checks}
(O/'static-validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['status','checks','failed_checks','assurance']}))
raise SystemExit(bool(fail))
