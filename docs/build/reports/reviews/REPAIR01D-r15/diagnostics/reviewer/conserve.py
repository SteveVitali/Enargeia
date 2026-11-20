import hashlib,json,subprocess,shutil,sys
from pathlib import Path as P
c=P(__file__).resolve().parents[2]; here=P.cwd();a=json.loads((c/'admission.json').read_bytes()); sha=lambda b:hashlib.sha256(b).hexdigest()
def git(*args):return subprocess.check_output(['git',*args])
assert git('rev-parse','HEAD').decode().strip()==a['head'];assert not git('status','--porcelain','--untracked-files=all')
for item in a['inventory']:
 b=(c/'early'/item['file']).read_bytes();assert sha(b)==item['sha256']
 if (c/'early'/item['file']).is_symlink() and not item['source'].startswith('/'):
  assert (here/item['source']).read_bytes()==b
allchanged=git('diff','--name-only',a['base'],a['head']).decode().splitlines()
assert [p for p in allchanged if p.startswith(('engine/','frontend/','tests/','.github/','tools/')) or p in ('Makefile','uv.lock','pyproject.toml')]==a['changed_code']
unaffected=['docs/design','docs/research','docs/2_canonical_design_spec_v0.9.1.md','docs/build/planning/v09/packets','docs/build/planning/v09/admin01a-split','engine/data','engine/semantics','tests/conftest.py','tests/harness','engine/foundation/fund01_1','engine/foundation/fund01_2','engine/foundation/fund02_1','engine/foundation/fund02','engine/foundation/fund04','engine/foundation/amend01','engine/foundation/fund03/isolation.py','tests/engine/foundation','tests/engine/data','tests/test_pg_teardown.py','Makefile','uv.lock','pyproject.toml','.github/workflows/ci.yml','frontend/package.json','frontend/package-lock.json','frontend/playwright.config.ts','.node-version','.python-version','frontend/src/workbench.css','frontend/src/wire.generated.ts']
ids={}
for p in unaffected:
 x=[git('rev-parse',v+':'+p).decode().strip() for v in [a['base'],a['head']]];assert x[0]==x[1],p;ids[p]=x[0]
w=here/'frontend/dist';assert w.is_dir() and not w.is_symlink()
assets={}
for n in ['workbench.js','workbench.css']:
 p=w/n;assert p.is_file() and not p.is_symlink();assets[n]=sha(p.read_bytes())
assert assets['workbench.js'] in (here.parent/'browser-canonical.log').read_text()
out=dict(head=a['head'],base=a['base'],tree=git('rev-parse','HEAD^{tree}').decode().strip(),unchanged_by_git_object=ids,input_hashes_verified=len(a['inventory']),changed_count=len(a['changed_code']),changed_file_sha256={p:sha((here/p).read_bytes()) for p in a['changed_code']},bundles_sha256=assets,editable_engine=str(__import__('engine').__file__),free_bytes=shutil.disk_usage(here).free,tracked_and_untracked_status='clean')
(here.parent/'conservation.json').write_text(json.dumps(out,indent=2)+'\n')
print('Reverified',len(a['inventory']),'inputs,',len(ids),'equal source/config/test objects,',len(a['changed_code']),'changed paths, detached clean tree, own JS/CSS, served JS digest.')
