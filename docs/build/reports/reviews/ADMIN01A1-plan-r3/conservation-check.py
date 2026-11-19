import hashlib,json,re
from pathlib import Path
C=Path(__file__).parent
R=C/'materials-before'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
def b(i):return (R/f'{i:03}.txt').read_bytes()
r2=dict(re.findall(rb'\| ([\w.-]+) \| `([0-9a-f]{64})`',b(40)))
for i in range(18,25):
    n=i+29
    delta=b(n).splitlines(keepends=True)
    name=delta[0].strip().split(b'/')[-1]
    new=b(i).splitlines(keepends=True);prior=[];pos=0;j=2
    while j<len(delta):
        h=re.match(rb'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@',delta[j]);assert h
        lo,sz,ln,nn=h.groups();z=int(ln)-1
        prior+=new[pos:z];assert len(prior)==int(lo)-1
        pos=z;j+=1
        while j<len(delta) and not delta[j].startswith(b'@@'):
            op=delta[j][:1];v=delta[j][1:]
            if op!=b'-': assert new[pos]==v;pos+=1
            if op!=b'+':prior.append(v)
            j+=1
        assert pos==z+int(nn or b'1')
    prior+=new[pos:];old=b''.join(prior)
    assert sha(old)==r2[name].decode()
    print(name.decode(),sha(b(i)),'r2-reconstructed',sha(old))
    if i==24:
        a=lambda raw:[*re.split(rb'(?m)(?=^[1-7]\. \*\*)',raw)]
        t,u=a(b(i)),a(old)
        assert len(t)==len(u)==8
        assert [j for j in range(8) if t[j]!=u[j]]==[5]
        print('only AC5 changed; all other criterion, ownership and close clauses byte-identical.')
    if i==22:assert old in b(i) or all(l in b(i).splitlines(True) for l in old.splitlines(True))
    if i==19:assert old.split(b'\n2. On that branch')[1]==b(i).split(b'\n2. On that branch')[1]
