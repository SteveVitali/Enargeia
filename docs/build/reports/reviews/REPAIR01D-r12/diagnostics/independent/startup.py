from pathlib import Path
import subprocess as sp, json,hashlib,shutil,os
c=Path(__file__).resolve().parents[2]; r=Path.cwd()
read=lambda p:json.loads(p.read_bytes())
s=lambda b:hashlib.sha256(b).hexdigest()
cmd=lambda *a:sp.check_output(a)
val=lambda *a:cmd(*a).decode().strip()
a=read(c/'admission.json');t=read(c/'telemetry.json');rt=read(c/'runtime.json');rows=a['inventory']
assert {k:v for k,v in a.items() if k!='inventory'}==read(c/'admission-summary.json')
assert val('git','rev-parse','HEAD')==a['head']==rt['initial_head']
changed=cmd('git','diff','--name-only',a['base'],a['head']).decode().splitlines()
assert [p for p in changed if not p.startswith('docs/')] == a['changed_code']
assert all(p.startswith(('docs/adr/','docs/build/','docs/tickets/115d_')) for p in changed if p.startswith('docs/'))
old=Path('/tmp/enargeia-repair01d-full-independent-20261120T060906Z')
prev=read(old/'admission.json')['inventory']
prior={row['source']:row for row in prev}
types={};aliased=0
for i,row in enumerate(rows,1):
 name=row['file'];source=row['source'];p=c/'early'/name;pr=row['provenance']; assert name==f'{i:03d}.txt'
 assert '/private/' not in source and '/private/' not in str(p.resolve()).removeprefix('/private')
 data=p.read_bytes();assert len(data)==row['bytes'] and s(data)==row['sha256']
 if p.is_symlink():
  kind='linked source';assert Path(source).resolve()==p.resolve()
  if p.resolve().is_relative_to(r):assert data==cmd('git','show',a['head']+':'+str(p.resolve().relative_to(r)))
 elif pr and 'git' in pr:
  kind='git contract';assert cmd('git','show',pr['git'])==data
 elif pr:
  kind='byte ranges';raw=Path(pr['path']).read_bytes();assert s(raw)==pr['source_sha256'] and b'\n'.join(raw[x:y] for x,y in pr['byte_ranges'])==data
 elif i==91:
  kind='obligation projection'; lines=[]
  for line in Path('docs/tickets/DEFERRALS.md').read_text().splitlines():
   if line.startswith('| D-'):
    cols=line.split('|');assert len(cols)==9;lines.append('| '+' | '.join(cols[j].strip() for j in (1,2,3,4,5))+' |')
  assert ('\n'.join(lines)+'\n').encode()==data
 elif i==92:
  kind='git patch';assert cmd('git','diff','--no-ext-diff',a['base'],a['head'],'--',*a['changed_code'])==data
 elif i==97:
  kind='dispatch';assert (c/'prompt.md').read_bytes()==data
 else:
  kind='pinned upstream view';donor=prior[source];assert donor['sha256']==s(data) and data==(old/'early'/donor['file']).read_bytes()
 types[kind]=types.get(kind,0)+1
assert (c/'early/inputs.txt').read_text()==''.join(f"{row['file']}  {row['source']}\n" for row in rows)
assert set(a['changed_code'])<=set(row['source'] for row in rows)
policy=json.loads(cmd('python3',str(Path.home()/'.codex/scripts/codex-policy.py'),'--check'))
assert policy['sha256']==rt['policy_sha256']==s((c/'personal-policy.md').read_bytes())
assert val('git','-C',str(Path.home()/'agent-skills'),'rev-parse','HEAD').startswith('e981ec5')
free=shutil.disk_usage(c).free;assert free>10*1024**3 and a['total']<700000<t['model_context_window']
info=dict(date=val('date','-u','+%FT%TZ'),head=a['head'],base=a['base'],branch=val('git','branch','--show-current'),status='ready for coordinator release',policy=policy,model=t['model'],effort=t['effort'],effective_window=t['model_context_window'],peak=t['peak_last_total_tokens'],server_identity_independently_verified=False,free_bytes=free,guard_min_free=10*1024**3,guard_ceiling=2*1024**3,admission_total=a['total'],admission_sha256=s((c/'admission.json').read_bytes()),input_count=len(rows),provenance=types,aliases='all direct links resolved; copied views matched donor; index and exact changed product scope verified',node=val('node','-v'),npm=val('npm','-v'),skills=val('git','-C',str(Path.home()/'agent-skills'),'rev-parse','HEAD'))
assert info['node']=='v26.13.0' and info['npm']=='11.20.0'
(c/'startup-ready.json').write_text(json.dumps(info,indent=2)+'\n');print(info)
