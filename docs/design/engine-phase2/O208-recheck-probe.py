from pathlib import Path
import sys,json,copy,hashlib,ast
R=Path(__file__).resolve().parents[1];B=R/'candidate';D=B/'docs/design/engine-phase2';sys.path.insert(0,str(R/'validator-packages'))
from jsonschema import Draft202012Validator,RefResolver
read_paths=[]
def read(p):
 read_paths.append(str(p));return json.loads(p.read_text())
def at(x,p):
 for k in p.strip('/').split('/') if p else []:x=x[int(k)] if isinstance(x,list) else x[k.replace('~1','/').replace('~0','~')]
 return x
def dg(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
f=read(D/'O208-fixtures.json');ov=read(D/'O208-owner-overlay.json');imports={}
for x in f['imports']:imports[x['name']]=at(read(B/x['path']),x['selector'])
effective={}
for ch in imports['prior_overlay']['changes']+ov['changes']:
 body=effective.setdefault(ch['file'],read(B/ch['file']));bits=ch['selector'].strip('/').split('/');parent=at(body,'/'+'/'.join(bits[:-1])) if len(bits)>1 else body;k=bits[-1].replace('~1','/').replace('~0','~');old=parent[int(k)] if isinstance(parent,list) else parent.get(k)
 assert (int(k)<len(parent) if isinstance(parent,list) else k in parent)==ch['old_exists']
 assert not ch['old_exists'] or old==ch['old_value']
 if isinstance(parent,list):parent[int(k)]=copy.deepcopy(ch['new_value'])
 else:parent[k]=copy.deepcopy(ch['new_value'])
store={};owners={}
for x in imports['schema_inputs']['inputs']:
 s=copy.deepcopy(effective.get(x['path'],at(read(B/x['path']),x['selector'])));s.setdefault('$id',x['base']);owners[x['owner']]=s
 for alias in x['aliases']+[s['$id']]:store[alias]=s
owners['O207']=effective['docs/design/engine-phase2/O207-contracts.json'];owners['O208']=read(D/'O208-contracts.json')
for n in ['O207','O208']:store[owners[n]['$id']]=owners[n]
for s in owners.values():
 def norm(x):
  if isinstance(x,dict):
   if '$ref' in x:
    rr=x['$ref']
    if rr.startswith('#'):x['$ref']=s['$id']+rr
    elif not rr.startswith('urn:') and '#' in rr:
     head,tail=rr.split('#',1)
     if head in store:x['$ref']=store[head]['$id']+'#'+tail
   for v in x.values():norm(v)
  elif isinstance(x,list):
   for v in x:norm(v)
 norm(s)
def deny(u):raise RuntimeError(u)
resolver=RefResolver('',{},store=store,handlers={x:deny for x in ['http','https','file','urn']})
def errs(o,k,b):return list(Draft202012Validator({'$ref':owners[o]['$id']+'#/$defs/'+k},resolver=resolver).iter_errors(b))
# Affected independent probes use exact published finite seam and separately composed schemas.
src=D/'O208-check.py';read_paths.append(str(src));tree=ast.parse(src.read_text());names=['artdigest','identity','business_seam','reasons','rehash_aggregate','phase_for','phase_result'];sch=owners['O208'];business=f['business_study'];required=ov['complete_claim_predicate']['required_unique_duties'];phase_matrix=ov['handler_guards'][0]['phase_preconditions']
for n in names:
 node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==n);exec(compile(ast.Module(body=[node],type_ignores=[]),str(src),'exec'))
results=[]
def probe(name,mut,expected):
 z=copy.deepcopy(f);mut(z);rehash_aggregate(z);got=business_seam(z);valid=not errs('O207','MilestoneReadoutV1',z['readout']);results.append({'case':name,'schema_valid':valid,'binding_refusals':got,'expected_detected':expected in got});assert valid and expected in got
assert not business_seam(f)
probe('business study to draft',lambda z:z['protocol']['business_protocol'].__setitem__('study_ref',copy.deepcopy(z['protocol']['draft_study_ref'])),'business_study_ref_owner_mismatch')
probe('business metric to draft',lambda z:z['protocol']['business_protocol'].__setitem__('metric_policy_ref',copy.deepcopy(z['protocol']['draft_metric_policy_ref'])),'business_metric_policy_ref_owner_mismatch')
probe('nested stale current dependency',lambda z:z['readout']['business_readout']['current_dependency_refs'][0].__setitem__('version','stale'),'business_nested_current_dependency_mismatch')
probe('unresolved accepted assertion',lambda z:z['readout']['business_readout']['observations'][0]['accepted_assertion_refs'][0].__setitem__('id','unrelated-assertion'),'business_accepted_assertion_unresolved')
probe('missing business thresholds',lambda z:z['protocol'].__setitem__('thresholds',[t for t in z['protocol']['thresholds'] if t['duty']!='business']),'business_threshold_rows_missing_or_duplicate')
pending=copy.deepcopy(f);pending['readout']['business_readout']['study_readout_ref']=None;pending['readout']['business_readout']['evaluation_binding_ref']=None;pending['readout']['business_readout']['observations']=[]
assert not errs('O207','MilestoneReadoutV1',pending['readout'])
false_success=copy.deepcopy(pending);false_success['readout']['business_readout']['shortfall']['state']='none';assert errs('O207','MilestoneReadoutV1',false_success['readout'])
phase_results=[]
for case in f['phase_cases']:
 got=phase_result(case,pending);assert got==case['expected'];phase_results.append({'case':case['id'],'result':got})
claim=copy.deepcopy(next(x for x in f['phase_cases'] if x['id']=='same-incomplete-complete-claim'));claim['client_phase']='read';claim['client_complete_reliance']=False;assert phase_result(claim,pending)=='reject_complete_claim'
assert effective['docs/design/engine-phase2/E201-contracts.json']['x-business-milestone-enforcement'][0]['phase_preconditions']==phase_matrix
report={'scope':'Affected R1/R2 only; independently recomposed schemas, repeated original counterexamples with corrected downstream rehash, null pending/success boundary and finite phase dispatch. Expected precondition projections are not runtime permission/handler execution.','positive_binding_defects':business_seam(f),'actual_complete':False,'actual_gate_refusals':reasons(f),'cases':results,'pending_nulls_schema_valid':True,'false_success_nulls_schema_rejected':True,'phase_cases':phase_results,'client_demote_rejected':True,'inputs':[{'path':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in sorted(set(read_paths))]}
(R/'review/O208-recheck-probes.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='inputs'},indent=2))
