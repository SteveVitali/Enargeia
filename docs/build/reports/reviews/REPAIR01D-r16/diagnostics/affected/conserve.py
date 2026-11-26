import json, subprocess,hashlib
from pathlib import Path
c=Path(__file__).resolve().parents[2]
a=json.loads((c/'admission.json').read_text());base=a['base'];head=a['head']
git=lambda *args:subprocess.check_output(['git',*args],text=True).strip()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert head==git('rev-parse','HEAD')
paths=git('diff','--name-only',base,head,'--','engine','frontend','tests','tools','.github','Makefile','uv.lock','pyproject.toml','.node-version','.python-version').splitlines()
assert sorted(paths)==sorted(a['changed_code'])
unchanged=['docs/design','docs/research','docs/2_canonical_design_spec_v0.9.1.md','docs/build/planning/v09/packets','tests/conftest.py','tests/harness','tests/test_pg_teardown.py','engine/data','engine/foundation','tests/engine/foundation','tests/engine/data','engine/admin/admin01a1/reader.py','engine/admin/admin01a1/accounts.py','engine/admin/admin01a1/urls.py','frontend/src/client.ts','frontend/src/wire.generated.ts','frontend/src/workbench.css','frontend/tests/client.test.ts','.github/workflows/ci.yml','frontend/package-lock.json','uv.lock','pyproject.toml','Makefile','.node-version','.python-version']
for k in unchanged:assert git('rev-parse',base+':'+k)==git('rev-parse',head+':'+k)
for item in a['inventory']:
 assert sha((c/'early'/item['file']).read_bytes())==item['sha256']
for name in paths:
 row=next(r for r in a['inventory'] if r['source']==name)
 assert sha(Path(name).read_bytes())==row['sha256']
assert not git('status','--porcelain')
aux=['tests/engine/admin/admin01a1/test_acknowledgement_representation.py','frontend/src/wire.generated.ts','docs/design/H6_design-system-accessibility-and-prototypes.md']
print(json.dumps(dict(base=base,head=head,tree=git('rev-parse','HEAD^{tree}'),changed=paths,equal_git_objects=unchanged,all_early_hashes_equal=True,clean=True,additional_inspected_paths=aux),indent=2))
