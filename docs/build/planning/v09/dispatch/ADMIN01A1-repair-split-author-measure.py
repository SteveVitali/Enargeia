from pathlib import Path
import subprocess,json,hashlib,math,tiktoken,sys
root=Path('/Users/stevenvitali/Enargeia');ctl=Path(Path('/tmp/enargeia-admin01a1-repair-split-author-control.path').read_text().strip());enc=[tiktoken.get_encoding(n) for n in ['cl100k_base','o200k_base']]
sys.path.insert(0,str(root/'docs/build/planning/v09/admin01a-split'))
import inputs as i,current_inputs as c,registry_inputs as r,smaller_inputs as s
items=[];seen=set();views={}
def add(name,b):
 if name in seen:return
 seen.add(name);b=b if isinstance(b,bytes) else b.encode();t=[len(e.encode(b.decode(),disallowed_special=())) for e in enc];items.append(dict(source=name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),token_counts=t,charged=max(t)))
def file(p):p=Path(p);add(str(p.relative_to(root)) if p.is_relative_to(root) else str(p),p.read_bytes())
def view(name,value):
 b=value if isinstance(value,str) else r.raw(value);views[name]=b;add('scoped source view: '+name,b)
for p in ['AGENTS.md','docs/build/planning/v09/SETUP.md','docs/build/planning/v09/build-authorization-2026-11-16.md','docs/build/planning/v09/worker-context.md','docs/tickets/DEFERRALS.md','docs/tickets/00_MANIFEST.md','docs/build/LEDGER.md','docs/build/BUILD_INDEX.md','docs/build/BACKLOG.csv','docs/build/planning/v09/DEVIN_HANDOFF.md']:
 if (root/p).exists():file(root/p)
for pattern in ['115_ADMIN01A__*.md','115a_ADMIN01A1__*.md','115b_ADMIN01A2__*.md','115c_CODEORG01__*.md']:
 for p in (root/'docs/tickets').glob(pattern):file(p)
for p in ['account-flow.md','reference-variants.md','inputs.py','current_inputs.py','registry_inputs.py','smaller_inputs.py']:
 file(root/'docs/build/planning/v09/admin01a-split'/p)
for p in ['normative.json','prose.md']:file(root/i.PACKET/p)
for k in ['requirements.json','requirements-owner.json']:view(k,i.requirements('A1',k))
view('contribution-A1',i.contribution_clauses('A1'))
for k,v in s.account_clauses().items():view('account '+k,v)
view('all seven account shapes',s.account_shapes(s.ACCOUNT_OPS))
sem=r.semantic_registration()
for k in ['http_source_associations_and_interpreted_rules','bootstrap']:view(k,sem[k])
for path,heads in [(r.DESIGN/'10_admin_api.md',('4. Permission and current-state model','17. Grouped review correction: actual editable and inspectable domains')),(r.DESIGN/'E201-corrections.md',('R3 — capability discovery equality','R4 — exact permission and independence closure'))]:view(str(path),c.select(path,heads))
# The full original association table remains untouched and conserved by each implementation's
# source oracle and by the whole-A1 audit. Planning does not reinterpret any opaque domain field.
for prefix in ['engine/foundation/fund03','engine/admin/admin01a1','frontend/src','tests/engine/foundation/fund03','tests/engine/admin/admin01a1']:
 for name in subprocess.check_output(['git','ls-files',prefix],text=True).splitlines():
  if name.endswith(('.py','.ts','.tsx','.css')):file(root/name)
for name in ['frontend/tests/client.test.ts','frontend/tests/shell.spec.ts','tests/conftest.py','tests/test_harness_config.py','Makefile','pyproject.toml','.github/workflows/ci.yml','frontend/package.json','engine/foundation/amend01/installer.py','engine/foundation/fund04/evaluate.py']:file(root/name)
for n in ['008','035','036','037','038','039','040']:
 for p in (root/'docs/adr').glob('ADR-'+n+'-*'):file(p)
review=root/'docs/build/reports/reviews/ADMIN01A1-r6'
for name in ['original-findings.md','coverage.md','review.md','reconciliation.md','coordinator.md','coordinator-custody.json','verification-summary.json','artifacts.json']:file(review/name)
for name in ['pending-preflight','owner-boundaries','late-scope','diagnostic-lifetime','transport-disposal','session-preparation','invalid-proof-shape','fixed-reset-plan']:
 file(review/(name+'.log'))
 for p in (review/'reviewer-probes').glob(name+'.*'):file(p)
for p in (root/'docs/build/reports/repairs/ADMIN01A1-r5-preflight').iterdir():
 if p.is_file() and p.name!='read-accounting.json':file(p)
for p in [root/'docs/build/planning/v09/dispatch/ADMIN01A1-repair-split-accounting-view.py',root/'docs/build/planning/v09/dispatch/ADMIN01A1-repair-split-accounting-view.json']:file(p)
for p in ['/Users/stevenvitali/agent-skills/skills/decompose-spec/SKILL.md','/Users/stevenvitali/agent-skills/skills/build-memory/templates/ticket.md','/Users/stevenvitali/agent-skills/skills/build-memory/layout.md']:file(Path(p))
# Add actual planning prompt, relevant current digest, and relevant Q headings with follow-up reserve.
file(ctl/'prompt.md');file(root/'docs/build/reports/digests/2026-11-19.md');file(root/'docs/build/planning/v09/dispatch/ADMIN01A1-repair-split-author-measure.py')
q=(root/'docs/research-ledger.md').read_text();view('research-ledger section headings (locate Q only)', '\n'.join(l for l in q.splitlines() if l.startswith('#')))
for name,b in views.items():
 p=ctl/'source-views'/((hashlib.sha256(name.encode()).hexdigest()[:12])+'.txt');p.parent.mkdir(exist_ok=True);p.write_text(b)
measured=sum(x['charged'] for x in items);allowances=120000;discovery=20000;margin=math.ceil((measured+allowances+discovery)*.08);total=measured+allowances+discovery+margin
j=dict(at=subprocess.check_output(['date','-u','+%Y-%m-%dT%H:%M:%SZ'],text=True).strip(),harness='codex-desktop/model-not-exposed/coordinator',role='scoped repair split author, no product execution',head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),inputs=items,measured_input=measured,planning_and_harness_reserve=allowances,discovery_reserve=discovery,margin8=margin,total=total,ceiling=700000,admitted=total<700000,actual_window_attestation_pending=True,method='Exact scoped phase0 planning closure: whole governing parent contracts, recovery, original six-defect account/read/current-control source views, all affected owner files and adjacent tests, current six-defect reports/probes, complete fit accounting view, applicable ADRs and immutable planning skill/layout/template. No product testing/implementation in this role. Opaque unrelated domain registry values are not interpreted; each future code ticket still conserves all source associations and whole-A1 blind audit remains mandatory. Original broad698345 estimate superseded by this explicit dependency closure.120k planning/harness/reread/measurement/handoff reserve plus20k source-discovery reserve and8percent margin; neither reserve licenses omitted scope.')
for p in [ctl/'admission.json',root/'docs/build/planning/v09/dispatch/ADMIN01A1-repair-split-author-admission.json']:p.write_text(json.dumps(j,indent=2)+'\n')
print(json.dumps({k:j[k] for k in ['measured_input','planning_and_harness_reserve','discovery_reserve','margin8','total','admitted']}))
