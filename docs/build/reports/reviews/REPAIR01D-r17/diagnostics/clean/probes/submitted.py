import os,json,sys
from pathlib import Path
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
import django
django.setup()
from engine.admin.admin01a1.accounts import _terms
from engine.admin.admin01a1.runtime import runtime
from engine.admin.admin01a1.terms import FIXTURE_TERMS
from engine.foundation.fund03.identity import SafeFailure
rt=runtime()
p=Path('docs/design/platform_v0_5/activation.schema.json')
shape=json.loads(p.read_bytes())['$defs']['ArtifactRef']
ref=dict(zip(shape['required'],FIXTURE_TERMS,strict=True))
def check(value,expected):
    try:answer=_terms(value,rt)
    except SafeFailure as exc:actual=(exc.status,exc.code)
    else:assert answer==rt.terms;actual=(200,'matches')
    assert actual==expected,(expected,actual)
bad=(400,'invalid_request'); mismatch=(403,'proof_required'); unavailable=(503,'current_authority_unavailable'); ok=(200,'matches')
n=0
for kind in shape['properties']['kind']['enum']:
    check(json.dumps({**ref,'kind':kind}),ok if kind=='privacy_terms' else mismatch);n+=1
for member in ('id','version'):
    for length in (0,1,255,256,257):
        check(json.dumps({**ref,member:'𝄞'*length}),mismatch if 0<length<=256 else bad);n+=1
for member in shape['required']:
    check(json.dumps({k:v for k,v in ref.items() if k!=member}),bad);n+=1
    for value in (None,False,[],{}):
        check(json.dumps({**ref,member:value}),bad);n+=1
for digest,status in [('a'*63,bad),('a'*64,mismatch),('a'*65,bad),('A'*64,bad),('a'*64+'\n',bad)]:
    check(json.dumps({**ref,'digest':digest}),status);n+=1
for config,invalidSyntax in [(None,unavailable),(('unsupported','id','v',FIXTURE_TERMS[-1]),bad)]:
    rt.terms=config;check('{',invalidSyntax);check(json.dumps(ref),unavailable);n+=2
assert not rt.deliveries
print('Submitted original ArtifactRef scalar, bounds, member/enum and mixed configuration ordering comparisons:',n,'matched. No account transaction.')
