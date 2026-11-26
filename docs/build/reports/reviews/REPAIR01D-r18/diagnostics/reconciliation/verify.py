from pathlib import Path
import hashlib,json,subprocess,shutil
r=Path(__file__).resolve().parent;c=r.parents[1];late=c/'late'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
doc=lambda i:json.loads((late/f'{i:03d}.txt').read_text())
git=lambda *s:subprocess.check_output(['git',*s],text=True).strip()
a=doc(7);ci=doc(8);f=json.loads((c/'freeze.json').read_text());assert (c/'release-late').is_file()
assert sha(c/'freeze.json')==json.loads((c/'phase-release.json').read_bytes())['freeze_sha256']
for p,s in f['evidence_sha256'].items():assert sha(c/p)==s
for p,s in f['file_sha256'].items():assert sha(Path(p))==s
assert sha(c/'coverage.md')==f['coverage_sha256'] and sha(c/'findings.md')==f['findings_sha256']
assert a['head']==git('rev-parse','HEAD')==ci['head_sha']==f['head']
names=git('diff','--name-only',a['product_test_snapshot'],a['head']).splitlines()
assert names==a['documentary_only_differences'] and all(x.startswith(('docs/adr/ADR-059-','docs/adr/README.md','docs/build/LEDGER.md','docs/build/pr/REPAIR01D.md','docs/build/runs/REPAIR01D.md','docs/tickets/115d_REPAIR01D','docs/build/reports/reviews/REPAIR01D-r17/')) for x in names)
# Read receipt inventory mechanically, following the named handback's checksum, without displaying prior files or probes.
meta=a['receipt_sha256'];original=Path(meta['original_path']);assert sha(original)==meta['original_sha256']
manifest=json.loads(original.read_bytes())['receipt_sha256'];assert len(manifest)==meta['entries']
def check_receipts(root,inventory):
 root=Path(root).resolve()
 for name,expected in inventory.items():
  p=(root/name).resolve();assert p.is_relative_to(root) and sha(p)==expected,name
check_receipts(a['receipt_root'],manifest)
pr=a['proof_reuse']['qualified_prior_control_inputs_and_receipts']
for head in (pr['prior_published'],pr['verified_at']):
 assert not git('diff','--name-only',pr['prior_tested'],head,'--',*pr['paths'])
check_receipts(pr['original_receipt_root'],pr['receipt_hashes'])
copy=pr['F032_B35_copy_scope']
for head in (copy['baseline'],copy['tested'],a['head']):
 assert not git('diff','--name-only',copy['source'],head,'--',*copy['paths'])
check_receipts(copy['receipt_root'],copy['receipts'])
assert sha(late/'009.txt')==doc(12)['findings_sha256'] and sha(late/'010.txt')==doc(12)['coverage_sha256'] and sha(late/'011.txt')==doc(12)['reconciliation_sha256']
rows=[line.split('|') for line in (late/'006.txt').read_text().splitlines() if line.startswith('| D-')]
assert ''.join('| '+' | '.join(x[i].strip() for i in range(1,6))+' |\n' for x in rows)==(c/'early/029.txt').read_text()
exits=a['attempts'];assert exits['full']==exits['teardown']==0
print(json.dumps(dict(head=a['head'],tested=a['product_test_snapshot'],docs_only=len(names),author_receipts_rehashed=len(manifest),attempts=len(exits),qualified_catalog_ack_receipts=len(pr['receipt_hashes']),qualified_f032_b35_receipts=len(copy['receipts']),deferrals=len(rows),frozen_evidence=len(f['evidence_sha256']),verified_prior_findings=True,free_bytes=shutil.disk_usage(r).free)))
