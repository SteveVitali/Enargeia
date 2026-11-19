from pathlib import Path
import subprocess,json,hashlib,math,tiktoken
r=Path(__file__).resolve().parents[5];out=r/'docs/build/planning/v09/code-organization/fit.json'
e=[tiktoken.get_encoding(n) for n in ('cl100k_base','o200k_base')]
paths=subprocess.check_output(['git','ls-files','engine','frontend','tests','tools','.github','pyproject.toml','.gitignore','.node-version','.python-version','uv.lock','Makefile','AGENTS.md','README.md','docs/build/planning/v09/worker-context.md','docs/build/planning/v09/SETUP.md','docs/build/planning/v09/build-authorization-2026-11-16.md','docs/tickets/DEFERRALS.md','docs/adr'],cwd=r,text=True).splitlines()
paths+=['docs/build/planning/v09/code-organization/directive.md','docs/build/planning/v09/code-organization/contract-candidate.md']
items=[];classified=[];test_items=[]
for p in sorted(set(paths)):
 b=(r/p).read_bytes()
 if p.endswith('.sql') or p in ('engine/foundation/fund04/schemas.json','frontend/package-lock.json','uv.lock') or p.endswith('wire.generated.ts'):
  classified.append(dict(path=p,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),read='inventory and loader/generator/packaging audit; pinned/generated content, not handwritten code'))
  continue
 s=b.decode();counts=[len(x.encode(s,disallowed_special=())) for x in e]
 entry=dict(path=p,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),tokens=counts,charged=max(counts))
 if p.startswith(('tests/','frontend/tests/')):test_items.append(entry)
 else:items.append(entry)
skills=['implement-spec','build-memory','decompose-spec']
for skill in skills:
 p=Path('/Users/stevenvitali/agent-skills/skills')/skill/'SKILL.md';b=p.read_bytes();counts=[len(x.encode(b.decode(),disallowed_special=())) for x in e];items.append(dict(path=str(p),bytes=len(b),tokens=counts,charged=max(counts)))
measured=sum(i['charged'] for i in items)
allow={'full_record_rules_and_referenced_skill_files':25000,'source_section_and_resource_integration_analysis':35000,'inventory_graphs_findings_target_layout':40000,'corrective_contracts_and_sizing':35000,'self_review_gap_analysis_and_repairs':25000,'tests_ci_and_closeout':20000,'system_tools_and_growth':15000,'full_test_audit_report':15000,'direct_tests_representatives_and_finding_contexts':45000}
base=measured+sum(allow.values());total=math.ceil(base*1.08)
x=dict(at=subprocess.check_output(['date','-u','+%Y-%m-%dT%H:%M:%SZ'],text=True).strip(),head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=r,text=True).strip(),method='Main integration role: full handwritten production/frontend source and current instructions/ADRs; separate preceding test auditor reads all handwritten tests, with100k reserve for production context/recovery/analysis/report; main worker charges60k for its complete report and direct test reading, per-input maximum cl100k_base/o200k_base; generated/pinned data classified with owning integration paths still audited; additional source/skill/tool/work reserves and eight percent margin. Re-measure exact final A1 sources before dispatch. This is review execution sizing, not semantic assurance.',items=items,test_auditor_items=test_items,test_auditor_full_run_estimate=math.ceil((sum(i['charged'] for i in test_items)+100000)*1.08),classified_assets=classified,measured=measured,allowances=allow,margin8=total-base,total=total,ceiling=700000,admitted=total<700000 and math.ceil((sum(i['charged'] for i in test_items)+100000)*1.08)<700000,independent_review='Separate fresh role; never added to author context. Its actual closure requires its own preflight.')
out.write_text(json.dumps(x,indent=2)+'\n');print(json.dumps({k:x[k] for k in ('measured','allowances','total','test_auditor_full_run_estimate','admitted')}))
