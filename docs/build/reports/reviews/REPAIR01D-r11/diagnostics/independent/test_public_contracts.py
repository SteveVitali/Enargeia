import json
import re
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from tests.engine.admin.admin01a1.conftest import mount, client
from tests.engine.admin.admin01a1.test_reader import reader
from tests.engine.admin.admin01a1.test_mount import form, post, MAILBOX, PASSWORD
from tests.engine.foundation.fund03.conftest import authority, owner, T0
from tests.engine.foundation.fund03.test_challenge_transitions import stores
from engine.admin.admin01a1 import reader as api
from engine.foundation.fund03.identity import SafeFailure

ROOT=Path.cwd()
def test_origins():
    import engine
    assert Path(engine.__file__).resolve()==ROOT/'engine/__init__.py'

@pytest.mark.parametrize('variant', ['scalar','array','missing','integer','extra','bad-digest','empty-id','bad-json','fraction','foreign','absent-config','positive'])
def test_signup_shape(mount,client,variant):
    fields={**form(client,'/signup'),'email':MAILBOX,'password':PASSWORD}
    reference=json.loads(fields['privacy_terms_ref'])
    schema=json.loads((ROOT/'docs/design/platform_v0_5/activation.schema.json').read_bytes())['$defs']
    assert schema['SignupRequest']['properties']['privacy_terms_ref']=={'$ref':'#/$defs/ArtifactRef'}
    rule=schema['ArtifactRef']
    assert rule['type']=='object' and rule['additionalProperties'] is False and set(rule['required'])==set(reference)
    assert rule['properties']['version']['type']=='string' and rule['properties']['id']['minLength']==1
    digest_rule=rule['properties']['digest']['pattern']
    assert re.fullmatch(digest_rule,'oops') is None
    variants={'scalar':None,'array':[],'missing':{k:v for k,v in reference.items() if k!='id'},'integer':{**reference,'version':1},'extra':{**reference,'extra':False},'bad-digest':{**reference,'digest':'oops'},'empty-id':{**reference,'id':''},'fraction':{**reference,'version':0.5},'foreign':{**reference,'version':'another-version'}}
    fields['privacy_terms_ref']='{' if variant=='bad-json' else json.dumps(variants.get(variant,reference))
    if variant=='absent-config':
        mount.terms=None
    response=post(client,'/signup',fields)
    code=re.search(rb'data-code="([^"]+)"',response.content)
    actual=(response.status_code,code[1].decode() if code else None)
    expected={'absent-config':(503,'current_authority_unavailable'),'positive':(202,None),'foreign':(403,'proof_required')}.get(variant,(400,'invalid_request'))
    assert len(mount.deliveries)==int(variant=='positive')
    assert 'no-store' in response.headers['Cache-Control']
    assert actual==expected,f'{variant}: {actual} vs {expected}'

@pytest.mark.parametrize('phase', ['enumerate','response','first','later'])
def test_subject_disconnect(reader,monkeypatch,phase):
    provider,get=reader
    monkeypatch.setattr(api,'LIMITS',replace(api.LIMITS,release_chunk_bytes=64))
    held=provider.subject
    def offline(*args):
        raise ConnectionResetError('ordinary test dependency offline')
    with closing(get()) as good:
        chunks=list(good.streaming_content)
        assert good.status_code==200 and len(chunks)>1
    if phase in ('enumerate','response'):
        count=0
        def subject(*args):
            nonlocal count
            count+=1
            if count==(1 if phase=='enumerate' else 3): return offline(*args)
            return held(*args)
        monkeypatch.setattr(provider,'subject',subject)
        with closing(get()) as response:
            assert response.status_code==503
            problem=response.json()
            schema=json.loads((ROOT/'docs/design/engine-phase2/E201-contracts.json').read_bytes())['$defs']['Problem']
            assert set(problem)==set(schema['required'])
            assert problem['code']=='current_authority_unknown' and problem['status']==503
            assert 'no-store' in response.headers['Cache-Control'] and response.headers['Content-Type']=='application/problem+json'
    else:
        with closing(get()) as stream:
            it=iter(stream.streaming_content)
            if phase=='later': assert next(it)==chunks[0]
            monkeypatch.setattr(provider,'subject',offline)
            assert list(it)==[]

def test_provider_bug(reader,monkeypatch):
    provider,get=reader
    def broken(*args): raise ValueError('independent provider defect')
    monkeypatch.setattr(provider,'evidence',broken)
    with pytest.raises(ValueError,match='independent provider defect'): get()

class NumberSubclass(int): pass

@pytest.mark.parametrize('value', [0,2**63,2**128,-1,True,1.0,NumberSubclass(7)])
def test_pure_stale_record(authority,owner,value):
    actor=authority.authenticate_session(owner.reauth_session,T0)
    before=stores(authority)
    # The tenant generation alone is always stale. No current-generation operation is attempted.
    auth=actor.auth_generation+17
    assert auth!=actor.auth_generation
    schema=json.loads((ROOT/'docs/design/G3_artifacts/P01_contract.json').read_bytes())['design_schema']['$defs']['AccountAction']
    result=None
    try:
        record,grant=authority.apply_account_action(actor,'change_password',expected_auth_generation=auth,expected_principal_generation=value,idempotency_key='shape-only',now=T0)
    except SafeFailure as exc:
        result=(exc.status,exc.code)
    else:
        assert record['state']=='conflict' and grant is None and set(record)==set(schema['required'])
        assert record['committed_at'] is None and record['result_auth_generation'] is None and record['result_principal_generation'] is None
        result=('conflict',type(record['expected_principal_generation']).__name__,record['expected_principal_generation'])
    assert stores(authority)==before
    assert result==( ('conflict','int',value) if type(value) is int and value>=0 else (400,'invalid_request') )
