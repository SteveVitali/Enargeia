from pathlib import Path
import json,hashlib,re
REPO=Path('/Users/stevenvitali/Enargeia');ROOT=Path('/tmp/enargeia-platform-assembled-20261112');PRE='docs/design/platform_v0_4/'
ix=json.loads((ROOT/PRE/'packet-index.json').read_text());issues=[];checks=[]
def check(name,ok,detail=None):
 checks.append({'check':name,'passed':bool(ok),'detail':detail})
 if not ok: issues.append(name)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ptr(obj,sel):
 if sel in ['', '#']:return obj
 sel=sel.removeprefix('#')
 if not sel.startswith('/'):
  def anchors(x):
   if isinstance(x,dict):
    if x.get('$anchor')==sel:return x
    for v in x.values():
     a=anchors(v)
     if a is not None:return a
   if isinstance(x,list):
    for v in x:
     a=anchors(v)
     if a is not None:return a
   return None
  a=anchors(obj)
  if a is None:raise KeyError(sel)
  return a
 for bit in sel[1:].split('/'):
  k=bit.replace('~1','/').replace('~0','~');obj=obj[int(k)] if isinstance(obj,list) else obj[k]
 return obj
registry={};docs={}
old=json.loads((REPO/ix['inherited_registry']['path']).read_text())
for row in old['schema_resolution']:
 obj=ptr(json.loads((REPO/row['path']).read_text()),row['selector']);registry[row['schema_uri']]=obj
for row in ix['active_successors']:
 p=ROOT/row['path'];check('hash:'+row['path'],sha(p)==row['sha256'])
 if p.suffix=='.json':
  obj=json.loads(p.read_text());docs[row['path']]=obj
  if isinstance(obj,dict) and '$id' in obj:
   check('unique-schema-uri:'+obj['$id'],obj['$id'] not in registry);registry[obj['$id']]=obj
refcount=0
for path,obj in docs.items():
 if not any(r['path']==path and r['normative'] for r in ix['active_successors']):continue
 def walk(x,base):
  global refcount
  if isinstance(x,dict):
   if '$id' in x:base=x['$id'];registry.setdefault(base,x)
   if '$ref' in x:
    ref=x['$ref'];rid,_,frag=ref.partition('#')
    try:
     if not rid:target=registry.get(base,obj)
     elif rid in registry:target=registry[rid]
     else:
      candidate=str(Path(path).parent/rid)
      target=docs[candidate]
     ptr(target,frag);refcount+=1
    except (KeyError,ValueError,TypeError,IndexError):check('unresolved-ref:'+path+':'+ref,False)
   for v in x.values():walk(v,base)
  elif isinstance(x,list):
   for v in x:walk(v,base)
 walk(obj,obj.get('$id',path) if isinstance(obj,dict) else path)
check('new-normative-ref-closure',not any(i.startswith('unresolved-ref:') for i in issues),{'resolved_refs':refcount})
oldbytes=(REPO/'docs/2_canonical_design_spec.md').read_bytes();newbytes=(ROOT/'docs/2_canonical_design_spec_v0.4_draft.md').read_bytes();marker=b'<a id="appendix-a"></a>'
check('old-canonical-unchanged',sha(REPO/'docs/2_canonical_design_spec.md')=='649b3f168604b7d32477bfdfb42c2ee6b5ea420c50aac208e56c340cf5842156')
check('original-appendices-byte-identical',oldbytes[oldbytes.index(marker):]==newbytes[newbytes.index(marker):])
check('original-112-requirement-anchor-identity',set(re.findall(rb'<a id="(req-[^"]+)"',oldbytes))==set(re.findall(rb'<a id="(req-[^"]+)"',newbytes)))
impact=docs[PRE+'scope-impact.json']
check('original-112-full-landings-preserved',[r['original_landing'] for r in impact['conservation']['requirements']]==old['requirement_landings'])
check('all59-impact-rows-retained',len(impact['chain_rows'])==59)
check('no-new-requirement-reservations',ix['new_requirement_ids']==[])
check('no-new-tickets',ix['new_tickets']==[])
# New local links in narrative body; inherited appendix links rely on unchanged assurance.
body=newbytes[:newbytes.index(marker)].decode();missing=[]
for link in re.findall(r'\]\(([^)]+)\)',body):
 if link.startswith(('http','#','mailto:')):continue
 part=link.split('#')[0];target=Path('docs')/part
 if str(target) not in [r['path'] for r in ix['active_successors']] and str(target) not in [PRE+'packet-index.json',PRE+'handoff.md'] and not (REPO/target).is_file():missing.append(str(target))
check('narrative-local-link-closure',not missing,missing)
report={'status':'PASS' if not issues else 'FAIL','checks':len(checks),'issues':issues,'results':checks,'assurance':'Exact bytes, JSON parse, declared schema reference/selector closure and structural conservation only; not a standards-engine, SQL grammar/runtime, mounted/source/human/public/economic pass. Baseline98 pins checked separately and unchanged accepted upstream assurance reused.'}
out=ROOT/PRE/'integration-validation.json';out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'status':report['status'],'checks':len(checks),'resolved_refs':refcount,'issues':issues}));raise SystemExit(bool(issues))
