from pathlib import Path
import hashlib,json,subprocess
c=Path('/private/tmp/enargeia-admin01a1-final-integration-20261120T112408Z');d=c/'diagnostics/integration';w=d/'worktree';a=json.loads((c/'admission.json').read_bytes());h=a['head'];pinned=a['base']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
def rows(p):return json.loads(p.read_bytes())
reports=[]
for root in (Path('docs/build/reports/reviews/REPAIR01D-full-r1'),Path('/tmp/enargeia-repair01d-whole-audit-20261120T064347Z')):
 f=rows(root/'freeze.json');hb=rows(root/'handback.json')
 assert sha(root/'findings.md')==f['findings_sha256'] and sha(root/'coverage.md')==f['coverage_sha256']
 for n,x in f['evidence_sha256'].items():assert sha(root/n)==x,n
 for n,x in f['file_sha256'].items():assert hashlib.sha256(subprocess.check_output(['git','show',f['head']+':'+n])).hexdigest()==x
 late=hb.get('late_evidence_sha256',hb.get('late_evidence',{}))
 for n,x in late.items():
  possibles=[root/n,*[root/'diagnostics'/sub/n for sub in ('locked','auditor','reviewer','independent','reconciliation')]]
  matches=[p for p in possibles if p.is_file()]
  assert matches and all(sha(p)==x for p in matches),n
 reports.append(dict(role=root.name,head=f['head'],frozen=len(f['evidence_sha256']),late=len(late),freeze=sha(root/'freeze.json')))
b=Path('docs/build/reports/reviews/ADMIN01A1-blind-audit');f=rows(b/'freeze.json');rel=rows(b/'phase-release.json')
assert rel['freeze_sha256']==sha(b/'freeze.json') and rel['date']>f['date'] and rel['head']==f['head']
assert git('diff','--name-only',pinned,h,'--','docs/design','docs/research','uv.lock')==''
assert sha(w/'docs/tickets/DEFERRALS.md')==sha(c/'early/226.txt')
pr=json.loads(subprocess.check_output(['gh','pr','view','37','--json','headRefOid,isDraft,body']));assert pr['headRefOid']==h and pr['isDraft']
overlay=rows(w/'docs/build/planning/v09/admin01a-split/requirement-owner-overlay.json')['proposed_owner_by_id'];found=[key for key in overlay if key in pr['body']];assert set(found)==set(overlay)
prog=next(Path('/tmp/enargeia-repair01d-whole-audit-20261120T064347Z/diagnostics/auditor').rglob('test_replacement_seam.py'))
assert sha(prog)==next(x for n,x in rows(Path('/tmp/enargeia-repair01d-whole-audit-20261120T064347Z/freeze.json'))['evidence_sha256'].items() if n.endswith('/test_replacement_seam.py'))
def loc(n):return git('rev-parse',h+':'+n)
front=['frontend/tests/shell.spec.ts','frontend/src/client.ts','frontend/src/index.tsx','frontend/src/account.ts','frontend/src/workbench.css','frontend/package-lock.json','frontend/playwright.config.ts','tests/engine/admin/admin01a1/browser_fixture.py','tests/engine/admin/admin01a1/conftest.py','tests/engine/admin/admin01a1/test_mount.py','engine/admin/admin01a1/urls.py','engine/admin/admin01a1/accounts.py','engine/admin/admin01a1/reader.py','engine/foundation/fund03/identity.py']
r=dict(head=h,pr_owner_stamps=found,deferrals_sha256=sha(c/'early/226.txt'),historical_reviews=reports,F036_freeze=f['date'],F036_late_release=rel['date'],historical_intact_rotation_program=str(prog),rotation_sha256=sha(prog),input_git_blobs={n:loc(n) for n in front},worktree_tree=git('-C',str(w),'rev-parse','HEAD^{tree}'))
(d/'readback.json').write_text(json.dumps(r,indent=2)+'\n');print(len(found),reports)
