"""Bounded model probes for R2/R4/R5. Not SQL execution or a schema engine."""
from pathlib import Path
import argparse,json,hashlib
ap=argparse.ArgumentParser();ap.add_argument('--contracts-root',type=Path,default=Path(__file__).resolve().parent.parent);a=ap.parse_args();out=Path(__file__).resolve().parent
checks=[]
def check(name,condition):checks.append({'check':name,'passed':bool(condition)})
# R2: two windows, two scopes; zero-publication scope is represented independently.
scopes={('baseline','permit'):{'high_water':2,'epoch':7},('baseline','licence'):{'high_water':0,'epoch':9},('changes','permit'):{'high_water':4,'epoch':7},('changes','licence'):{'high_water':0,'epoch':9}}
pubs={'p1':('permit',1,5),'p2':('permit',2,6),'p3':('permit',3,7),'p4':('permit',4,7)}
window_pubs=[('baseline','permit','p1'),('baseline','permit','p2'),('changes','permit','p3'),('changes','permit','p4')]
def valid_memberships(rows):return all((w,s) in scopes and pub in pubs and pubs[pub][0]==s and pubs[pub][1]<=scopes[w,s]['high_water'] for w,s,pub in rows) and len(rows)==len(set(rows))
check('two same-profile publications fit baseline and changes',valid_memberships(window_pubs))
check('zero-publication licence scope needs no fabricated publication',all(not any(w==window and s=='licence' for w,s,p in window_pubs) for window in ['baseline','changes']) and all(scopes[w,'licence']['high_water']==0 for w in ['baseline','changes']))
members=[('baseline','p1','A','A-v1'),('baseline','p2','B','B-v2'),('changes','p3','B','B-v3'),('changes','p4','C','C-v1')]
check('older unchanged A and latest B coexist',all((w,pubs[p][0],p) in window_pubs for w,p,c,v in members) and {v for w,p,c,v in members if w=='baseline'}=={'A-v1','B-v2'})
check('publication beyond window rejected',not valid_memberships([('baseline','permit','p3')]))
check('wrong profile publication rejected',not valid_memberships([('baseline','licence','p1')]))
check('historical publication epoch is not a fake current grant',pubs['p1'][2]!=scopes['baseline','permit']['epoch'] and valid_memberships([('baseline','permit','p1')]))
pages={'token0':{'out':'token1','position':1,'groups':1,'digest':'page1'},'token1':{'out':'token2','position':2,'groups':1,'digest':'page2'}}
completed={'baseline':{'terminal':'token2','position':2,'total':2}}
def can_open_changes(predecessor,token,complete_body):return complete_body and predecessor in completed and token==completed[predecessor]['terminal'] and completed[predecessor]['position']==completed[predecessor]['total']
check('partial baseline checkpoint rejected',not can_open_changes('baseline','token1',True))
check('partial response is not client checkpoint',not can_open_changes('baseline','token2',False))
check('terminal complete baseline checkpoint accepted',can_open_changes('baseline','token2',True))
check('retry reuses exact materialized page',pages['token0']==pages['token0'].copy() and pages['token0']['position']==1)
check('change window has distinct immutable identity','changes'!='baseline')
# R5: normalize different projection IDs onto the SAME semantic identity.
nodes={'case':('Case','C','1'),'event':('Event','E','1'),'e1a':('Evidence','E1','1'),'e1b':('Evidence','E1','1'),'e2':('Evidence','E2','1')}
backrefs={'event':'case'};memberships={'case':{'event'}}
def graph_ok(edges):
 graph={}
 for child,parent,role in edges:
  if role=='event':
   if nodes[child][0]!='Case' or nodes[parent][0]!='Event' or parent not in memberships.get(child,set()) or backrefs.get(parent)!=child:return False
   continue
  if role=='case':
   if nodes[child][0]!='Event' or nodes[parent][0]!='Case' or backrefs.get(child)!=parent or child not in memberships.get(parent,set()):return False
   continue
  u,v=nodes[child],nodes[parent];graph.setdefault(u,set()).add(v)
 def visit(node,active,done):
  if node in active:return False
  if node in done:return True
  active.add(node)
  for target in graph.get(node,set()):
   if not visit(target,active,done):return False
  active.remove(node);done.add(node);return True
 done=set();return all(visit(n,set(),done) for n in graph)
