"""Affected design checks. No database or standards validation engine is used."""
from pathlib import Path
import json,re,hashlib,copy,datetime
P=Path(__file__).resolve().parent;B=P.parent if (P.parent/'core.schema.json').is_file() else Path('/tmp/enargeia-platform-contracts-20261112');R=Path('/Users/stevenvitali/Enargeia')
s=json.loads((P/'evaluation.schema.json').read_text());j=json.loads((R/'docs/research/J1_artifacts/P01_contract.json').read_text())['design_schema'];c=json.loads((B/'core.schema.json').read_text())
reg={v['$id']:v for v in [s,j,c]+[json.loads((B/n).read_text()) for n in ['permit-profile.schema.json','licence-profile.schema.json']]}
def validate(x,d,root):
 if '$ref' in d:
  base,frag=d['$ref'].split('#',1);rr=reg[base] if base else root;dd=rr
  for key in frag.strip('/').split('/'):dd=dd[key.replace('~1','/').replace('~0','~')]
  return validate(x,dd,rr)
 if 'const' in d and x!=d['const']:return False
 if 'enum' in d and x not in d['enum']:return False
 if 'oneOf' in d and sum(validate(x,a,root) for a in d['oneOf'])!=1:return False
 if 'anyOf' in d and not any(validate(x,a,root) for a in d['anyOf']):return False
 if 'allOf' in d and not all(validate(x,a,root) for a in d['allOf']):return False
 if 'if' in d and validate(x,d['if'],root) and not validate(x,d.get('then',{}),root):return False
 t=d.get('type');types={'object':dict,'array':list,'string':str,'integer':int,'number':(int,float),'boolean':bool,'null':type(None)}
 if t and (not isinstance(x,types[t]) or t in ['integer','number'] and isinstance(x,bool)):return False
 if isinstance(x,dict):
  if not set(d.get('required',[])).issubset(x):return False
  props=d.get('properties',{})
  if d.get('additionalProperties') is False and not set(x).issubset(props):return False
  if not all(validate(v,props[k],root) for k,v in x.items() if k in props):return False
 if isinstance(x,list):
  if not d.get('minItems',0)<=len(x)<=d.get('maxItems',10**9):return False
  if d.get('uniqueItems') and len({json.dumps(v,sort_keys=True) for v in x})!=len(x):return False
  if 'items' in d and not all(validate(v,d['items'],root) for v in x):return False
 if isinstance(x,str):
  if not d.get('minLength',0)<=len(x)<=d.get('maxLength',10**9):return False
  if 'pattern' in d and re.search(d['pattern'],x) is None:return False
  if d.get('format')=='date-time':
   try:datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
   except ValueError:return False
 if isinstance(x,(int,float)) and not isinstance(x,bool):
  if 'minimum' in d and x<d['minimum'] or 'maximum' in d and x>d['maximum']:return False
  if 'exclusiveMinimum' in d and x<=d['exclusiveMinimum'] or 'exclusiveMaximum' in d and x>=d['exclusiveMaximum']:return False
 return True
checks=[]
def ck(name,ok):checks.append({'name':name,'pass':bool(ok)})
cat=json.loads((P/'evaluation-catalog.json').read_text());sql=(P/'evaluation_overlay.sql').read_text();actual=hashlib.sha256((P/'evaluation.schema.json').read_bytes()).hexdigest()
ck('seven exact catalog entries',len(cat['registrations'])==7)
for row in cat['registrations']:
 ck('catalog artifact digest '+row['record_type'],row['schema_sha256']==actual)
 ck('catalog selector resolves '+row['record_type'],row['schema_selector'].split('/')[-1] in s['$defs'])
 vals=','.join("'"+row[k]+"'" for k in ['record_type','schema_uri','schema_sha256'])
 ck('literal dual SQL registration '+row['record_type'],sql.count('VALUES ('+vals+');')==2)
