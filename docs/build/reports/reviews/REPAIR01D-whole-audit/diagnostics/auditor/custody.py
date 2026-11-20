import hashlib,json,subprocess
from pathlib import Path
d=Path(__file__).resolve().parent;c=d.parents[1];w=d/'tree'
a=json.loads((c/'admission.json').read_bytes())
pk=json.loads((c/'patch-custody.json').read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(w),*args])
actual={}
for row in a['inventory']+a['aliases']:
    body=(c/'early'/row.get('file',row.get('donor'))).read_bytes()
    if 'offset' in row:body=body[row['offset']:row['offset']+row['bytes']]
    assert sha(body)==row['sha256']
    actual[row['source']]=body
for path in a['changed_code']:
    assert actual[path]==(w/path).read_bytes()
    assert git('hash-object',str(w/path)).strip()==git('rev-parse',a['head']+':'+path).strip()
    p=next((p for p in pk['patches'] if p['path']==path),None)
    diff=git('diff','--no-ext-diff','--no-renames',a['base'],a['head'],'--',path)
    if p:
        raw=actual[path]; lines=raw.splitlines(True); chunks=[]; display=[]
        assert sha(raw)==p['final_sha256']
        for s in p['segments']:
            if 'literal' in s:
                chunks.append(s['literal'].encode());display.append(chunks[-1]);continue
            assert s['final_path']==path
            x,y=s['byte_range'];i,j=s['line_range']
            assert raw[x:y]==b''.join(lines[i-1:j]) and x==sum(map(len,lines[:i-1]))
            run=b''.join(b'+'+t for t in lines[i-1:j])
            assert sha(raw[x:y])==s['raw_sha256'] and sha(run)==s['plus_run_sha256']
            chunks.append(run)
            display.append(f'+[Full added lines: {path}:{i}-{j}; final-body bytes[{x},{y}); prefix each line with +; SHA256 {sha(run)}]\n'.encode())
        assert b''.join(chunks)==diff and sha(diff)==p['patch_sha256']
        assert b''.join(display)==actual['Complete actual patch with duplicate added lines referenced in mandatory final body '+path]
    else:
        meta=actual['Added-file Git metadata '+path]
        header=meta.split(b'Full added lines are the complete final body ')[0]
        assert sha(diff).encode() in meta and diff==header+b''.join(b'+'+t for t in actual[path].splitlines(True))
# Research, design sources, exact pinned packages and fixture oracles: compare Git tree IDs without printing bodies.
paths=['docs/research','docs/design','docs/2_canonical_design_spec_v0.9.1.md','docs/build/planning/v09/packets','engine/data','engine/semantics','engine/foundation/fund01_1','engine/foundation/fund01_2','engine/foundation/fund02_1','engine/foundation/fund02','engine/foundation/fund04','engine/foundation/amend01','tools/generate_workbench_wire.py','frontend/src/wire.generated.ts','frontend/package-lock.json','uv.lock']
for path in paths:assert git('rev-parse',a['base']+':'+path)==git('rev-parse',a['head']+':'+path),path
print(json.dumps({'head':a['head'],'base':a['base'],'tree':git('rev-parse','HEAD^{tree}').decode().strip(),'final_paths':len(a['changed_code']),'modified_covered':len(pk['patches']),'added_covered':len(a['changed_code'])-len(pk['patches']),'equal_trees_or_blobs':paths}))
