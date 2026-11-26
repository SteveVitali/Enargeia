"""Documentary checks only. Run from Enargeia with cached tiktoken, python -B."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
import tiktoken
d=Path(__file__).parent
pkg=Path('docs/build/planning/v09/admin01a1-repair-plan').resolve()
sys.path.insert(0,str(pkg))
import check_plan as ck
x,m=ck.x,ck.m
sha=lambda b:hashlib.sha256(b).hexdigest()
receipt=json.loads((pkg/'fit.json').read_bytes())
enc=[tiktoken.get_encoding(k) for k in ('cl100k_base','o200k_base')]
def count(b):
    return max(len(e.encode(b.decode(),disallowed_special=())) for e in enc)
before=d/'before'
ck.verify_directory('planning-recheck','before',before)
assert (d/'inputs-before.md').read_bytes()==(before/'inputs.txt').read_bytes()
all_rows={role:x.plan(role) for role in x.ROLES}
for i in receipt['inventory']:
    k,n,h,c,o,*_=i
    b=m.body[k]
    assert (len(b),sha(b),x.counts(b))==(n,h,(c,o))
results={}
for name,info in receipt['roles'].items():
    row=x.plan(name)
    b=sum(row['work'].values())+1000
    for phase,keys in info['stages'].items():
        ks=[receipt['inventory'][n][0] for n in keys]
        assert ks==row['stages'][phase]
        b+=sum(count(m.body[k]) for k in ks)+count(x.listing(ks,name).encode())
        for k,(parent,a,z) in info['aliases'][phase].items():
            child=receipt['inventory'][int(k)][0]; owner=receipt['inventory'][parent][0]
            assert owner in ks and m.body[owner][a:a+z]==m.body[child]
    price=b+(8*b+99)//100
    assert price==info['total']==row['total']
    results[name]=price
print('All current receipts, same-phase aliases, role prices and 194 rendered bodies agree.', results,flush=True)
for paths in [('test_mount.py',),('test_owner_eligibility.py',),('test_identity.py',),('test_mount.py','test_owner_eligibility.py'),('test_mount.py','test_owner_eligibility.py','test_identity.py')]:
    ps=[(m.U if p=='test_identity.py' else m.T)+p for p in paths]
    total=x.plan('author',ps)['total'];print('changed-file sensitivity',paths,total,700000-total,flush=True)
blind=x.plan('blind-A1')
stage=blind['stages']['before']
for prefix in ('035','036','037','038','039','040'):
    k=next(k for k in stage if 'ADR-'+prefix in k)
    print('blind ADR',prefix,len(m.body[k]),sha(m.body[k]),flush=True)
# The checker positively requires the mixed extracts in the blind phase.
k=next(k for k in stage if 'ADR-040' in k)
claim=m.body[k].split(b'5. A current scope-losing')[1].split(b'Invalid registration')[0]
assert b'A replacement during a stalled diagnostic cancels its reader.' in claim
ck.phase_check('blind-A1',blind,m.body)
changed=m.body.copy();changed[k]=changed[k].replace(claim,b'')
try:ck.phase_check('blind-A1',blind,changed)
except ValueError as e: print('Withhold ADR040 solution claim only:',str(e),flush=True)
else: raise RuntimeError('missing governing-clause refusal')
# Original success used; preserve exact file name and byte length with one changed character.
tmp=d/'bad-body'
assert not tmp.exists()
# Verify a tampered virtual evidence map; do not duplicate dispatched files.
key=next(k for k in stage if '16.4' in k); changed=m.body.copy(); changed[key]=changed[key].replace(b'503',b'502')
try:ck.phase_check('blind-A1',blind,changed)
except ValueError as e:print('Corrupted original 503 table:',str(e),flush=True)
else: raise RuntimeError('corrupt original table accepted')
