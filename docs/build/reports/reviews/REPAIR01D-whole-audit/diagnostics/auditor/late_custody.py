import json,sys,subprocess,hashlib
from pathlib import Path
d=Path(__file__).resolve().parent;c=d.parents[1];w=d/'tree';root=Path('/Users/stevenvitali/Enargeia')
def sha(b):return hashlib.sha256(b).hexdigest()
def pathhash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe(p):
    assert '\n' not in str(p) and '/private/' not in ('/'+str(p)).replace('/private/tmp/','/tmp/')
def git(*args):return subprocess.check_output(['git','-C',str(w),*args])
def revkey(r,p):return git('rev-parse',r+':'+p).decode().strip()
def read_blob_hash(proc,expression):
    proc.stdin.write((expression+'\n').encode());proc.stdin.flush()
    oid,kind,count=proc.stdout.readline().split();assert kind==b'blob';left=int(count);h=hashlib.sha256()
    while left:
        b=proc.stdout.read(min(left,65536));assert b;h.update(b);left-=len(b)
    assert proc.stdout.read(1)==b'\n'
    return oid,int(count),h.hexdigest()
index=json.loads((c/'late-inventory.json').read_bytes())
assert (c/'release-late').is_file()
verified=[]
for r in index:
    q=Path(r['path']);assert q.parent==c/'late' and q.stat().st_size==r['bytes'] and pathhash(q)==r['sha256']
    record=r.get('scope');s=r['source'].split(' [',1)[0];p=root/s;safe(p)
    if record and 'byte_ranges' in record:
        raw=p.read_bytes();assert sha(raw)==record['source_sha256'] and b'\n'.join(raw[i:j] for i,j in record['byte_ranges'])==q.read_bytes()
    elif record and 'original_sha256' in record:
        assert pathhash(root/record['original'])==record['original_sha256']
    elif ' [header' not in r['source']:assert pathhash(p)==r['sha256']
    else:
        assert '\n'.join(x for x in p.read_text().splitlines() if x.startswith(('#','| Ticket')) or 'ADMIN01A1' in x or 'REPAIR01D' in x)+'\n'==q.read_text()
for i in (62,69):
    r=index[i-1];p=root/r['scope']['original'];obj=json.loads(p.read_bytes());parent=p.parent
    assert pathhash(parent/'findings.md')==obj['findings_sha256'] and pathhash(parent/'coverage.md')==obj['coverage_sha256']
    for file,digest in obj['evidence_sha256'].items():
        safe(file);assert not Path(file).is_absolute() and '..' not in Path(file).parts;assert pathhash(parent/file)==digest
    jb=json.loads((parent/'handback.json').read_bytes())
    for file,digest in jb.get('late_evidence_sha256',{}).items():
        safe(file);assert not Path(file).is_absolute() and '..' not in Path(file).parts;assert pathhash(parent/file)==digest
    with subprocess.Popen(['git','-C',str(w),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        for file,digest in obj['file_sha256'].items():safe(file);assert read_blob_hash(proc,obj['head']+':'+file)[2]==digest
        proc.stdin.close();assert proc.wait()==0
    verified.append([i,len(obj['evidence_sha256']),len(obj['file_sha256']),len(jb.get('late_evidence_sha256',{}))])
inventory=w/'docs/build/reports/reviews/ADMIN01A1-r4/product-source-inventory.json'
items=json.loads(inventory.read_bytes());seen=set();n=0
with subprocess.Popen(['git','-C',str(w),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
    for file,equal,size,digest in items:
        safe(file);assert file not in seen and '..' not in Path(file).parts and not Path(file).is_absolute()
        seen.add(file)
        a,_,_=read_blob_hash(proc,'2027ee24bc8181620d106de97370ee98964fe2c6:'+file)
        b,count,h=read_blob_hash(proc,'4fa511c31c504f6ebbecacd1e18a6bc725daf16a:'+file)
        assert (a==b)==equal and count==size and h==digest
        n+=equal
    proc.stdin.close();assert proc.wait()==0
snap='5805a4907ee609f6a24bf8b1588b412e40bc90dc';head=git('rev-parse','HEAD').decode().strip()
changes=git('diff','--name-only',snap,head).decode().splitlines()
assert len(changes)==49 and all(p.startswith(('docs/build/','docs/adr/','docs/tickets/115d_REPAIR01D__')) for p in changes)
print(json.dumps({'named_inputs':len(index),'sha256_checked_and_portion_bound':True,'previous_review_evidence_and_product_and_late_maps':verified,'historical_rows':len(items),'equal':n,'different':len(items)-n,'authors_tested_snapshot':snap,'final_head':head,'documentary_paths':len(changes),'fixed_input_qualification':'own final suite is a fresh run; no substitution for frontend changes across other heads'}))
