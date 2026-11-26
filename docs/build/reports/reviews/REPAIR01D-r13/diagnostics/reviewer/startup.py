import collections, hashlib, json, os, shutil, subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
c=here.parents[1]
repo=Path('/Users/stevenvitali/Enargeia')
os.chdir(repo)
def git(*args):
    return subprocess.check_output(['git',*args])
def digest(b):
    return hashlib.sha256(b).hexdigest()
def doc(p):
    return json.loads(p.read_text())
def safe(p):
    assert not ('private' in p.parts and ('C11_artifacts' in p.parts or 'D2_artifacts' in p.parts))
    return p
a=doc(c/'admission.json')
s=doc(c/'admission-summary.json')
assert {k:v for k,v in a.items() if k!='inventory'}==s
t=doc(c/'telemetry.json');rt=doc(c/'runtime.json'); proc=doc(c/'process.json')
assert t['thread_id']==os.environ['CODEX_THREAD_ID']
assert t['model_context_window']==rt['expected_effective_window'] and rt['full_run_stop_limit']==a['ceiling'] and a['total']<a['ceiling']<t['model_context_window']
assert rt['initial_head']==a['head']==git('rev-parse','HEAD').decode().strip()
assert t['model']==rt['model'] and t['effort']=='high'
policy=json.loads(subprocess.check_output(['python3',str(Path.home()/'.codex/scripts/codex-policy.py'),'--check']))
assert digest((c/'personal-policy.md').read_bytes())==policy['sha256']==rt['policy_sha256']
skills=Path.home()/'agent-skills'
skill_head=git('-C',str(skills),'rev-parse','HEAD').decode().strip()
assert skill_head.startswith('e981ec5')
base,head=a['base'],a['head']
paths=git('diff','--name-only',base,head).decode().splitlines()
assert all(p in a['changed_code'] or p.startswith(('docs/build/','docs/adr/','docs/tickets/')) for p in paths)
oldc=Path('/tmp/enargeia-repair01d-full-independent-20261120T060906Z')
old=doc(oldc/'admission.json')['inventory']
if isinstance(old,dict):old=old.get('early',old.get('before'))
index={r['source']:r for r in old}
rows=a['inventory']; assert len(rows)==len({r['file'] for r in rows})
assert (c/'early/inputs.txt').read_text()==''.join(r['file']+'  '+r['source']+'\n' for r in rows)
counts=collections.Counter()
for r in rows:
    name,src=r['file'],r['source'];p=c/'early'/name
    assert Path(name).name==name
    resolved=safe(p.resolve())
    b=p.read_bytes()
    assert digest(b)==r['sha256'] and len(b)==r['bytes'],name
    prov=r['provenance']
    if p.is_symlink():
        assert resolved==safe(Path(src).resolve())
        root=repo if resolved.is_relative_to(repo) else skills if resolved.is_relative_to(skills) else None
        if root:
            assert git('-C',str(root),'hash-object','--',str(resolved))==git('-C',str(root),'rev-parse','HEAD:'+str(resolved.relative_to(root)))
        else:assert resolved==Path.home()/'.codex/scripts/ticket-pr.py'
        counts['direct_alias']+=1
    elif prov and 'git' in prov:
        assert git('show',prov['git'])==b
        counts['historic_contract']+=1
    elif prov and 'byte_ranges' in prov:
        raw=safe(Path(prov['path'])).read_bytes()
        assert digest(raw)==prov['source_sha256']
        parts=[raw[l:h] for l,h in prov['byte_ranges']]
        assert b in (b''.join(parts),b'\n'.join(parts)),name
        counts['range']+=1
    elif src.startswith('Complete actual correction patch'):
        assert git('diff','--no-ext-diff',base,head,'--',*a['changed_code'])==b
        counts['patch']+=1
    elif src.startswith('DEFERRALS obligation'):
        rows2=[line.split('|') for line in (repo/'docs/tickets/DEFERRALS.md').read_text().splitlines() if line.startswith('| D-')]
        assert ('\n'.join('| '+' | '.join(x[i].strip() for i in range(1,6))+' |' for x in rows2)+'\n').encode()==b
        counts['deferral_projection']+=1
    elif src=='explicit current reviewer role':
        assert b==(c/'prompt.md').read_bytes()
        counts['prompt']+=1
    else:
        o=index[src]; assert o['sha256']==digest(b)==digest((oldc/'early'/Path(o['file']).name).read_bytes())
        counts['inherited_named_source_view']+=1
free=shutil.disk_usage(c).free
assert free>4000000000
report=dict(date=subprocess.check_output(['date','-u','+%FT%TZ'],text=True).strip(),head=head,branch=git('branch','--show-current').decode().strip(),base=base,local_model=t['model'],effort=t['effort'],effective_window=t['model_context_window'],peak_last_total_tokens=t['peak_last_total_tokens'],server_identity_verified=False,thread_id=t['thread_id'],admission_total=a['total'],ceiling=a['ceiling'],admission_sha256=digest((c/'admission.json').read_bytes()),inventory_verified=len(rows),provenance_counts=counts,changed_code=a['changed_code'],policy=policy,skills_head=skill_head,free_bytes=free,guard={'scratch_default':256*1024**2,'environment_budget':2*1024**3,'output':16*1024**2,'free_default':10*1024**3,'project_minimum_strict':4000000000},independence='Only preparation, provenance, paths and checklists inspected. Diff name inspection exposed historical evidence filenames and ADR-054 title, not contents. No prior findings, author controls, rationale, commit subjects or reports read.',status='startup ready; awaiting allow-review')
(c/'startup-ready.tmp').write_text(json.dumps(report,indent=2)+'\n')
(c/'startup-ready.tmp').replace(c/'startup-ready.json')
print('Validated',len(rows),dict(counts),'free',free)
