from pathlib import Path
import hashlib, json, os, subprocess, sys, shutil
d=Path(__file__).resolve().parent;c=d.parents[1];wt=Path.cwd().resolve();a=json.loads((c/'admission.json').read_text());g=lambda *args:subprocess.check_output(['git',*args])
assert wt==d/'wt';assert g('rev-parse','HEAD').decode().strip()==a['head']
assert subprocess.run(['git','symbolic-ref','--quiet','HEAD'],stdout=subprocess.DEVNULL).returncode==1
assert g('diff','--name-only')==g('diff','--cached','--name-only')==g('ls-files','--others','--exclude-standard')==b''
names=g('diff','--name-only',a['base'],a['head']).decode().splitlines()
allowed_docs=('docs/build/reports/reviews/REPAIR01D-r17/','docs/build/pr/REPAIR01D.md','docs/build/runs/REPAIR01D.md','docs/build/LEDGER.md','docs/adr/ADR-059-','docs/adr/README.md','docs/tickets/115d_REPAIR01D')
assert all(n in a['changed_code'] or n.startswith(allowed_docs) for n in names)
assert [x for x in names if not x.startswith('docs/')]==a['changed_code']
assert all(l.split('\t')[1]=='0' for l in g('diff','--numstat',a['base'],a['head'],'--','frontend').decode().splitlines())
sha=lambda b:hashlib.sha256(b).hexdigest()
for row in a['inventory']:
 src=row['source']
 if src in a['changed_code'] or (not src.startswith('/') and len(src)<150 and Path(src).is_file()):
  assert sha(Path(src).read_bytes())==row['sha256']
assert g('diff','--no-ext-diff',a['base'],a['head'],'--',*a['changed_code'])==(c/'early/032.txt').read_bytes()
for name,expected in [('docs/2_canonical_design_spec_v0.9.1.md','9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9'),('docs/design/engine-phase2/packet-index-v0.9.1-canonical.json','4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8')]:assert sha(Path(name).read_bytes())==expected
pool=Path('/Users/stevenvitali/Enargeia/frontend/node_modules');private=wt/'frontend/node_modules';regular=links=0
for item in sorted(private.rglob('*')):
 rel=item.relative_to(private)
 if rel.parts[0]=='.cache':continue
 if item.is_symlink():assert item.resolve().is_relative_to(private);links+=1
 elif item.is_file():assert not os.path.samefile(item,pool/rel);regular+=1
assert (wt/'frontend/dist/workbench.css').read_bytes()==(d/'css/intact/compiled.css').read_bytes()
for row in ['workbench.js','workbench.css','account.js']:assert not (wt/'frontend/dist'/row).is_symlink()
print(json.dumps(dict(head=a['head'],tree=g('rev-parse','HEAD^{tree}').decode().strip(),base=a['base'],base_tree=g('rev-parse',a['base']+'^{tree}').decode().strip(),changed=a['changed_code'],diff_stats=g('diff','--numstat',a['base'],a['head'],'--','frontend').decode().splitlines(),other_changes='ticket records, ADR/index and prior evidence only; names classified mechanically',tracked_clean=True,changed_source_hashes={p:sha(Path(p).read_bytes()) for p in a['changed_code']},installed_copy_files=regular,internal_symlinks=links,dist={p.name:sha(p.read_bytes()) for p in (wt/'frontend/dist').iterdir()},own_scratch_bytes=sum(f.lstat().st_size for f in d.rglob('*') if f.is_file()),free_bytes=shutil.disk_usage(d).free)))
