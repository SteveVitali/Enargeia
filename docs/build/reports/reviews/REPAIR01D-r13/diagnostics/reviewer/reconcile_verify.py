from pathlib import Path
from hashlib import sha256
import json,os,subprocess,shutil
c=Path(__file__).resolve().parents[2]
doc=lambda p:json.loads(p.read_text())
digest=lambda p:sha256(p.read_bytes()).hexdigest()
run=lambda *cmd:subprocess.check_output(cmd,text=True).strip()
assert (c/'release-late').exists()
f=doc(c/'freeze.json');release=doc(c/'phase-release.json')
h=f['head']; assert digest(c/'freeze.json')==release['freeze_sha256']
for p,v in f['evidence_sha256'].items():assert digest(c/p)==v
for p,v in f['file_sha256'].items():assert digest(Path(p))==v
for n in ['coverage','findings']:assert digest(c/(n+'.md'))==f[n+'_sha256']
rows=[l.split('  ',1)[0] for l in (c/'late-inputs.txt').read_text().splitlines()]
for line in (c/'late-inputs.txt').read_text().splitlines():
    name,source = line.split('  ',1)
    p=Path(name)
    assert p.parent.resolve()==c/'late'
    if p.is_symlink():assert p.resolve()==Path(source).resolve()
author=doc(Path(rows[11]));ci=doc(Path(rows[12]))
assert author['head']==ci['head_sha']==release['head']==h
tested=author['tested_product_snapshot']
paths=run('git','diff','--name-only',tested,h).splitlines()
allowed=('docs/adr/','docs/build/pr/','docs/build/runs/','docs/build/reports/reviews/REPAIR01D-r12/')
assert all(p.startswith(allowed) or p in ('docs/build/LEDGER.md','docs/tickets/115d_REPAIR01D__atomic-account-transitions-and-current-registration-reads.md') for p in paths)
pr=json.loads(run('gh','pr','view','37','--json','isDraft,state,headRefOid,baseRefName,url'))
assert pr['headRefOid']==h and pr['isDraft'] and pr['state']=='OPEN'
runid=ci['checks'][0]['run_id']
r=json.loads(run('gh','run','view',runid,'--json','headSha,event,status,conclusion,jobs'))
assert r['headSha']==h and r['event']=='pull_request' and r['status']=='completed' and r['conclusion']=='success'
job,=[j for j in r['jobs'] if j['name']=='check']
assert job['conclusion']=='success' and str(job['databaseId']) in ci['checks'][0]['link']
result=dict(date=run('date','-u','+%FT%TZ'),head=h,tested_snapshot=tested,documentary_differences=len(paths),product_test_config_fixture_source_differences=0,verified_frozen_evidence_files=len(f['evidence_sha256']),verified_product_hashes=len(f['file_sha256']),released_inputs=len(rows),released_bytes=sum(Path(p).stat().st_size for p in rows),ci_run=runid,ci_job=job['databaseId'],ci_link=ci['checks'][0]['link'],conclusion=r['conclusion'],pr=pr)
(c/'reconciliation-check.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
