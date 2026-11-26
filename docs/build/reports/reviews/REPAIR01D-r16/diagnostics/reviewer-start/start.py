from pathlib import Path
import os,json,hashlib,subprocess,shutil
c=Path(__file__).resolve().parents[2]; repo=Path.cwd().resolve()
def load(k): return json.loads((c/k).read_bytes())
def run(*args): return subprocess.check_output(args)
def val(*args): return run(*args).decode().strip()
def sha(b): return hashlib.sha256(b).hexdigest()
a=load('admission.json'); r=load('runtime.json'); t=load('telemetry.json')
head=val('git','rev-parse','HEAD'); branch=val('git','branch','--show-current')
assert head==a['head']==r['initial_head']==val('git','rev-parse','@{upstream}')
assert not val('git','status','--porcelain','--untracked-files=no')
assert {k:v for k,v in a.items() if k!='inventory'}==load('admission-summary.json')
assert val('git','-C','/Users/stevenvitali/agent-skills','rev-parse','HEAD')=='e981ec57d487a2c41d416672483b5a4df15b1233'
pp=run('python3',os.path.expanduser('~/.codex/scripts/codex-policy.py')); assert pp==(c/'personal-policy.md').read_bytes() and pp in (c/'prompt.md').read_bytes() and sha(pp)==r['policy_sha256']
paths=a['changed_code']; full_paths=val('git','diff','--name-only',a['base'],head).splitlines()
assert paths==[p for p in full_paths if p.startswith(('engine/','frontend/','tests/','tools/','.github/')) or p in ('Makefile','pyproject.toml','uv.lock')]
rows=a['inventory']; index=''.join(f"{i['file']}  {i['source']}\n" for i in rows)
assert index==(c/'early/inputs.txt').read_text() and len(rows)==len({i['file'] for i in rows})==len({i['source'] for i in rows})
stats={};oldc=Path('/tmp/enargeia-repair01d-full-independent-20261120T060906Z')
old=json.loads((oldc/'admission.json').read_bytes())['inventory']
if isinstance(old,dict): old=old.get('early',old.get('before'))
old={i['source']:i['sha256'] for i in old}
for i in rows:
 f=c/'early'/i['file']; p=i['provenance'];label=i['source'];n=f.name
 assert all('docs/research/' not in s or '/private/' not in s for s in (str(f.resolve()), str(p)))
 b=f.read_bytes();assert len(b)==i['bytes'] and sha(b)==i['sha256']
 if f.is_symlink():
  assert f.resolve()==Path(label).resolve(); kind='direct alias'
 elif p and 'git' in p: assert b==run('git','show',p['git']);kind='versioned contract'
 elif p and 'byte_ranges' in p:
  raw=Path(p['path']).read_bytes();assert sha(raw)==p['source_sha256'] and b==b'\n'.join(raw[x:y] for x,y in p['byte_ranges']);kind='ranges'
 elif n=='088.txt':
  lines=[ln.split('|') for ln in Path('docs/tickets/DEFERRALS.md').read_text().splitlines() if ln.startswith('| D-')];assert all(len(x)==9 for x in lines)
  assert b==''.join('| '+' | '.join(col.strip() for col in x[1:6])+' |\n' for x in lines).encode();kind='deferral projection'
 elif n=='089.txt':assert b==run('git','diff','--no-ext-diff',a['base'],head,'--',*paths);kind='actual diff'
 elif n=='105.txt':assert b==(c/'prompt.md').read_bytes();kind='dispatch'
 else: assert old[label]==sha(b);kind='inherited early projection'
 stats[kind]=stats.get(kind,0)+1
assert a['total']==r['admission_total']<700000 and t['model_context_window']==828400 and t['thread_id']==os.environ['CODEX_THREAD_ID']
free=shutil.disk_usage(c).free; assert free>4000000000
ready=dict(head=head,branch=branch,date=val('date','-u','+%FT%TZ'),policy_sha256=sha(pp),skills='e981ec57d487a2c41d416672483b5a4df15b1233',input_count=len(rows),input_validation=stats,changed_paths=len(paths),admission_sha256=sha((c/'admission.json').read_bytes()),admission_total=a['total'],model=t['model'],effort=t['effort'],effective_window=t['model_context_window'],peak=t['peak_last_total_tokens'],server_identity_independently_verified=False,free_bytes=free,docker=val('docker','info','--format','{{.ServerVersion}}'),guard='256 MiB scratch, 16 MiB output, 10 GiB free by default; 2 GiB for clean environment',phase='awaiting allow-review',exposure='startup controls and inventory names only; no prior findings/author claims opened')
(c/'startup-ready.json').write_text(json.dumps(ready,indent=2)+'\n'); print(json.dumps(ready))
