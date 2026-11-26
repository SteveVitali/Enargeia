import hashlib,json,os,subprocess,sys
from pathlib import Path
c=Path(os.environ['REVIEW_CONTROL']).resolve();a=json.loads((c/'admission.json').read_text());w=c/'diagnostics/locked/worktree';os.chdir(w)
git=lambda *v:subprocess.check_output(['git',*v])
sha=lambda x:hashlib.sha256(x).hexdigest()
base,head=a['base'],a['head']
assert git('rev-parse','HEAD').decode().strip()==head and not git('branch','--show-current').strip()
assert not git('status','--porcelain','--untracked-files=all')
paths=['docs/design','docs/research','docs/2_canonical_design_spec_v0.9.1.md','docs/build/planning/v09','frontend','tests/conftest.py','tests/test_harness_config.py','tests/test_pg_teardown.py','tests/harness','tools','.github','Makefile','pyproject.toml','uv.lock','.python-version','.node-version','engine/data','engine/semantics','engine/foundation/fund02','engine/foundation/fund04','engine/foundation/fund01_1','engine/foundation/fund01_2','engine/foundation/fund02_1','engine/foundation/amend01']
bindings={}
for name in paths:
    l,r=[git('rev-parse',rev+':'+name).decode().strip() for rev in (base,head)];assert l==r,name;bindings[name]=l
for p,h in [('docs/2_canonical_design_spec_v0.9.1.md','9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9'),('docs/design/engine-phase2/packet-index-v0.9.1-canonical.json','4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8')]:
    assert sha(Path(p).read_bytes())==h
prefix={}
for p in a['changed_code']:
    assert git('hash-object',p).strip()==git('rev-parse',head+':'+p).strip()
    if p.startswith('tests/'):
        b=git('show',base+':'+p);actual=Path(p).read_bytes();assert actual.startswith(b);prefix[p]=len(b)
relpaths=[r for r in a['inventory'] if not Path(r['source']).is_absolute() and (c/'early'/r['file']).is_symlink()]
for r in relpaths: assert sha(Path(r['source']).read_bytes())==r['sha256']
rec={'base':base,'head':head,'tree':git('rev-parse','HEAD^{tree}').decode().strip(),'identical_object_by_repository_path':bindings,'original_test_prefix_bytes':prefix,'clean_detached':True,'canonical_and_packet_pins':True,'additional_source_bytes':{p:Path(p).stat().st_size for p in ['engine/foundation/fund02/cjson.py','engine/foundation/fund02/__init__.py','tests/engine/admin/admin01a1/test_catalog.py']},'source_scope':'No PG, frontend browser or default-harness run inferred from identical inputs.'}
(c/'diagnostics/independent/conservation.json').write_text(json.dumps(rec,indent=2)+'\n')
print('equal tree/blob identities',len(bindings),'preserved test module prefixes',len(prefix),'head',head)
