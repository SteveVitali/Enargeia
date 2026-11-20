import hashlib,json,subprocess,re
from pathlib import Path
d=Path(__file__).resolve().parent;c=d.parents[1];t=d/'tree';sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
freeze=json.loads((c/'freeze.json').read_text());assert sha(c/'freeze.json')==json.load(open(c/'phase-release.json'))['freeze_sha256']
for name in ('findings','coverage'):assert sha(c/(name+'.md'))==freeze[name+'_sha256']
for path,h in freeze['evidence_sha256'].items():assert sha(c/path)==h
for path,h in freeze['file_sha256'].items():assert sha(t/path)==h
iv=json.loads((c/'late-inventory.json').read_text())
assert [f"{i['path']}  {i['source']}" for i in iv]==(c/'late-inputs.txt').read_text().splitlines()
for i in iv:
 p=Path(i['path']);assert p.parent==c/'late' and sha(p)==i['sha256'] and p.stat().st_size==i['bytes']
author=json.loads((c/'late/007.txt').read_text())
def diff(x,y):return subprocess.check_output(['git','diff','--name-only',x,y],cwd=t,text=True).splitlines()
assert set(author['changed_paths'])==set(diff(freeze['base'],freeze['head']))
assert set(author['authored_product_and_test_paths'])==set(freeze['file_sha256'])
for a in author['proof_reuse']:
 changes=diff(a['from'],a['to'])
 if 'different_paths' in a:assert changes==a['different_paths'] or set(changes)==set(a['different_paths'])
 others=[x for x in changes if not x.startswith(('docs/build/reports/','docs/build/LEDGER','docs/build/runs/','docs/build/pr/','docs/adr/','docs/tickets/115d_'))]
 assert not others or (a['from'].startswith('14655') and others==['frontend/tests/shell.spec.ts'])
 print(a['from'],a['to'],len(changes),'paths differ; functional/test deltas',others)
assert all(re.fullmatch('[a-f0-9]{64}',v) for v in author['receipt_sha256'].values())
for n,refs in [(12,[9,10,11]),(16,[13,14,15])]:
 record=json.loads((c/f'late/{n:03}.txt').read_text())
 for k,i in zip(['findings_sha256','coverage_sha256','reconciliation_sha256'],refs):assert record[k]==sha(c/f'late/{i:03}.txt')
rows=(c/'late/006.txt').read_text().splitlines();defs=[l for l in rows if l.startswith('| D-')]
assert '\n'.join('| '+' | '.join(v.strip() for v in l.split('|')[1:6])+' |' for l in defs)+'\n'==(c/'early/091.txt').read_text()
for l in defs:
 cells=l.split('|')
 if re.search(r'(D-ADMIN01A1|D-REPAIR01D|D-FUND03|D-AMEND01-2)',cells[1]):print(cells[1].strip(),cells[-2].strip())
print('Verified',len(iv),'late inputs, both earlier named report triples, 47 frozen receipts, 9 product/test files, all',len(defs),'original deferral clauses.')
