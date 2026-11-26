"""Read only Git, rendered role packets and planning selectors. Local documentary controls."""
import hashlib,json,re,subprocess,sys,os
from pathlib import Path
from unittest.mock import patch
from functools import lru_cache
import tiktoken
C=Path(__file__).parent
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a1-repair-plan').resolve()))
import check_plan as ck
x,m=ck.x,ck.m
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*args):return subprocess.check_output(['git',*map(str,args)])
enc=[tiktoken.get_encoding(k) for k in ('cl100k_base','o200k_base')]
@lru_cache(None)
def count(b):return max(len(e.encode(b.decode(),disallowed_special=())) for e in enc)
def price(row):
    listing=[x.listing(ks,row['role'],s,row['binding'],row['aliases'][s]).encode() for s,ks in row['stages'].items()]
    sub=1000+sum(map(count,listing))+sum(row['work'].values())+sum(count(m.body[k]) for ks in row['stages'].values() for k in ks)
    assert row['margin8']==(sub*8+99)//100 and row['total']==sub+row['margin8']
    return row['total']
role='blind-A1'
cfg=C/'blind-control-release.json'; approved=C/'blind-control-receipt.json'
base,head=x.ORIGINAL,x.OBSERVED
row=x.release_plan(role,cfg)
out=C/'independent-before'
x.emit(role,'before',out,row,approved)
ck.verify_directory(role,'before',out,cfg,approved)
listing=(out/'inputs.txt').read_text().splitlines()
keys={}; alias={}
for line in listing[1:]:
    if line.startswith('Complete '):
        name,i,l,h=re.fullmatch(r'Complete (.+): (\d+.txt) bytes \[(\d+),(\d+)\)\.',line).groups()
        alias[name]=(i,int(l),int(h))
    else:
        i,key=line.split('  ',1)
        keys[key]=i
def read(k):
    if k in keys:return (out/keys[k]).read_bytes()
    i,l,h=alias[k]
    return (out/i).read_bytes()[l:h]
hits=[]
raw=git('diff','--raw','-z','--no-abbrev','--no-renames',base,head,'--',':!docs',':!AGENTS.md').split(b'\0')[:-1]
for meta,path in zip(raw[::2],raw[1::2],strict=True):
    p=path.decode();u,v,b1,b2,s=meta.decode()[1:].split()
    final=read(p)
    assert git('cat-file','blob',b2)==final
    delivered=read(f'diff {base}..{head} {p}')
    source=git('diff','--no-color','--no-renames','--full-index','--no-ext-diff','--no-textconv',base,head,'--',p)
    k=f'diff {base}..{head} {p}'
    receipt=m.provenance[k]
    assert (u,v,b1,b2,s)==tuple(receipt[a] for a in ('old_mode','mode','old_blob','blob','status'))
    if s=='A':
        header,marker,note=delivered.rpartition(b'Added lines from complete file ')
        assert marker and note==path+b'; original Git patch SHA-256 '+sha(source).encode()+b'.\n'
        assert b'new file mode '+v.encode() in header
        rest=b''.join(b'+'+t+b'\n' for t in final.split(b'\n')[:-1])
        if final and not final.endswith(b'\n'):
            rest+=b'+'+final.rsplit(b'\n',1)[-1]+b'\n\\ No newline at end of file\n'
        recovered=header+rest
    else:
        assert s=='M';recovered=delivered
    assert recovered==source and sha(source)==receipt['patch_sha256']
    hits.append((p,s,b2,sha(source)))
assert len(hits)==47 and sum(s=='A' for p,s,_,_ in hits)==40
assert sum(k.startswith('diff ') for k in keys)==47
print('Disk listing and phase bodies recovered every product final and all 47 patches; range identities SHA256',sha(json.dumps(hits).encode()),'alias coordinates',len(alias))
fore=json.loads((C/'materials-before/054.txt').read_bytes())
for n,v in fore.items():
    r=x.plan(n)
    assert all(r[k]==v[k] for k in v) and price(r)==v['total']
print('Independent tokenizers and arithmetic match all nine forecasts; blind forecast and actual',fore[role]['total'],price(row))
# Re-price full blind role after introducing one synthetic raw range entry at a time.
# Only the extra entry is substituted. Actual old 47 and all historic docs remain in range.
original_entries=x.changed_entries(base,head); realpatch=x.git_patch; realgit=m.git
def noindex(a,b):
    z=subprocess.run(['git','diff','--no-index','--no-color','--full-index','--no-ext-diff','--no-textconv','--',str(a),str(b)],stdout=subprocess.PIPE)
    assert z.returncode==1
    return z.stdout
null=Path('/dev/null'); temp=C/'edge-price';temp.mkdir()
def value(b):
    return git('hash-object','--stdin') if b is None else hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()
for name,old,new,xold,xnew in [('new',None,b'first\r\nlast',False,True),('edit',b'first\nremoved\n',b'first\ninserted\n',False,False),('deleted',b'gone',None,False,False),('mode',b'identical\n',b'identical\n',False,True),('empty',None,b'',False,False)]:
    a,b=temp/(name+'.old'),temp/(name+'.final')
    if old is not None:a.write_bytes(old);a.chmod(0o755 if xold else 0o644)
    if new is not None:b.write_bytes(new);b.chmod(0o755 if xnew else 0o644)
    p=str(b)
    delta=noindex(a if old is not None else null,b if new is not None else null)
    ent=dict(status='D' if new is None else 'A' if old is None else 'M',old_mode='000000' if old is None else '100755' if xold else '100644',mode='000000' if new is None else '100755' if xnew else '100644',old_blob='0'*40 if old is None else value(old),blob='0'*40 if new is None else value(new))
    with patch.object(x,'changed_entries',return_value={**original_entries,p:ent}),patch.object(x,'git_patch',side_effect=lambda lb,lh,lp:delta if lp==p else realpatch(lb,lh,lp)),patch.object(m,'git',side_effect=lambda *args:new if args==('cat-file','blob',ent['blob']) and new is not None else realgit(*args)):
        extra=x.release_plan(role,cfg);key=f'diff {base}..{head} {p}'
        assert extra['work']==row['work'] and key in extra['stages']['before'] and (p in extra['changed'])==(new is not None)
        if ent['status']=='A':
            assert m.body[key].startswith(x.addition_header(delta,new)) and sha(delta).encode() in m.body[key]
        else:assert m.body[key]==delta
        print('Full-role edge',name,price(extra),extra['margin8'])
# Delivered early body integrity controls through actual manifest, approved receipts, emit and verification.
cfgdata=json.loads(cfg.read_bytes());wrapper=C/'independent-wrapper.txt'
passage=(C/'materials-before/031.txt').read_bytes().split(b'5. A current scope-losing')[1].split(b'Invalid registration')[0]
wrapper.write_bytes(passage)
spec=dict(cfgdata,extra=cfgdata['extra']+[dict(phase='before',path=str(wrapper),sha256=sha(passage))]);poison=C/'injection-release.json';poison.write_text(json.dumps(spec))
injected=x.release_plan(role,poison)
receipt=C/'injection-receipts.json';receipt.write_text(json.dumps(x.receipts({role:injected})))
assert all(passage not in (out/v).read_bytes() for v in keys.values())
ck.reject('A1 author account before freeze',lambda:x.emit(role,'before',C/'refused',injected,receipt))
ck.reject('A1 author account before freeze',lambda:ck.verify_directory(role,'before',out,poison,receipt))
print('R2 exact interior quote omitted with intact positive; adding it as actual early wrapper fails both emit and verify even with fresh matching receipts.')
