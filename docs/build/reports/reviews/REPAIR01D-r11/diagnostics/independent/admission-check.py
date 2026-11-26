import ast, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
repo=Path.cwd(); c=Path(os.environ['REVIEW_CONTROL']); early=c/'early'
load=lambda p:json.loads(p.read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
run=lambda *cmd:subprocess.check_output(cmd)
a=load(c/'admission.json');summary=load(c/'admission-summary.json'); assert {k:v for k,v in a.items() if k!='inventory'}==summary
sys.path.insert(0,str(repo/'docs/build/planning/v09/admin01a-split'))
import inputs, smaller_inputs as small, registry_inputs as reg
def symbols(path,names):
 s=Path(path).read_text().splitlines(True);by={v.name:v for v in ast.parse(''.join(s)).body if hasattr(v,'name')}
 return ''.join(''.join(s[min([v.lineno]+[d.lineno for d in v.decorator_list])-1:v.end_lineno]) for v in [by[n] for n in names])
def sections(path,names):
 s=Path(path).read_text();return ''.join(re.search('(?ms)^'+re.escape(n)+'\n.*?(?=^## |\\Z)',s)[0] for n in names)
rows=a['inventory'];assert len({r['file'] for r in rows})==len(rows)
assert (early/'inputs.txt').read_text()==''.join(f"{r['file']}  {r['source']}\n" for r in rows)
base,head=a['base'],a['head']; assert run('git','rev-parse','HEAD').decode().strip()==head
changed=run('git','diff','--name-only',base,head).decode().splitlines()
assert [n for n in changed if not n.startswith('docs/')]==a['changed_code']
assert all(n.startswith(('docs/build/','docs/adr/','docs/tickets/115d_')) for n in changed if n.startswith('docs/'))
views={9:[reg.indexed('E201-contracts')[0]['$defs']['Problem'],reg.indexed('E201-journeys')[0]['authorization_negative_cases']],83:inputs.contribution_clauses('A1'),84:inputs.requirements('A1','requirements-owner.json'),85:inputs.requirements('A1','requirements.json'),86:reg.semantic_registration()['shapes'],87:small.account_shapes(small.ACCOUNT_OPS)}
for i,r in enumerate(rows,1):
 f=early/r['file'];b=f.read_bytes();assert len(b)==r['bytes'] and sha(b)==r['sha256'],i
 label=r['source'];g=r.get('provenance') or {}
 if f.is_symlink():assert f.resolve()==Path(label).resolve() and f.read_bytes()==Path(label).read_bytes(),i
 elif 'path' in g:
  s=Path(g['path']).read_bytes();assert sha(s)==g['source_sha256'] and b==b'\n'.join(s[x:z] for x,z in g['byte_ranges']),i
 elif 'git' in g:assert run('git','show',g['git'])==b,i
 elif i in views: assert json.loads(inputs.encoded(views[i]))==json.loads(b),i
 elif i==11:
  vals=json.loads(b)
  for snap,proj in zip(reg.stages('E201-openapi'),vals,strict=True):
   ops=reg.operation_rows(snap);assert all({k:ops[n]['operation'][k] for k in v}==v for n,v in proj.items())
 elif i in (72,73):
  x=symbols('engine/foundation/amend01/installer.py',['require_amended_installation']) if i==72 else symbols('engine/foundation/fund04/evaluate.py',['PolicySource','UseRequest','gate','release_policy'])
  assert x.strip()==b.decode().strip(),i
 elif i in (74,75,76,82):
  path,ptr=label[6:].split('#');v=load(Path(path))
  for p in ptr[1:].split('/'):v=v[p]
  assert v==json.loads(b),i
 elif i in (77,78,81):
  _,p,_,h,_,span=label.split();data=Path(p).read_bytes();x,z=map(int,span.split('-'));assert sha(data)==h and b==b''.join(data.splitlines(True)[x-1:z]),i
 elif i in (79,80):
  p,n=label[6:].split(' :: ');x=sections(p,['## '+t for t in n.split(' / ')]);assert x.split()==b.decode().split(),i
 elif i==91:
  s=Path('docs/tickets/DEFERRALS.md').read_text().splitlines()
  v=''.join('| '+' | '.join(y.strip() for y in x.split('|')[1:6])+' |\n' for x in s if x.startswith('| D-'));assert b==v.encode()
 elif i==92:assert run('git','diff','--no-ext-diff',base,head,'--',*a['changed_code'])==b
 elif i==93:assert (c/'prompt.md').read_bytes()==b
 else:raise AssertionError(i)
policy=run('python3','/Users/stevenvitali/.codex/scripts/codex-policy.py');rt=load(c/'runtime.json');t=load(c/'telemetry.json')
assert policy==(c/'personal-policy.md').read_bytes() and sha(policy)==rt['policy_sha256'] and policy in (c/'prompt.md').read_bytes()
assert t['thread_id']==os.environ['CODEX_THREAD_ID'] and t['model_context_window']==rt['expected_effective_window'] and t['effort']=='high'
free=shutil.disk_usage(c).free;assert free>10*1024**3
record=dict(date=run('date','-u','+%FT%TZ').decode().strip(),head=head,branch=run('git','branch','--show-current').decode().strip(),base=base,model=t['model'],effort=t['effort'],effective_window=t['model_context_window'],server_identity_independently_verified=False,peak=t['peak_last_total_tokens'],policy_sha256=sha(policy),input_validation=dict(files=len(rows),inventory_aliases_provenance='verified',admission_sha256=sha((c/'admission.json').read_bytes()),changed_code=a['changed_code'],admitted_tokens=a['total'],ceiling=a['ceiling']),resources=dict(free_bytes=free,minimum=10*1024**3,environment_budget=2*1024**3,default_scratch=256*1024**2,default_output=16*1024**2),independence='Admission displayed historical evidence filenames from name-only diff. No historical file contents, rationale, claims or findings opened. Source snippets and checklist inspected during provenance validation. Awaiting allow-review.')
(c/'startup-ready.tmp').write_text(json.dumps(record,indent=2)+'\n');(c/'startup-ready.tmp').replace(c/'startup-ready.json')
print(record)
