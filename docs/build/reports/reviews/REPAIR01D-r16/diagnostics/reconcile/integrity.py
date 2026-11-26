from pathlib import Path
import json,hashlib,subprocess
c=Path(__file__).resolve().parents[2];repo=Path.cwd()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
j=lambda filename:json.loads((c/filename).read_bytes())
f=j('freeze.json');r=j('phase-release.json');assert r['freeze_sha256']==sha(c/'freeze.json')
for name,digest in f['evidence_sha256'].items():assert sha(c/name)==digest
for name,key in [('findings.md','findings_sha256'),('coverage.md','coverage_sha256')]:assert sha(c/name)==f[key]
for name,digest in f['file_sha256'].items():assert sha(repo/name)==digest
paths=[Path(line.split('  ',1)[0]) for line in (c/'late-inputs.txt').read_text().splitlines()]
assert len(paths)==len(set(paths))==23
late_hashes={k.name:sha(k) for k in paths};prev=j('late/012.txt')
for k,ref in [('009.txt','findings_sha256'),('010.txt','coverage_sha256'),('011.txt','reconciliation_sha256')]:assert late_hashes[k]==prev[ref]
auth=j('late/007.txt');head=f['head'];snapshot=auth['product_test_snapshot'];assert auth['head']==head==r['head']==j('late/008.txt')['head_sha']
modified=subprocess.check_output(['git','diff','--name-only',snapshot,head],text=True).splitlines()
assert len(modified)==72 and all(p in ('docs/build/pr/REPAIR01D.md','docs/build/runs/REPAIR01D.md','docs/adr/ADR-057-module-recovery-and-native-password-entry.md','docs/adr/README.md','docs/build/LEDGER.md','docs/tickets/115d_REPAIR01D__atomic-account-transitions-and-current-registration-reads.md') or p.startswith('docs/build/reports/reviews/REPAIR01D-r15/') for p in modified)
assert not subprocess.check_output(['git','status','--porcelain','-uno'])
rows=[line.split('|') for line in (c/'late/006.txt').read_text().splitlines() if line.startswith('| D-')]
assert ''.join('| '+' | '.join(x.strip() for x in row[1:6])+' |\n' for row in rows)==(c/'early/088.txt').read_text()
value=dict(tested=snapshot,head=head,only_documentary_differences=len(modified),verified_frozen_evidence=len(f['evidence_sha256']),verified_product_files=len(f['file_sha256']),late_sha256=late_hashes,previous_findings_coverage_reconciliation_verified=True,conserved_deferral_rows=len(rows))
out=Path(__file__).parent/'integrity.json';out.write_text(json.dumps(value,indent=2)+'\n')
print(snapshot,head,len(modified),len(paths),len(rows))
