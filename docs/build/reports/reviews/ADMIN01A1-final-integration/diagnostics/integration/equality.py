from pathlib import Path
import json,subprocess,hashlib,re
d=Path(__file__).resolve().parent;c=d.parents[1];repo=Path.cwd();read=lambda p:json.loads(Path(p).read_bytes());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
a=read(c/'early/315.txt');base=a['product_test_snapshot'];head=a['head']
git=lambda *s:subprocess.check_output(['git',*s],text=True).strip()
assert git('rev-parse','HEAD')==git('-C',str(d/'worktree'),'rev-parse','HEAD')==head
assert git('-C',str(d/'worktree'),'status','--porcelain')==''
def files(commit):
 return dict((path,identity) for row in subprocess.check_output(['git','ls-tree','-rz',commit]).decode().split('\0') if row for identity,path in [row.split('\t',1)])
bef,aft=files(base),files(head);allpaths=sorted(bef.keys()|aft.keys())
changed=[p for p in allpaths if bef.get(p)!=aft.get(p)]
assert changed==a['documentary_only_differences'] and len(changed)==47
assert all(p.startswith(('docs/build/reports/reviews/REPAIR01D-r17/','docs/adr/ADR-059-','docs/adr/README.md','docs/build/LEDGER.md','docs/build/pr/REPAIR01D.md','docs/build/runs/REPAIR01D.md','docs/tickets/115d_REPAIR01D__')) for p in changed)
def rcheck(root,rows):
 root=Path(root).resolve()
 for n,h in rows.items():
  p=(root/n).resolve();assert p.is_relative_to(root) and sha(p)==h,(n,h)
m=a['receipt_sha256'];orig=Path(m['original']);assert sha(orig)==m['original_sha256']
ah=read(orig);assert ah['head']==head and ah['product_test_snapshot']==base
rcheck(ah['receipt_root'],ah['receipt_sha256'])
pr=ah['proof_reuse']['qualified_prior_control_inputs_and_receipts'];small=pr['F032_B35_copy_scope']
scope=[]
for src,paths,others,root,hashes,label in [
 (pr['prior_tested'],pr['paths'],[pr['prior_published'],pr['verified_at'],head],pr['original_receipt_root'],pr['receipt_hashes'],'44 original catalog substitutions and 46 intact, nine inert acknowledgement representations'),
 (small['source'],small['paths'],[small['baseline'],small['tested'],head],small['receipt_root'],small['receipts'],'only F032 capture-copy and B35 command/external DSN controls')]:
 entries=[p for p in files(src) if any(p==q or p.startswith(q+'/') for q in paths)]
 for h in others:assert not git('diff','--name-only',src,h,'--',*paths)
 rcheck(root,hashes)
 scope.append(dict(tested=src,compared=others,paths=paths,exact_path_count=len(entries),path_set_sha256=hashlib.sha256('\n'.join(sorted(entries)).encode()).hexdigest(),receipt_root=root,receipt_count=len(hashes),scope=label))
roles=[]
for role in read(c/'source-custody.json')['roles']:
 p=Path(role['freeze_path']);f=read(p);assert sha(p)==role['freeze_sha256'] and f['head']==role['head']
 rcheck(p.parent,f.get('evidence_sha256',f.get('files')))
 for n,h in f.get('file_sha256',{}).items():
  assert hashlib.sha256(subprocess.check_output(['git','show',f['head']+':'+n])).hexdigest()==h
 h=read(p.parent/'handback.json')
 for k in ('late_evidence','late_evidence_sha256'):
  for n,digest in h.get(k,{}).items():
   hits=[x/n for x in [p.parent,*[p.parent/'diagnostics'/q for q in ('locked','auditor','reviewer','independent')]] if (x/n).is_file()]
   assert hits and all(sha(x)==digest for x in hits)
 roles.append(role)
ci=read(d/'ci.json');action=read(d/'actions.json');prinfo=read(d/'pr.json')
assert ci['head_sha']==action['headSha']==prinfo['headRefOid']==(d/'pushed.txt').read_text().split()[0]==head
assert ci['state']=='pass' and all(r['state']=='pass' and r['head_sha']==head for r in ci['stack'])
assert prinfo['isDraft'] and prinfo['state']=='OPEN' and action['status']=='completed' and action['conclusion']=='success' and action['event']=='pull_request'
assert any(j['databaseId']==136513431049 and j['conclusion']=='success' for j in action['jobs'])
for s in ['full','lint','teardown','depth','f032','accounts','envelopes','joins','conserve','final-validators','qualified-final']:
 assert ah['attempts'][s]==0
# Directory inventories are preserved in the pinned Git trees; no duplicate hash lists.
rec=dict(head=head,tree=git('rev-parse','HEAD^{tree}'),tested=base,full_path_set_rule='all entries of git ls-tree -r on either SHA except the exact documentary paths listed here, including modes and object IDs',excluded_documentary_paths=changed,equal_count=len(allpaths)-len(changed),receipt_root=ah['receipt_root'],receipt_count=len(ah['receipt_sha256']),receipt_manifest=str(orig),receipt_manifest_sha256=sha(orig),older_scopes=scope,review_receipts=roles,checks=ci,action_attempt=action['attempt'],job=136513431049)
(d/'equality.json').write_text(json.dumps(rec,indent=2)+'\n')
print(rec['equal_count'],len(changed),rec['receipt_count'],[x['receipt_count'] for x in scope],ci['line'],prinfo['isDraft'])
