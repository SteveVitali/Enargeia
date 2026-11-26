"""Independent documentary oracle via pinned source utilities. Product output is the candidate."""
from pathlib import Path
import copy, hashlib, json, sys
root=Path.cwd()
sys.path[:0]=[str(root),str(root/'docs/build/planning/v09/admin01a-split')]
import registry_inputs as original
from engine.admin.admin01a1.catalog import catalog
dest=Path(__file__).resolve().parent
owners=json.loads((root/'docs/build/planning/v09/operation-owners.json').read_bytes())
def raw(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def equal(label,x,y):
    if raw(x)!=raw(y):
        raise ValueError(label)
def control(label,x,y):
    equal(label,x,y)
    if isinstance(x,list):
        changed=list(x)
        if changed:changed[0]=None if x[0] is not None else False
        else:changed.append(False)
    elif isinstance(x,dict):
        changed=dict(x)
        changed[next(iter(x),'changed')]=['altered']
    else:
        changed=None if x is not None else 'different'
    try:
        equal(label,changed,y)
    except ValueError as e:
        assert e.args==(label,)
        negatives.append(label)
    else:raise AssertionError(label)
books=original.stages('E201-capabilities')
apis=original.stages('E201-openapi')
schemas=original.stages('E201-contracts')
negatives=[]
results=[]
for i,stage in enumerate(('original','O207','O208')):
    book,api,schema=books[i],apis[i],schemas[i]
    c=catalog(stage)
    emitted=c.manifest()
    equal('manifest',emitted,book)
    eqmeta={k:v for k,v in api.items() if k!='paths'}
    equal('HTTP metadata',c.http_metadata(),eqmeta)
    equal('kind/action',c.kind_permissions(),schema['x-authoring-kind-permissions'])
    equal('study',c.study_enforcement(),schema['x-study-enforcement'])
    equal('guards',c.guard_definitions(),{s:original.indexed(s+'-owner-overlay')[0]['handler_guards'] for s in ('O207','O208')[:i]})
    for alias,target in book['operation_aliases'].items():
        assert c.alias(alias) is c.operation(target)
    joined={}
    for descriptor in book['capabilities']:
        for row in descriptor['operations']:
            op_id=row['operation_id']
            method,path=row['method'].lower(),row['route']
            wire=api['paths'][path][method]
            op=c.operation(op_id)
            association={'method':method,'path':path,'operation':wire}
            equal('HTTP association '+op_id,op.http(),association)
            equal('capability binding '+op_id,op.binding(),row)
            assert wire['operationId']==op.id==op_id and op.handler==owners[op_id]
            assert row['permission']==op.permission==wire['x-current-permission']
            assert row['effect_owner']==wire['x-effect-contract']['owner']
            joined[op_id]=op
    counts=[len(book['capabilities']),len(book['resource_registry']),sum(len(d['operations']) for d in book['capabilities']),len(joined),len(book['inherited_manual_duties'])]
    assert counts==[84,70,772,478,28] and set(joined)==set(owners)==set(c.operation_ids)
    assert c is catalog(stage) and catalog(stage,expected_version=c.version).version==c.version
    results.append({'stage':stage,'counts':counts,'manifest_sha256':hashlib.sha256(raw(emitted).encode()).hexdigest()})
    if stage=='O208':
        equal('bootstrap',c.bootstrap(),original.read_adapter()) if list(c.bootstrap())!=list(original.read_adapter()) else None
        # Seven named schema closures are a dictionary; registry discovery order does not change the field association.
        assert c.bootstrap()==original.read_adapter()
        for k in ('operations_count','fixed_denominator_rule','pruned_operations','route_aliases','operation_aliases','study_protocol_binding','milestone_protocol_binding'):
            control('manifest '+k,emitted[k],book[k])
        for key in ('capabilities','resource_registry','inherited_manual_duties'):
            for field in book[key][0]:
                control(key+' '+field,emitted[key][0][field],book[key][0][field])
        for field in ('method','route','request_schema','response_schema','permission','effect_owner'):
            row=book['capabilities'][0]['operations'][0]
            control('operation '+field,joined[row['operation_id']].binding()[field],row[field])
print(json.dumps({'comparisons':results,'independent_substitutions':len(negatives),'negative_labels':negatives},indent=2))
