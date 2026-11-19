import sys,re,json
from pathlib import Path
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a1-repair-plan').resolve()))
import measure as x
m=x.m
r=x.plan('blind-A1')
early=[(k,m.body[k]) for k in r['stages']['before']]
for p in sorted(x.A1_ADRS):
    hit=[]
    for frag in re.split(rb'(?<=[.!?])\s+|\n',m.body[p]):
        if len(frag.strip())<64: continue
        carry=[k for k,b in early if frag.strip() in b]
        if carry: hit.append((frag[:160].decode(),carry))
    print(Path(p).name,'overlap',hit)
for k,b in early:
    if not (k.startswith('docs/') or k.startswith('view:') or k=='AGENTS.md') or len(b)>150000:continue
    snippets=[]
    for l in b.decode().splitlines():
        if re.search(r'R[1-6] (?:audit|author|repair)|on the (?:fixed|corrected|repaired) |final head passed|(?:repaired|corrected|implemented) (?:the |in |by )',l,re.I) and any(v in l.lower() for v in ('admin01a1','shell','reader','registration','teardown','pending proof','stalled','workbench','mailbox','request')):
            snippets.append(l[:350])
    if snippets: print('possible',k, snippets[:5])
