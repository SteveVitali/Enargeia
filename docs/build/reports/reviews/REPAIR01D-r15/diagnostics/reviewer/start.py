import hashlib, json, os, pathlib, shutil, subprocess
P=pathlib.Path
c=P(__file__).resolve().parents[2]; a=json.loads((c/'admission.json').read_text()); s=json.loads((c/'admission-summary.json').read_text()); assert s=={k:v for k,v in a.items() if k!='inventory'}
def call(*args): return subprocess.check_output(args)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*args):return call('git',*args)
repo=P.cwd().resolve()
t=json.loads((c/'telemetry.json').read_text()); r=json.loads((c/'runtime.json').read_text())
assert t['thread_id']==os.environ['CODEX_THREAD_ID'] and t['model']=='gpt-6.2-astra' and t['effort']=='high' and t['model_context_window']==828400
assert a['head']==git('rev-parse','HEAD').decode().strip()==r['initial_head']
policy=call('python3',str(P.home()/'.codex/scripts/codex-policy.py'));assert policy==(c/'personal-policy.md').read_bytes() and sha(policy)==r['policy_sha256'] and policy in (c/'prompt.md').read_bytes()
skill=git('-C',str(P.home()/'agent-skills'),'rev-parse','HEAD').decode().strip();assert skill=='e981ec57d487a2c41d416672483b5a4df15b1233'
iv=a['inventory']; directory=c/'early'; refs=0; ranges=0; direct=0
prev=json.loads(P('/tmp/enargeia-repair01d-full-independent-20261120T060906Z/admission.json').read_text())['inventory']
if isinstance(prev,dict):prev=prev.get('early',prev.get('before'))
old={(e['source'],e['sha256']) for e in prev}
assert (directory/'inputs.txt').read_text()==''.join(f"{x['file']}  {x['source']}\n" for x in iv)
assert len({i['file'] for i in iv})==len(iv)
for i in iv:
 p=directory/i['file']; key=i['source']; prov=i['provenance']; b=p.read_bytes()
 assert sha(b)==i['sha256'] and len(b)==i['bytes']
 if p.is_symlink():
  assert p.resolve()==P(key).resolve();direct+=1
 elif prov and 'byte_ranges' in prov:
  raw=P(prov['path']).read_bytes();assert sha(raw)==prov['source_sha256'] and b==b'\n'.join(raw[x:y] for x,y in prov['byte_ranges']);ranges+=1
 elif prov and 'git' in prov:assert b==git('show',prov['git'])
 elif key.startswith('Complete actual correction patch'):assert b==git('diff','--no-ext-diff',a['base'],a['head'],'--',*a['changed_code'])
 elif key.startswith('DEFERRALS obligation'):
  raw=P('docs/tickets/DEFERRALS.md').read_text(); assert b==''.join('| '+' | '.join(t.strip() for t in l.split('|')[1:6])+' |\n' for l in raw.splitlines() if l.startswith('| D-')).encode()
 elif key=='explicit current reviewer role': assert b==(c/'prompt.md').read_bytes()
 else:assert (key,sha(b)) in old;refs+=1
assert all((repo/p).read_bytes()==git('show',a['head']+':'+p) for p in a['changed_code'])
res=dict(date=call('date','-u','+%FT%TZ').decode().strip(),head=a['head'],branch=git('branch','--show-current').decode().strip(),policy_sha256=sha(policy),skill_head=skill,resources=dict(free_bytes=shutil.disk_usage(c).free,default_guard_bytes=256*1024**2,locked_environment_guard_bytes=2**31),local_runtime={k:t[k] for k in ('model','effort','thread_id','model_context_window','peak_last_total_tokens')},server_identity_independently_verified=False,inputs_validated=len(iv),direct_aliases=direct,ranges=ranges,source_views_with_inherited_inventory_pins=refs,admission=a['total'],status='ready for coordinator startup release')
(c/'startup-ready.json').write_text(json.dumps(res,indent=2)+'\n')
print(json.dumps(res))