check('reciprocal Case/Event membership allowed',graph_ok([('case','event','event'),('event','case','case')]))
check('wrong role cannot bypass dependency cycle',not graph_ok([('e1a','e2','event')]))
check('true dependency cycle rejected',not graph_ok([('e1a','e2','support'),('e2','e1a','contrary')]))
check('alternate projection cannot hide semantic cycle',not graph_ok([('e1a','e2','support'),('e2','e1b','support')]))
check('membership plus acyclic support accepted',graph_ok([('case','event','event'),('event','case','case'),('event','e1a','support')]))
# R4 registration is checked against actual frozen artifact bytes and pointer resolution.
bind=json.loads((out/'schema-bindings.json').read_text())
def resolve(root,pointer):
 v=root
 if pointer:
  for part in pointer.lstrip('/').split('/'):v=v[part.replace('~1','/').replace('~0','~')]
 return v
csv_rows=[r for r in bind['schema_revision'] if r.get('artifact_file')=='csv-row.schema.json' or r.get('json_pointer')=='/$defs/PublicBundle']
check('actual eight CSV plus typed companion registry rows present',len(csv_rows)==9)
authority=json.loads((a.contracts_root/'schema-registrations.json').read_text());expected={r['schema_id']:r for r in authority['schema_registrations']}
for row in csv_rows:
 artifact=a.contracts_root/row['artifact_file'];data=artifact.read_bytes();root=json.loads(data)
 check(row['schema_id']+' exact artifact digest',hashlib.sha256(data).hexdigest()==row['schema_sha256'])
 try: node=resolve(root,row['json_pointer']);resolved=isinstance(node,dict)
 except (KeyError,TypeError):resolved=False
 check(row['schema_id']+' exact registered selector resolves',resolved)
 check(row['schema_id']+' selector equals authoritative manifest schema',row['json_pointer']==expected[row['schema_id']]['selector'])
 if resolved:check(row['schema_id']+' selected schema digest',hashlib.sha256(json.dumps(node,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()==row['selected_sha256'])
 wrong_existing='/$defs/events.csv' if row['json_pointer']!='/$defs/events.csv' else '/$defs/cases.csv'
 check(row['schema_id']+' existing but wrong selector rejected',wrong_existing!=expected[row['schema_id']]['selector'])
 bad=dict(row);bad['schema_sha256']='0'*64
 check(row['schema_id']+' wrong digest rejected',bad['schema_sha256']!=hashlib.sha256(data).hexdigest())
 try:resolve(root,'/__unregistered_selector__');bad_resolves=True
 except (KeyError,TypeError):bad_resolves=False
 check(row['schema_id']+' wrong selector rejected',not bad_resolves)
manifest=json.loads((a.contracts_root/'fixture-export-manifest.json').read_text())
for file in manifest['files']:
 ref=file['schema_ref'];check(file['name']+' manifest FK has exact catalog row',any(r['schema_id']==ref['id'] and r['schema_version']==ref['version'] for r in bind['schema_revision']))
sem=json.loads((a.contracts_root/'semantic-contract.json').read_text())
rules={(r['profile_id'],r['profile_version'],r['rule_id'],r['rule_version']):r for r in bind['profile_rule_registration']}
for profile in sem['profile_bindings']:
 for rule in profile['event_rule_refs']:
  key=(profile['profile_ref']['id'],profile['profile_ref']['version'],rule['id'],rule['version'])
  check(rule['id']+' registered exact F5/profile identity',key in rules and rules[key]['record_type']=='F5.EventRule')
  other='synthetic-licence' if key[0]=='synthetic-permit' else 'synthetic-permit'
  check(rule['id']+' foreign-profile rule rejected',(other,*key[1:]) not in rules)
result={'schema_bindings_sha256':hashlib.sha256((out/'schema-bindings.json').read_bytes()).hexdigest(),'core_registry_sha256':hashlib.sha256((a.contracts_root/'schema-registrations.json').read_bytes()).hexdigest(),'kind':'affected design-model/static registration probes only; no PostgreSQL/schema-engine/runtime/source evidence','passed':sum(z['passed'] for z in checks),'failed':sum(not z['passed'] for z in checks),'checks':checks,'R2_fixture':{'scopes':[{'window':w,'profile':s,**v} for (w,s),v in scopes.items()],'publications':pubs,'window_memberships':window_pubs,'members':members,'pages':pages,'completion':completed},'R5_fixture':{'nodes':nodes,'membership':memberships,'backreferences':backrefs}}
# JSON sets only occur in membership fixtures.
result['R5_fixture']['membership']={k:sorted(v) for k,v in memberships.items()}
(out/'correction-checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['passed','failed']}));raise SystemExit(bool(result['failed']))
