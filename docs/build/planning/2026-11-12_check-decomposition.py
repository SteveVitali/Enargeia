import csv, hashlib, json, re, subprocess, sys
from pathlib import Path
root=Path('/Users/stevenvitali/Enargeia'); candidate=Path(sys.argv[1]); output=Path(sys.argv[2])
load=lambda p:json.loads(p.read_text())
idx=load(root/'docs/research/O3_artifacts/P01_packet_index.json')
plan=load(candidate/'docs/build/planning/ticket-plan.json'); chain=load(candidate/'docs/build/planning/chain.json')
routing=load(candidate/'docs/build/planning/requirement-routing.json'); duties=load(candidate/'docs/build/planning/obligation-routing.json'); budgets=load(candidate/'docs/build/planning/context-budgets.json')
manifest=(candidate/'docs/tickets/00_MANIFEST.md').read_text()
issues=[]; checks={}
def check(name,ok,detail=None):
 checks[name]={'pass':bool(ok),'detail':detail}
 if not ok:issues.append(name)
originals={x['req_id']:x for x in idx['requirement_landings']}; rows=[]
for line in manifest.splitlines():
 c=[x.strip().strip('`') for x in line.strip('|').split('|')]
 if line.startswith('|') and re.fullmatch(r'REQ-[A-Z]+-[0-9]+',c[0]):rows.append(c)
check('literal_requirement_index',len(rows)==len(originals) and {r[0] for r in rows}==set(originals),{'actual':len(rows),'expected':len(originals)})
check('unique_requirement_rows',len({r[0] for r in rows})==len(rows))
route={x['req_id']:x for x in routing}; owners={x['id']:x for x in plan}; ids={x['id'] for x in chain}
check('routing_preserves_original_landings',set(route)==set(originals) and all(route[k]['original_landing']==v for k,v in originals.items()))
check('original_layers_preserved',all(route[k]['required_layers']==v['original_registered_layers'] for k,v in originals.items()))
check('definition_resolutions_preserved',all(route[k]['definition_resolutions']==[x for x in idx['requirement_definition_resolutions'] if x['req_id']==k] for k in originals))
check('literal_owners_match_routing',all(r[1]==route[r[0]]['accountable_owner'] for r in rows))
stamps={}
for t in plan:
 for r in t['req']:stamps.setdefault(r,[]).append(t['id'])
selected={k for k,v in originals.items() if v['disposition'].startswith('selected')}
check('selected_single_owner',set(stamps)==selected and all(len(v)==1 and v[0]==route[k]['accountable_owner'] for k,v in stamps.items()),{'selected':len(selected),'conditional':len(originals)-len(selected)})
check('conditional_phase_and_trigger',all(route[k]['accountable_owner'].startswith('deferred(') and route[k]['activation_trigger'].strip() for k in set(originals)-selected))
check('all_outline_objects_preserved',[x['original_landing'] for x in duties['outline']]==idx['outline_landings'],len(duties['outline']))
for key,orig in [('findings','finding_dispositions'),('decision_landings','decision_landings'),('source_catalog','source_catalog'),('reserved_unused','reserved_unused'),('shared_landing_rules','shared_landing_rules'),('original_packet_duties','original_packet_duties'),('observations_index_historical','observation_landings')]:check(key+'_preserved',duties[key]==idx[orig])
with (root/'docs/planning/registers/observation-obligations.csv').open() as f:obs=list(csv.DictReader(f))
check('current_observation_rows_preserved',duties['observations_current']==obs,len(obs))
check('rc_routes_complete',{r['id'] for r in duties['RC']}=={'RC-1','RC-2','RC-3','RC-4'})
check('ac_packet_identity',hashlib.sha256((root/idx['original_packet_duties']['path']).read_bytes()).hexdigest()==idx['original_packet_duties']['sha256'])
acids=set(re.findall(r'AC-A2-[0-9]+',(root/idx['original_packet_duties']['path']).read_text()))
check('ac_packet_routes_complete',{x['id'] for x in duties['packet_acceptance_landings']}==acids,len(acids))
check('chain_unique_ids_and_files',len(ids)==len(chain) and len({r['file'] for r in chain})==len(chain))
order={r['id']:i for i,r in enumerate(chain)}
backward=[];run_contracts=[];skeletons=[]
for row in chain:
 text=(candidate/'docs/tickets'/row['file']).read_text()
 deps=re.search(r'^- \*\*Depends on:\*\* (.*)',text,re.M)
 if deps:
  for dep in (name for name in ids if re.search(r'(?<![A-Za-z0-9.])'+re.escape(name)+r'(?![A-Za-z0-9.])',deps.group(1))):
   if dep in order and order[dep]>=order[row['id']]:backward.append((row['id'],dep))
 if row['kind']=='ticket':
  selected_budget=re.findall(r'context-budgets\.json` exact `([^`]+)` object',text)
  check('context_selector_'+row['id'],selected_budget==[row['id']],selected_budget)
 if row['kind']=='skeleton':skeletons.append(row['id']);check('skeleton_'+row['id'],not re.search(r'^- \*\*Run:',text,re.M) and 'Skeleton only' in text)
 if row['kind'] in ['ticket','capstone','reconcile','docs']:run_contracts.append(row['id']);check('run_header_'+row['id'],bool(re.search(r'^- \*\*Run:',text,re.M)) and 'Production mutations:' in text and 'Size budget:' in text)
check('backward_dependencies',not backward,backward)
expected=['CAP.1','CAP.2','CAP.3','GATE-ACCEPT','REC.1','REC.2','REC.3','DOC.1','DOC.2'];check('full_tail_order',[r['id'] for r in chain if r['id'] in expected]==expected)
for tid in expected:
 row=next(r for r in chain if r['id']==tid);text=(candidate/'docs/tickets'/row['file']).read_text();check('current_state_tail_'+tid,all(x in text for x in ['live-read','read_at','sha256','24 h']))
check('ordinary_context_estimates',all(t['id'] in budgets and budgets[t['id']]['total_estimate_tokens']<=40000 for t in plan),{'max_total_estimate':max(budgets[t['id']]['total_estimate_tokens'] for t in plan),'ordinary_tickets':len(plan)})
report={'recorded_at':subprocess.check_output(['date','-u','+%FT%TZ'],text=True).strip(),'candidate':str(candidate),'scope':'Deterministic conservation/ownership/dependency/template checks; not semantic assurance, source permission or runtime evidence.','checks':checks,'violations':issues,'exit':1 if issues else 0,'chain_rows':len(chain),'engineering_tickets':len(plan),'tail_ordinary':8,'skeletons':skeletons}
output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'exit':report['exit'],'violations':issues,'engineering_tickets':len(plan),'chain_rows':len(chain),'report':str(output)}));sys.exit(report['exit'])
