import hashlib, json, subprocess, sys
from pathlib import Path
d=Path(__file__).resolve().parent;c=d.parents[1];a=json.loads((c/'admission.json').read_text())
base=a['base'];head=a['head']
def git(*args):return subprocess.check_output(['git',*args])
def oid(p,sha):return git('rev-parse',sha+':'+p).decode().strip()
assert git('rev-parse','HEAD').decode().strip()==head
assert git('status','--porcelain','--untracked-files=no')==b''
paths=('frontend','tests/conftest.py','tests/harness','tests/test_pg_teardown.py','tests/test_harness_config.py','engine/data','engine/foundation','engine/semantics','docs/design','docs/research','docs/2_canonical_design_spec_v0.9.1.md','docs/build/planning/v09/packets','docs/build/planning/v09/admin01a-split','tools','Makefile','uv.lock','pyproject.toml','.github','.node-version','.python-version')
same={p:oid(p,base) for p in paths};assert all(oid(p,head)==v for p,v in same.items())
oldtests=git('ls-tree','-r','--name-only',base,'--','tests').decode().splitlines()
assert git('diff','--diff-filter=MDTR','--name-only',base,head,'--','tests')==b''
assert git('diff','--name-only',base,head,'--','engine','tests').decode().splitlines()==a['changed_code']
p=Path('docs/design/G3_artifacts/P01_contract.json');raw=json.loads(p.read_bytes())
def value(n):
    return json.loads((c/'early'/f'{n:03}.txt').read_text())
assert value(74)==raw['design_schema']['$defs']['AccountAction'] and value(75)==raw['design_schema']['$defs']['RecoveryRequest'] and value(76)==raw['proposed_limits']
assert value(82)==json.loads(Path('docs/research/J1_artifacts/P01_contract.json').read_bytes())['design_schema']['$defs']['MailboxVerification']
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a-split').resolve()))
import inputs, smaller_inputs as s, registry_inputs as reg
def enc(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
tests=[(83,inputs.contribution_clauses('A1')),(84,inputs.requirements('A1','requirements-owner.json')),(85,inputs.requirements('A1','requirements.json')),(87,s.account_shapes(s.ACCOUNT_OPS))]
for n,v in tests:assert enc(v)==enc(value(n)),n
assert enc(value(86))==enc(reg.semantic_registration()['shapes'])
norm=json.loads((c/'early/027.txt').read_text())
assert value(9)==[norm['roots'][1],norm['roots'][4]]
stage=reg.stages('E201-openapi')
for doc,view in zip(stage,value(11),strict=True):
    bindings=reg.operation_rows(doc)
    for op,subset in view.items():
        row=bindings[op]['operation']
        assert all(row[k]==v for k,v in subset.items())
for n,path,lo,hi in [(77,'docs/design/G3_security-tenancy-accounts-and-access.md',76,84),(78,'docs/design/G3_security-tenancy-accounts-and-access.md',88,90),(81,'docs/design/platform_v0_5/browser-security.md',1,58)]:
    assert (c/'early'/f'{n:03}.txt').read_text().strip()==''.join(Path(path).read_text().splitlines(True)[lo-1:hi]).strip()
for n,path in [(79,'docs/design/engine-phase2/10_admin_api.md'),(80,'docs/design/engine-phase2/E201-corrections.md')]:
    raw=Path(path).read_text()
    for part in (c/'early'/f'{n:03}.txt').read_text().strip().split('\n## '):
        assert part.strip() in raw
for n,where in [(72,'engine/foundation/amend01'),(73,'engine/foundation/fund04')]:
    import ast
    actual=set()
    for p in Path(where).rglob('*.py'):
        code=p.read_text()
        for node in ast.parse(code).body:
            if isinstance(node,(ast.FunctionDef,ast.ClassDef)):
                actual.add(ast.dump(node))
    assert all(ast.dump(node) in actual for node in ast.parse((c/'early'/f'{n:03}.txt').read_text()).body)
report=dict(base=base,head=head,tree=git('rev-parse','HEAD^{tree}').decode().strip(),changed_files=a['changed_code'],baseline_test_files_preserved=len(oldtests),same_git_objects=same,original_source_views='all 18 inherited projections matched named sources, generators, or original definitions',worktree_product_clean=True,meaning='byte equality only for untouched inputs; no prior database or browser result inferred')
(d/'conservation.json').write_text(json.dumps(report,indent=2)+'\n')
print('Preserved',len(oldtests),'baseline test files;',len(paths),'unchanged input roots; 18 named source projections compared')
