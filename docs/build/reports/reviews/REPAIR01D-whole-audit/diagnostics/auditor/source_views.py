from pathlib import Path
import os,sys,json,hashlib
w=Path.cwd();d=Path(__file__).resolve().parent;c=d.parents[1];a=json.loads((c/'admission.json').read_bytes())
sys.path.insert(0,str(w/'docs/build/planning/v09/admin01a-split'))
import inputs,registry_inputs as reg,smaller_inputs as sm
semantic=reg.semantic_registration();checks=[]
def equal(a,b):return json.dumps(a,ensure_ascii=False,separators=(',',':'))==json.dumps(b,ensure_ascii=False,separators=(',',':'))
for r in a['inventory']+a['aliases']:
    label=r['source'];v=None
    if label.startswith('view: registry_inputs.semantic_registration()['):
        v=semantic[label.split('()[')[1][:-1]]
    elif label.startswith('view: inputs.requirements(A1,'):
        v=inputs.requirements('A1',label.split('A1,')[1][:-1])
    elif label=='view: inputs.contribution_clauses(A1)':
        v=inputs.contribution_clauses('A1')
    elif label=='view: smaller_inputs.account_shapes(ACCOUNT_OPS)':
        v=sm.account_shapes([r['operation_id'] for r in json.loads((w/'docs/design/platform_v0_5/account-operations.json').read_bytes())['operations'][:7]])
    elif label.startswith('view: docs/') and '#/' in label:
        path,ptr=label[6:].split('#',1)
        assert '/private/' not in path
        v=json.loads((w/path).read_bytes())
        for part in ptr.split('/')[1:]:v=v[int(part) if isinstance(v,list) else part.replace('~1','/').replace('~0','~')]
    elif label.startswith('view: registry_inputs.read_adapter'):v=reg.read_adapter()
    if v is None:continue
    b=(c/'early'/r.get('file',r.get('donor'))).read_bytes()
    if 'offset' in r:b=b[r['offset']:r['offset']+r['bytes']]
    if isinstance(v,str):assert b.decode()==v or json.loads(b)==v,label
    else:assert equal(json.loads(b),v),label
    checks.append(label)
for path,digest in [('docs/2_canonical_design_spec_v0.9.1.md','9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9'),('docs/design/engine-phase2/packet-index-v0.9.1-canonical.json','4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8')]:
    assert hashlib.sha256((w/path).read_bytes()).hexdigest()==digest
print(json.dumps({'views_verified':len(checks),'canonical_and_packet_pins_verified':True}))

