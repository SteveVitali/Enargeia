"""Independent source comparisons in the reviewer's detached checkout."""
import sys,json,copy,os
from pathlib import Path
from dataclasses import asdict
from hashlib import sha256
from collections import Counter
sys.path.insert(0,str(Path.cwd()/'docs/build/planning/v09/admin01a-split'))
import registry_inputs as original
from engine.admin.admin01a1.catalog import catalog
from engine.admin.admin01a1.account_contract import account_operations
import check_accounts,check_envelopes
def encoded(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
def eq(label, actual, expected):
    if encoded(actual)!=encoded(expected): raise ValueError(label)
base=Path('docs/design/platform_v0_5')
bindings=json.loads((base/'browser-permission-bindings.json').read_bytes())['operations'][18:25]
rows=json.loads((base/'account-operations.json').read_bytes())['operations'][:7]
api=json.loads((base/'account.openapi.json').read_bytes())
defs=json.loads((base/'activation.schema.json').read_bytes())['$defs']
for r,b in zip(rows,bindings,strict=True):
    k=r['operation_id'];op=account_operations()[k];wire=api['paths'][r['path']][r['method']]
    assert op.name==wire['operationId']==b['operation_id']==k
    for field in ('path','success_status','request_schema','response_schema'):
        eq(k+'/'+field,getattr(op,field),r[field])
    assert (op.method,op.owner_required,op.proof,op.current_checks,op.recent_auth_seconds)==(r['method'].upper(),r['owner_session_required'],b['permission_or_proof'],b['current_checks'],b['recent_auth_seconds'])
    assert op.fields==tuple(defs[r['request_schema']]['required'])
    assert op.security==tuple(tuple(x) for x in wire['security'])
print('seven actual account adapter associations match original routes, proofs, status, request/response, fields, security and current checks')
expected_account = ['browser rows']*8+['owner rows']*2+['VerifyMailboxRequest','AccountResult','ArtifactRef','RecoveryRequest','CompleteRecoveryRequest','source digests']+['documentary lifecycle']*5
def account_reject(label, fn):
    try:fn()
    except ValueError as e:
        assert str(e)==expected_account.pop(0),(label,str(e));print('account', label, str(e))
        return label
    raise AssertionError(label)
check_accounts.reject=account_reject;check_accounts.main();assert not expected_account
envelope_cases=[]
def envelope_reject(label,fn):
    try:fn()
    except ValueError as e:
        text=str(e)
        if label.startswith('/') or label=='unknown extension omitted' or 'substituted' in label:
            frame=sys._getframe(1).f_locals
            stage=original.STAGES[frame['index']]
            key=frame['key']
            if label=='unknown extension omitted':
                required='O208 full HTTP envelope differs for '+frame['ids'][-1]
            elif fn is original.consumer_bindings or fn is original.semantic_registration:
                required=f'{stage} full HTTP source identity differs'
            else:
                required=f'{stage} full HTTP envelope differs for {key}'
            assert text==required,(label,text,required)
        elif label in ['O207','O208']:assert text=='wrong milestone stage'
        elif label=='typed Problem body substitution': assert text=='wrong effective typed definition'
        elif label=='kind-closure':assert text=='wrong semantic permission contract'
        elif label=='typed reader':assert text=='wrong original typed GET or owner'
        elif label=='wire-method join':assert 'interpreted envelope differs' in text
        else: assert label in ('original protocol join','nonempty applied era') and text=='wrong operation-specific stage protocol bindings'
        envelope_cases.append((label,text));print('envelope',label,text)
        return label
    raise AssertionError(label)
check_envelopes.reject=envelope_reject;check_envelopes.run()
owners=json.loads(Path('docs/build/planning/v09/operation-owners.json').read_bytes())
records=[]
for idx,stage in enumerate(original.STAGES):
    cat=catalog(stage)
    book=original.stages('E201-capabilities')[idx]
    contracts=original.stages('E201-contracts')[idx]
    md,ops,_=original.original_http_oracle()[idx]
    assert len(book['capabilities'])==84 and len(book['resource_registry'])==70 and len(owners)==len(ops)==len(cat.operation_ids)==478
    assert sum(len(d['operation_ids']) for d in book['capabilities'])==772 and len(book['inherited_manual_duties'])==28
    eq(stage+' manifest',cat.manifest(),book)
    eq(stage+' metadata',cat.http_metadata(),json.loads(md))
    assert set(cat.operation_ids)==set(owners)==set(ops)
    bindings={}
    for d in book['capabilities']:
        assert d['operation_ids']==[o['operation_id'] for o in d['operations']]
        for b in d['operations']:
            k=b['operation_id'];eq(stage+' repeated membership',bindings.setdefault(k,b),b)
    for k in ops:
        op=cat.operation(k);h=json.loads(ops[k]);b=bindings[k]
        eq(stage+' owner',op.handler,owners[k]);eq(stage+' binding',op.binding(),b)
        eq(stage+' wire',op.http(),h);eq(stage+' permission',op.permission,h['operation']['x-current-permission'])
    for alias,target in book['operation_aliases'].items():assert cat.alias(alias) is cat.operation(target)
    eq(stage+' study',cat.study_enforcement(),contracts['x-study-enforcement'])
    eq(stage+' kind permissions',cat.kind_permissions(),contracts['x-authoring-kind-permissions'])
    eq(stage+' guards',cat.guard_definitions(),{n:original.indexed(n+'-owner-overlay')[0]['handler_guards'] for n in original.STAGES[1:idx+1]})
    assert cat.source_identities()==original.header()
    records.append((stage,cat.version,sha256(encoded(book)).hexdigest()))
for stage,version,h in records:
    assert sha256(encoded(catalog(stage,expected_version=version).manifest())).hexdigest()==h
    print('source/product',stage,478,84,70,772,28,h)
assert catalog().bootstrap()==original.read_adapter()
print('three complete eras, 1434 full HTTP associations, aliases, full semantics and historical pinned versions passed')

