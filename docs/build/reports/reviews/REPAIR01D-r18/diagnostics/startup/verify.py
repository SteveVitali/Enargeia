import hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
c=Path(__file__).resolve().parents[2]
a=json.loads((c/'admission.json').read_text()); t=json.loads((c/'telemetry.json').read_text()); r=json.loads((c/'runtime.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
get=lambda *cmd:subprocess.check_output(cmd)
head=get('git','rev-parse','HEAD').decode().strip()
branch=get('git','branch','--show-current').decode().strip()
assert head==a['head']==r['initial_head'] and not get('git','status','--porcelain','--untracked-files=no')
assert sha(get('python3',str(Path.home()/'.codex/scripts/codex-policy.py')))==sha((c/'personal-policy.md').read_bytes())==r['policy_sha256']
assert {k:v for k,v in a.items() if k!='inventory'}==json.loads((c/'admission-summary.json').read_text())
assert t['thread_id']==os.environ['CODEX_THREAD_ID'] and t['model_context_window']==828400 and t['effort']=='high' and t['model']=='gpt-6.2-astra'
sys.path.insert(0,'docs/build/planning/v09/admin01a-split')
import inputs
manifest=''
for v in a['inventory']:
 f=v['file']; label=v['source']; manifest+=f+'  '+label+'\n'; p=c/'early'/f
 assert p.resolve()==p and not p.is_symlink()
 b=p.read_bytes(); assert len(b)==v['bytes'] and sha(b)==v['sha256']
 pv=v.get('provenance') or {}
 if 'byte_ranges' in pv:
  raw=Path(pv['path']).read_bytes();assert sha(raw)==pv['source_sha256'];assert b==b'\n'.join(raw[i:j] for i,j in pv['byte_ranges'])
 elif 'git' in pv:assert b==get('git','show',pv['git'])
 elif f[:3] in ('020','021'):
  m=re.fullmatch(r'view: (.+) sha256 (\w+) lines (\d+)-(\d+)',label); raw=Path(m[1]).read_bytes();assert sha(raw)==m[2] and b.strip()==b'\n'.join(raw.splitlines()[int(m[3])-1:int(m[4])]).strip()
 elif f[:3] in ('022','023','024'):
  obj=inputs.contribution_clauses('A1') if f.startswith('022') else inputs.requirements('A1','requirements-owner.json' if f.startswith('023') else 'requirements.json')
  assert json.loads(b)==json.loads(json.dumps(obj))
 elif f.startswith('029'):
  rows=[l.split('|') for l in Path('docs/tickets/DEFERRALS.md').read_text().splitlines() if l.startswith('| D-')]
  assert b.decode()==''.join('| '+' | '.join(x[i].strip() for i in (1,2,3,4,5))+' |\n' for x in rows)
 elif f.startswith('032'):assert b==get('git','diff','--no-ext-diff',a['base'],head,'--',*a['changed_code'])
 elif f.startswith('050'):assert b==(c/'prompt.md').read_bytes()
 elif f.startswith('028'):assert '320' in b.decode() and '200' in b.decode()
 else:assert Path(label).read_bytes()==b
assert manifest==(c/'early/inputs.txt').read_text()
names=get('git','diff','--name-only',a['base'],head).decode().splitlines();assert [x for x in names if not x.startswith('docs/')]==a['changed_code']
assert get('git','-C',str(Path.home()/'agent-skills'),'rev-parse','HEAD').decode().strip()=='e981ec57d487a2c41d416672483b5a4df15b1233'
disk=shutil.disk_usage(c).free;assert disk>4000000000
date=get('date','-u','+%FT%TZ').decode().strip()
data=dict(date=date,head=head,branch=branch,admission_sha256=sha((c/'admission.json').read_bytes()),inputs_verified=len(a['inventory']),admission_total=a['total'],policy_sha256=r['policy_sha256'],skill_revision='e981ec5',runtime=t,server_model_effort_independently_verified=False,free_bytes=disk,tracked_clean=True,alias_check='physical regular early files, path/range/git/explicit selector bindings checked; 028 is supplied operator qualification',independence='dispatch metadata included coordinator-stated head, run-state and seven-range claim; no prior findings, rationale, probes or run ledger read')
(c/'startup-ready.json').write_text(json.dumps(data,indent=2)+'\n')
print(date, head, len(a['inventory']), disk)
