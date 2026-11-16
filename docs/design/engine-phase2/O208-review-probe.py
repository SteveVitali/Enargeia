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
# Evaluate only published bounded refusal function, not repeat the author suite.
src=D/'O208-check.py';read_paths.append(str(src));tree=ast.parse(src.read_text());node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='reasons');business=f['business_study'];required=ov['complete_claim_predicate']['required_unique_duties'];exec(compile(ast.Module(body=[node],type_ignores=[]),str(src),'exec'))
base=reasons(f);results=[]
def run(name,mut):
 z=copy.deepcopy(f);mut(z)
 z['readout']['protocol']=copy.deepcopy(z['protocol']);z['readout']['protocol_ref']['digest']=dg(z['protocol']);z['readout']['business_readout']['protocol_digest']=dg(z['protocol']['business_protocol'])
 results.append({'case':name,'schema_valid':not errs('O207','MilestoneReadoutV1',z['readout']) and not errs('O207','MilestoneProtocolV1',z['protocol']),'new_refusal_reasons':sorted(set(reasons(z))-set(base)),'actual_pass_claimed':False})
run('business study swapped to draft study with consistent aggregate rehash',lambda z:z['protocol']['business_protocol'].__setitem__('study_ref',copy.deepcopy(z['protocol']['draft_study_ref'])))
run('business nested current dependency stale',lambda z:z['readout']['business_readout']['current_dependency_refs'][0].__setitem__('version','stale'))
run('supported business assertion ref replaced by unresolved exact-looking same-kind ref',lambda z:z['readout']['business_readout']['observations'][0]['accepted_assertion_refs'][0].__setitem__('id','unrelated-assertion'))
run('business metric policy swapped to draft policy with consistent aggregate rehash',lambda z:z['protocol']['business_protocol'].__setitem__('metric_policy_ref',copy.deepcopy(z['protocol']['draft_metric_policy_ref'])))
# The fixture advertises no business threshold rows; descriptive draft is legal, but does not exercise new threshold binding.
report={'scope':'Independent mutations of published refusal oracle and independently composed effective closed schemas; not runtime bypass or actual milestone pass. Unchanged schema imports reused only for changed closure.', 'baseline_reasons':base,'business_threshold_rows':sum(x['duty']=='business' for x in f['protocol']['thresholds']),'cases':results,'inputs':[{'path':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in sorted(set(read_paths))]}
(R/'review/O208-review-probes.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='inputs'},indent=2))
