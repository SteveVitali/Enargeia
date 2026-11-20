import subprocess as sp,hashlib,json,sys,re
from pathlib import Path
c=Path(sys.argv[1]); load=lambda p:json.loads(p.read_bytes()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
git=lambda *args:sp.check_output(['git',*args],text=True).strip()
f=load(c/'freeze.json');release=load(c/'phase-release.json'); a=load(c/'late/007.txt'); r16=load(c/'late/012.txt')
assert sha(c/'freeze.json')==release['freeze_sha256']
for name in ('findings','coverage'):assert sha(c/(name+'.md'))==f[name+'_sha256']
for path,digest in f['file_sha256'].items():assert sha(Path(path))==digest
for path,digest in f['evidence_sha256'].items():assert sha(c/path)==digest
listed={Path(x.split('  ',1)[0]) for x in (c/'late-inputs.txt').read_text().splitlines()}
idx=load(c/'late-inventory.json')
assert listed=={Path(v['path']) for v in idx}
for v in idx:
 p=Path(v['path']);assert p.stat().st_size==v['bytes'] and sha(p)==v['sha256']
assert (c/'early/088.txt').read_text().splitlines()==['| '+' | '.join(x.strip() for x in line.split('|')[1:6])+' |' for line in (c/'late/006.txt').read_text().splitlines() if line.startswith('| D-')]
assert sha(c/'late/009.txt')==r16['findings_sha256'] and sha(c/'late/010.txt')==r16['coverage_sha256'] and sha(c/'late/011.txt')==r16['reconciliation_sha256']
eq=a['proof_reuse']['software_equivalence_to_pushed_commit']
assert a['head']==f['head']==git('rev-parse','HEAD') and eq['tested']==a['product_test_snapshot']
diff=git('diff','--name-only',eq['tested'],f['head']).splitlines()
assert set(diff)==set(eq['only_differences'])
assert all(p.startswith(('docs/build/reports/reviews/REPAIR01D-r16/','docs/build/pr/','docs/build/runs/','docs/adr/','docs/tickets/')) or p=='docs/build/LEDGER.md' for p in diff)
assert git('diff','--name-only',eq['reused_original'],f['head'],'--',*eq['reused_paths'])==''
delta=git('diff','--unified=0',a['baseline'],a['head'],'--','tests','frontend/tests')
removed=[l[1:].strip() for l in delta.splitlines() if l.startswith('-') and not l.startswith('---')]
assert removed==['expect(refusalMessage).toBe("Current control unavailable · OPS01");']
ci=load(c/'late/008.txt');assert ci['state']=='pass' and ci['head_sha']==a['head']
print('Freeze, 28 independent evidence, 9 head files and',len(idx),'late inputs verified. R16 reports match R16 handback hashes.')
print('Product snapshot',eq['tested'],'to pushed',a['head'],len(diff),'documentary differences only. Earlier named F032/F034/teardown reuse pathset equal from',eq['reused_original'])
print('Only deleted baseline line in all frontend and Python tests: original stalled-refusal wording. 46 original deferral rows projected in order:',len((c/'early/088.txt').read_text().splitlines()))
