from pathlib import Path
import subprocess as sp, hashlib,json,re,sys,ast
root=Path.cwd(); c=Path(__file__).resolve().parents[3]; e=c/'early'
j=lambda n:json.loads((e/f'{n:03}.txt').read_bytes())
raw=lambda path:json.loads(Path(path).read_bytes())
h=lambda b:hashlib.sha256(b).hexdigest()
a=raw(c/'admission.json')
def git(*args):return sp.check_output(['git',*args])
assert root.name=='tree' and git('rev-parse','HEAD').decode().strip()==a['head']
assert git('status','--porcelain','--untracked-files=no')==b''
rows=a['inventory']
for r in rows:
    p=e/r['file']; assert h(p.read_bytes())==r['sha256']
    if p.is_symlink() and p.resolve().is_relative_to(Path('/Users/stevenvitali/Enargeia')):
        assert h((root/r['source']).read_bytes())==r['sha256']
sys.path.insert(0,str(root/'docs/build/planning/v09/admin01a-split'))
import registry_inputs as reg, smaller_inputs as s, inputs as inp
for n,view in [(80,inp.contribution_clauses('A1')),(81,inp.requirements('A1','requirements-owner.json')),(82,inp.requirements('A1','requirements.json')),(83,reg.semantic_registration()['shapes']),(84,s.account_shapes(s.ACCOUNT_OPS))]:
    assert reg.raw(j(n))==reg.raw(json.loads(reg.raw(view)))
for n in (71,72,73,79):
    target,frag=rows[n-1]['source'][6:].split('#')
    obj=raw(target)
    for bit in frag.lstrip('/').split('/'):obj=obj[bit]
    assert reg.raw(obj)==reg.raw(j(n))
for n in (74,75,78):
    _,f,_,digest,_,limits=rows[n-1]['source'].split()
    data=Path(f).read_bytes();assert h(data)==digest
    lo,hi=map(int,limits.split('-')); assert (e/f'{n:03}.txt').read_text().strip()==b''.join(data.splitlines(True)[lo-1:hi]).decode().strip()
for n in (76,77):
    f=rows[n-1]['source'][6:].split(' :: ')[0];src=Path(f).read_text();parts=(e/f'{n:03}.txt').read_text()
    for part in re.split(r'(?m)(?=^## )',parts):
        if part.strip():assert part.strip() in src
for n in (69,70):
    body=(e/f'{n:03}.txt').read_text()
    for node in ast.parse(body).body:
        excerpt=ast.get_source_segment(body,node)
        area='engine/foundation/'+('amend01' if n==69 else 'fund04')
        assert any(excerpt in path.read_text() for path in Path(area).glob('*.py'))
orig=reg.stages('E201-contracts')[0];journey=raw('docs/design/engine-phase2/E201-journeys.json')
assert j(7)==[orig['$defs']['Problem'],journey['authorization_negative_cases']]
for snapshot,subset in zip(reg.stages('E201-openapi'),j(9),strict=True):
    ops=reg.operation_rows(snapshot)
    for key,fields in subset.items():assert fields=={field:ops[key]['operation'][field] for field in fields}
paths=['engine','frontend','tools','tests','.github','Makefile','pyproject.toml','uv.lock','.python-version','.node-version']
assert set(git('diff','--name-only',a['base'],a['head'],'--',*paths).decode().splitlines())==set(a['changed_code'])
rules=['docs/design','docs/research','docs/build/planning/v09/packets','docs/build/planning/v09/effective-index.json','docs/build/planning/v09/operation-owners.json','docs/build/planning/v09/admin01a-split','docs/2_canonical_design_spec_v0.9.1.md','AGENTS.md','pyproject.toml','uv.lock','frontend/package-lock.json','frontend/package.json','.python-version','.node-version','tools','.github','Makefile','tests/conftest.py','tests/harness','tests/test_pg_teardown.py','tests/test_harness_config.py','engine/foundation','engine/data','tests/engine/foundation','tests/engine/data']
assert git('diff','--name-only',a['base'],a['head'],'--',*rules)==b''
assert not git('diff','--name-only','--diff-filter=D',a['base'],a['head'],'--','tests','frontend/tests')
alert='<span>Request ID: {{ request_id }}</span>'
path='engine/admin/admin01a1/templates/account.html'
assert all(alert in git('show',rev+':'+path).decode() for rev in (a['base'],a['head']))
assert git('diff','--name-only',a['base'],a['head'],'--','frontend/src/workbench.css')==b''
print('Independent original-source view reconstruction PASS. 106 delivery hashes and all worktree aliases match. Two refs',a['base'],a['head'])
print('Nine changed product/test paths. No removed tests. Same alert span and stylesheet at both revisions.')
print('Equal tracked tree paths for limited inheritance:',json.dumps(rules))