fx=json.loads((P/'evaluation-insertion-fixtures.json').read_text());mapping={x['record_type']:x['schema_selector'].split('/')[-1] for x in cat['registrations']}
for doc in fx['documents']:
 root=s if doc['record_type'].startswith('Platform.') else j;name=mapping.get(doc['record_type'],doc['record_type'].split('.')[-1]);ck('closed fixture body '+doc['document_id'],validate(doc['body'],root['$defs'][name],root))
def dispatch(x):
 if not x['registered'] or not x['catalog_digest_matches']:return False
 if x['manifest_charter']!=x['charter_id'] or x['manifest_frame']!=x['frame_id']:return False
 if x['member_frame']!=x['frame_id'] or x['snapshot_frame']!=x['frame_id']:return False
 if x['policy_id']!=x['body_policy_ref']:return False
 if x['namespace']=='legacy':return x['manifest_type']=='J1.LabelManifest' and not x['binding_present'] and x['policy_id'] is not None
 return x['manifest_type']=='Platform.LabelManifest' and x['binding_present'] and x['binding_charter']==x['charter_id'] and x['binding_frame']==x['frame_id'] and (x['policy_id'] is not None or x['threshold_disposition']=='not_adopted_descriptive_only' and not(x['decision']=='allow' and x['stage'] in ['D-QUALITY','D-LAUNCH','D-SCALE']))
qp=fx['query_prerequisite'];ck('normalized query fingerprint',hashlib.sha256(json.dumps(qp['normalized_query'],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==qp['query_fingerprint'])
for case in fx['dispatch_cases']:ck('dispatch '+case['name'],dispatch(case['state'])==case['expected'])
for token in ['DROP TRIGGER type_evaluation_readout_label_manifest_id','exact original manifest FK not uniquely found','evaluation_readout_discriminated_manifest_fk','REFERENCES j1_contract.label_manifest(manifest_id,charter_id,frame_id)','REFERENCES platform_contract.label_manifest(manifest_id,charter_id,frame_id)','complete_readout_dispatch','evaluation_document_catalog']:
 ck('declared replacement '+token,token in sql)
cont=json.loads((P/'consumer-continuation-fixtures.json').read_text());w=json.loads((B/'correction-witnesses.json').read_text())
for item in cont['projection_next_commands']:
 source=w['projection_reads'][int(item['source_selector'].split('/')[-1])];kind=source['kind'];response=source['response']
 ck('exact projection continuation '+item['path'],response[kind][kind+'_ref']==item['expected_semantic_ref'] and response['projection_ref']==item['expected_projection_ref'] and response['publication_ref']==item['expected_publication_ref'])
for item in cont['window_next_commands']:
 ck('immutable window '+item['response_session_id'],item['response_session_id']!=item['request_session_id'] and item['predecessor_session_id']==item['request_session_id'] and item['next_request']['checkpoint']['session_id']==item['response_session_id'] and item['next_request']['checkpoint']['snapshot_ref']==item['response_snapshot_ref'])
rt=json.loads((B/'csv-roundtrip-fixtures.json').read_text())
for i,item in enumerate(rt['cases']):ck('injective CSV roundtrip '+str(i),item['encoded']=="'"+item['original'] and item['encoded'][1:]==item['decoded']==item['original'])
bundle=json.loads((B/'fixture-lossless-public.json').read_text());ck('closed lossless companion example',validate(bundle,c['$defs']['PublicBundle'],c))
api=json.loads((B/'platform.openapi.json').read_text())
for row in json.loads((P/'interactions.json').read_text())['operations']:ck('exact wire parameters '+row['operation_id'],row['wire_parameters']==api['paths'][row['path']][row['method']].get('parameters',[]))
report={'status':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':len(checks),'failed':[x for x in checks if not x['pass']],'detail':checks,'scope':'Deterministic selected JSON-keyword checks on13 fixture document bodies, literal7 dual-catalog digest/selector registrations,15 dispatch predicate cases and declared SQL replacement markers. Also checks derived exact projection/window commands, injective CSV witnesses, closed lossless companion and18 exact parameter maps. Not PostgreSQL parsing/application/trigger/FK execution, full schema-standard validation, mounted or empirical evidence.'}
(P/'r6-static-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='detail'}))
