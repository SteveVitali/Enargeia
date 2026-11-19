"""Measure the real non-documentary historical range in the corrected release selector."""
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a1-repair-plan').resolve()))
import measure as x
m=x.m
git=m.git
base=git('rev-parse',m.ORIGIN).decode().strip()
nameargs=('diff','--no-renames','--name-status',base,'HEAD')
# Only the already-known non-documentary range. A full coordinator release separately
# classifies AGENTS and docs. No new source/test change or report is assumed.
rows=git(*nameargs,'--',':!docs',':!AGENTS.md').decode().splitlines()
assert all('/private/' not in row for row in rows)
def productgit(*args):
    if args==nameargs: return ('\n'.join(rows)+'\n').encode()
    return git(*args)
baseline=x.plan('blind-A1')
with patch.object(m,'git',productgit):
    full=x.plan('blind-A1',base=base)
print('snapshot blind',baseline['measured'],baseline['total'])
print('real historical product delta only',len(rows),'paths',sum(row.startswith('A\t') for row in rows),'added',full['measured'],full['packing'],full['total'])
ps=[p for p in full['stages']['before'] if p.startswith('diff ')]
print('delivered diff cost',sum(x.cost(m.body[p]) for p in ps))
for name in ('frontend/package-lock.json','frontend/src/client.ts'):
    p=next(p for p in ps if p.endswith(' '+name))
    print(name,'whole',x.cost(m.body[name]),'plus diff',x.cost(m.body[p]))
assert not git('diff','--name-only',m.PRODUCT,'HEAD','--',':!docs',':!AGENTS.md').strip()
import hashlib
import check_plan as ck
# Verify that the expensive new-file patch payload is reconstructible from exactly
# the already required final regular file, with git metadata retained separately.
total_dup=0
for line in rows:
    status,name=line.split('\t')
    if status!='A':continue
    raw=git('show','HEAD:'+name)
    patchbytes=git('diff','--full-index','--no-ext-diff','--no-textconv',base,'HEAD','--',name)
    meta,sep,body=patchbytes.partition(b' @@\n')
    if raw:
        assert sep and b'\n@@ -0,0 ' in meta
        lines=raw.split(b'\n');eof=lines.pop()
        built=b''.join(b'+'+v+b'\n' for v in lines)
        if eof:built+=b'+'+eof+b'\n\\ No newline at end of file\n'
        assert meta+sep+built==patchbytes
    else:assert not sep
    total_dup+=x.cost(patchbytes)-x.cost(meta+sep)
print('40 added-file patch bodies reconstruct exactly from final Git blobs and retained metadata; payload-only tokens over metadata',total_dup)
role='independent'
row=x.plan(role,extra=[('before',str(Path(__file__).parent/'startup-ready.json'))])
class Directory:
    def __truediv__(self,key):
        assert key=='inputs.txt';return self
    def read_text(self):
        return x.listing(row['stages']['before'],role)
try:ck.verify_directory(role,'before',Directory())
except ValueError as e:
    assert str(e)=='phase listing'
    print('Baseline verifier rejects the calculator’s legitimate actual release with one additional dispatch wrapper:',e)
else:raise AssertionError('expected baseline-only verifier')
# Separate, illustrative lower-duplication rendering. Keep the original path/status/mode/
# hunk range, exact patch digest and a link to the same-phase final file already supplied.
initial=full['measured']['before']
for line in rows:
    status,name=line.split('\t')
    if status!='A':continue
    k=next(k for k in full['stages']['before'] if k.startswith('diff ') and k.endswith(' '+name))
    assert name in full['stages']['before'] or name in full['aliases']['before']
    dbytes=m.body[k]
    meta,sep,_=dbytes.partition(b' @@\n')
    pointer=(f'Added lines come from the complete final file {name}. Preserve line endings, including the Git end-of-file marker. '
             f'Exact full Git patch SHA256 {hashlib.sha256(dbytes).hexdigest()}.\n').encode()
    initial+=x.cost(meta+sep+pointer)-x.cost(dbytes)
subtotal=initial+full['measured']['after']+full['packing']+sum(full['work'].values())
print('Illustrative verified added-file representation at this product-only range; same work, listings and margin',initial,subtotal+(subtotal*8+99)//100)
