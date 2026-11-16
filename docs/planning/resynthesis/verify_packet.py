"""Qualified static checks of the explicit v0.5 packet. No traversal/network.

This is documentation verification, not product implementation or a standards
engine/SQL execution/browser/source/human proof. Exact paths come from the packet.
"""
from pathlib import Path
import json, hashlib, re, datetime, sys

ROOT=Path('/Users/stevenvitali/Enargeia')
OUT=ROOT/'docs/design/platform_v0_5'
packet=json.loads((OUT/'packet-index.json').read_text())
failures=[]; checks={}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def check(name, ok, detail=None):
    checks[name]={'pass':bool(ok),'detail':detail}
    if not ok:failures.append(name)
def pointer(obj, p):
    if not p:return obj
    for token in p.lstrip('/').split('/'):
        token=token.replace('~1','/').replace('~0','~')
        obj=obj[int(token)] if isinstance(obj,list) else obj[token]
    return obj

entries=packet['inherited']+packet['retained_platform']+packet['new_companions']
pin_errors=[]
for e in entries+[packet['canonical']]:
    actual=sha(ROOT/e['path'])
    if actual!=e['sha256']:pin_errors.append({'path':e['path'],'expected':e['sha256'],'actual':actual})
check('exact_packet_pins',not pin_errors,pin_errors)
spec=ROOT/packet['canonical']['path'];text=spec.read_text();body=text.split('## Appendix A.')[0]
check('all_main_sections_once',re.findall(r'^## (\d+)\.',body,re.M)==[str(i) for i in range(26)])
req=json.loads((OUT/'requirement-contracts.json').read_text())
known={r['req_id'] for r in req['requirements']};found=set(re.findall(r'REQ-[A-Z]+-\d{4}',body))
check('requirement_identity_and_body_landings',len(known)==112 and found==known,{'missing':sorted(known-found),'unknown':sorted(found-known)})
original_errors=[]
for key,d in req['definitions'].items():
    p=ROOT/d['path'];source=p.read_text()
    if d['selector'].startswith('/'):
        selected=pointer(json.loads(source),d['selector'])
    else:
        start=source.index(d['selector']);end=source.find('\n## ',start+1);selected=source[start:end if end>=0 else len(source)]
    if selected!=d['selected_original'] or sha(p)!=d['artifact_sha256']:original_errors.append(key)
check('full_original_requirement_definitions',not original_errors,{'definitions':len(req['definitions']),'errors':original_errors})
obl=json.loads((OUT/'obligation-contracts.json').read_text());old=json.loads((ROOT/'docs/research/O3_artifacts/P01_packet_index.json').read_text())
children=json.loads((ROOT/old['source_catalog']['A2']['path']).read_text());by_child={x['id']:x for x in children}
child_errors=[o['outline_id'] for o in obl['outline_landings'] if o['outline_id'] in by_child and o['full_child_definition']!=by_child[o['outline_id']]]
check('full_original_outline_children',not child_errors and len(by_child)==479,child_errors)
actual_counts={'outline':len(obl['outline_landings']),'packet_duties':len(obl['packet_acceptance_duties']),'observations':len(obl['observation_landings']),'reliance_duties':len(obl['rc_original_rows']),'historical_findings':len(obl['finding_dispositions']),'reserved_ranges':len(obl['reserved_unused'])}
check('original_obligation_sets',all(actual_counts[k]==packet['conservation'][k] for k in actual_counts),actual_counts)

# Resolve every new JSON $ref against exact local registered schemas. No remote
# retrieval, permissive fallback or claim of JSON Schema semantic validation.
registry={};documents={}
for e in packet['retained_platform']+packet['new_companions']:
    if e['path'].endswith('.json'):
        j=json.loads((ROOT/e['path']).read_text());documents[e['path']]=j
        if isinstance(j,dict) and '$id' in j:registry[j['$id']]=(e['path'],j)
for r in packet.get('schema_resolution',[]):
    if r.get('schema_uri') and r.get('selector','').startswith('/'):
        j=json.loads((ROOT/r['path']).read_text());registry.setdefault(r['schema_uri'],(r['path'],pointer(j,r['selector'])))
ref_errors=[];ref_count=0
def walk(v,f,at=''):
    global ref_count
    if isinstance(v,dict):
        for k,x in v.items():
            if k=='$ref':
                ref_count+=1;base,_,fragment=x.partition('#')
                try:
                    target=documents[f] if not base else registry[base][1]
                    pointer(target,fragment)
                except (KeyError,IndexError,ValueError,TypeError) as ex:ref_errors.append({'file':f,'at':at,'ref':x,'error':str(ex)})
            else:walk(x,f,at+'/'+k)
    elif isinstance(v,list):
        for i,x in enumerate(v):walk(x,f,at+'/'+str(i))
for e in packet['new_companions']:
    if e['path'].endswith('.json') and 'contracts.json' not in e['path']:walk(documents[e['path']],e['path'])
check('new_json_reference_resolution',not ref_errors,{'references':ref_count,'errors':ref_errors})

link_errors=[];anchors=set(re.findall(r'<a id="([^"]+)"',text))
for m in re.finditer(r'\[[^\]\n]+\]\(([^)]+)\)',text):
    target=m.group(1);path,_,fragment=target.partition('#')
    if '://' in path or path.startswith('mailto:'):continue
    if not path:
        if fragment.startswith(('s','req-','ol-','obs-')) and fragment not in anchors:link_errors.append(target)
    else:
        path=path[1:-1] if path.startswith('<') and path.endswith('>') else path
        if not (spec.parent/path).is_file():link_errors.append(target)
check('exact_link_targets_and_explicit_anchors',not link_errors,link_errors)
fenced=False;expected=None;table_errors=[]
for line_no,line in enumerate(text.splitlines(),1):
    if line.startswith('```'):fenced=not fenced;expected=None;continue
    if fenced:continue
    if line.startswith('|'):
        n=len(re.split(r'(?<!\\)\|',line)[1:-1])
        if expected is None:expected=n
        elif n!=expected:table_errors.append({'line':line_no,'expected':expected,'actual':n})
    else:expected=None
check('markdown_table_columns',not table_errors,table_errors)

edges=re.findall(r'^\s*(F\d+[A-Z]?)(?:\["[^"\n]*"\])?\s*-->\s*(F\d+[A-Z]?)',body,re.M)
nodes={n for e in edges for n in e};left=set(nodes);order=[]
while left:
    ready=sorted(n for n in left if not any(a in left and b==n for a,b in edges))
    if not ready:break
    order.extend(ready);left-=set(ready)
check('actual_declared_stage_dag',bool(edges) and not left,{'edges':edges,'topological_order':order,'cycle_nodes':sorted(left)})
check('full_tail_current_state_duties',all(x in body for x in ['CAP.1','CAP.2','CAP.3','GATE-ACCEPT','REC.1','REC.2','REC.3','DOC.1','DOC.2','read_at','24 hours','every open stack PR','original root']),None)

# Every current operation catalog must match its actual OpenAPI. Catalogs are
# finite; no runtime handler is asserted by this structural join.
operation_results=[]
for catalog_name,api_name in [('account-operations.json','account.openapi.json'),('discovery-operations.json','discovery.openapi.json')]:
    p=OUT/catalog_name
    if catalog_name not in {Path(e['path']).name for e in packet['new_companions']}:continue
    c=json.loads(p.read_text());a=json.loads((OUT/api_name).read_text());rows=c if isinstance(c,list) else c['operations'];seen=set();errs=[]
    for row in rows:
        try:
            op=a['paths'][row['path']][row['method']]
            assert op['operationId']==row['operation_id']
            if 'success_status' in row:assert str(row['success_status']) in op['responses']
            assert row['operation_id'] not in seen;seen.add(row['operation_id'])
        except (KeyError,AssertionError) as ex:errs.append(row['operation_id'])
    operation_results.append({'catalog':catalog_name,'operations':len(rows),'errors':errs})
check('operation_path_method_id_status_joins',all(not r['errors'] for r in operation_results),operation_results)

binding=json.loads((OUT/'browser-permission-bindings.json').read_text())
binding_errors=[];bound=set()
for row in binding['operations']:
    api=json.loads((OUT/row['openapi']).read_text())
    op=api['paths'][row['path']][row['method']]
    if (op['operationId']!=row['operation_id'] or op['security']!=row['security_alternatives']
        or op['x-browser-request-class']!=row['browser_request_class']):binding_errors.append(row['operation_id'])
    bound.add((row['openapi'],row['path'],row['method']))
expected=set()
for name in ['discovery.openapi.json','account.openapi.json','service.openapi.json']:
    api=json.loads((OUT/name).read_text())
    for path,item in api['paths'].items():
        for method,op in item.items():
            if method in ['get','post','put','delete','patch']:expected.add((name,path,method))
check('all_effective_browser_operation_bindings',not binding_errors and bound==expected and len(bound)==33,{'operations':len(bound),'errors':binding_errors})

service=json.loads((OUT/'service.openapi.json').read_text());service_errors=[]
for source,paths in [('docs/design/G2_artifacts/P01_openapi.json',['/v1/subscription','/v1/subscription/cancel','/v1/usage']),('docs/research/J1_artifacts/P01_openapi.json',['/console/subscription'])]:
    old_api=json.loads((ROOT/source).read_text())
    for path in paths:
        for method,op in old_api['paths'][path].items():
            if method not in ['get','post']:continue
            current=service['paths'][path][method]
            if current.get('requestBody')!=op.get('requestBody') or current['responses']!=op['responses']:service_errors.append(path)
check('inherited_service_body_and_status_preservation',not service_errors,service_errors)

historical={
 'docs/2_canonical_design_spec.md':'649b3f168604b7d32477bfdfb42c2ee6b5ea420c50aac208e56c340cf5842156',
 'docs/research/O3_artifacts/P01_packet_index.json':'a312611294a9cf0cd7bfd3dc9b002635ecd63c7f72fc8329ed4d2a99bdee75b2',
 'docs/2_canonical_design_spec_v0.4_draft.md':'d14b0bf570380553f0cfc515d42e60618010bab3d445f87451eb19f8f8d18994',
 'docs/design/platform_v0_4/packet-index.json':'3fbef6278a8b5fcc323bcb44a324ad5cb095c426b7a2b9a3d8c01ba511f09c98'}
historical_errors=[p for p,h in historical.items() if sha(ROOT/p)!=h]
check('exact_historical_canonical_handoff_and_successor_pins',not historical_errors,{'checked':historical,'errors':historical_errors})

report={'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'canonical_sha256':sha(spec),'packet_index_sha256':sha(OUT/'packet-index.json'),'method':'Exact-file static identity/reference/conservation/operation/Markdown/DAG checks; no traversal or network.','checks':checks,'failures':failures,'not_proved':['Full JSON Schema/OpenAPI standards-engine validation','PostgreSQL grammar/install/transaction/role execution','Mounted browser/provider/current-control runtime','Live source, actual human, public release or empirical commercial outcomes'],'tool_limits':'No PostgreSQL binaries found on command path; offline uv attempt found no cached jsonschema. No network package installation or remote schema lookup performed.'}
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'pass':not failures,'checks':len(checks),'failures':failures,'report':str(OUT/'validation.json')}))
sys.exit(0 if not failures else 1)
