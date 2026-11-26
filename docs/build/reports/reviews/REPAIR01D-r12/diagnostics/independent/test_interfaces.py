import json
import os
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from tests.engine.admin.admin01a1.conftest import client, mount
from tests.engine.admin.admin01a1.test_mount import MAILBOX, PASSWORD, Fields, form, post
from tests.engine.admin.admin01a1.test_reader import reader
from tests.engine.foundation.fund03.conftest import authority, owner, T0
from tests.engine.foundation.fund03.test_challenge_transitions import stores
from engine.admin.admin01a1 import reader as reads, accounts, account_contract
from engine.foundation.fund03 import identity
from engine.foundation.fund03.authorization import CurrentAuthority

root=Path(os.environ['REVIEW_ORIGIN'])
for module in (reads,accounts,account_contract,identity):
    assert Path(module.__file__).resolve().is_relative_to(root)
print('imported product from',root)
spec=Path(os.environ['REVIEW_INPUTS'])
problem=json.loads((spec/'009.txt').read_bytes())[0]
action_schema=json.loads((spec/'074.txt').read_bytes())
account_schema=json.loads((spec/'087.txt').read_bytes())

def check_problem(reply, status):
    body=reply.json()
    assert sorted(body)==sorted(problem['required'])
    assert body['status']==reply.status_code
    assert body['detail']=='The requested workbench read is unavailable.'
    assert body['request_id'].startswith('req_') and body['operation_id']=='arch_c01_4'
    assert body['type']==problem['properties']['type']['const']
    assert body['next_operation_ids']==body['field_errors']==[] and body['retryable'] is False
    assert reply.headers['Content-Type']=='application/problem+json'
    assert {'private','no-store'} <= set(reply.headers['Cache-Control'].split(', '))
    assert (reply.status_code,body['code'])==(status,{401:'unauthenticated',503:'current_authority_unknown'}[status])

def offline(mode):
    def lookup(ctx):
        if mode=='result': return CurrentAuthority(readable=False)
        if mode=='timeout': raise TimeoutError('fixture deadline')
        if mode=='connection': raise ConnectionResetError('fixture connection')
        raise LookupError('fixture implementation error')
    return lookup

@pytest.mark.parametrize('mode',['result','connection','timeout','bug'])
def test_snapshot_initial(reader,mount,monkeypatch,mode):
    p,get=reader
    with closing(get()) as good: assert good.status_code==200 and b'ARCH-C01' in good.content
    p.visits.clear()
    monkeypatch.setattr(mount.identity,'current_authority',offline(mode))
    if mode=='bug':
        with pytest.raises(LookupError,match='fixture implementation error'): get()
    else:
        with closing(get()) as reply: check_problem(reply,503)
    assert p.visits==[]

@pytest.mark.parametrize('expired',[False,True],ids=['live','expired'])
@pytest.mark.parametrize('mode',['result','timeout','connection'])
def test_snapshot_response(reader,mount,monkeypatch,expired,mode):
    _,get=reader
    clock=mount.now()
    monkeypatch.setattr(mount,'now',lambda:clock)
    respond=reads.RegistrationRead.response
    def construct(read):
        nonlocal clock
        if expired: clock+=timedelta(days=1)
        monkeypatch.setattr(mount.identity,'current_authority',offline(mode))
        return respond(read)
    monkeypatch.setattr(reads.RegistrationRead,'response',construct)
    with closing(get()) as reply: check_problem(reply,401 if expired else 503)

@pytest.mark.parametrize('offset',[0,2])
@pytest.mark.parametrize('mode',['result','connection','timeout'])
def test_snapshot_iterator(reader,mount,monkeypatch,offset,mode):
    _,get=reader
    monkeypatch.setattr(reads,'LIMITS',replace(reads.LIMITS,release_chunk_bytes=73))
    with closing(get()) as good: reference=list(good.streaming_content)
    assert len(reference)>2
    with closing(get()) as reply:
        assert reply.status_code==200
        stream=iter(reply.streaming_content)
        assert [next(stream) for _ in range(offset)]==reference[:offset]
        monkeypatch.setattr(mount.identity,'current_authority',offline(mode))
        assert next(stream,None) is None

@pytest.mark.parametrize(('variant','status'),[
    ('string',400),('true',400),('duplicate',400),('bad-vector',400),('bad-config-id',503),
    ('bad-config-version',503),('unconfigured',503),('known-kind',403),('space-id',403),('equal',202)])
def test_form_boundary(client,mount,variant,status):
    fields={**form(client,'/signup'),'email':MAILBOX,'password':PASSWORD}
    ref=json.loads(fields['privacy_terms_ref'])
    if variant=='string': fields['privacy_terms_ref']=json.dumps('privacy_terms')
    elif variant=='true': fields['privacy_terms_ref']='true'
    elif variant=='duplicate': fields['privacy_terms_ref']='{"id":"first",'+fields['privacy_terms_ref'][1:]
    elif variant=='bad-vector': fields['privacy_terms_ref']=json.dumps({**ref,'digest':[1]})
    elif variant in ('bad-config-id','bad-config-version'):
        parts=list(mount.terms)
        parts[1 if variant=='bad-config-id' else 2]=chr(0xDFFF)
        mount.terms=tuple(parts)
    elif variant=='unconfigured': mount.terms=None
    elif variant=='known-kind': fields['privacy_terms_ref']=json.dumps({**ref,'kind':'parser'})
    elif variant=='space-id': fields['privacy_terms_ref']=json.dumps({**ref,'id':' '})
    initial=stores(mount.identity)
    reply=post(client,'/signup',fields)
    if status!=202:
        assert initial==stores(mount.identity) and not mount.deliveries
        assert 'private' in reply.headers['Cache-Control'] and 'no-store' in reply.headers['Cache-Control']
        assert Fields(reply.content).forms[0]['request_key']==fields['request_key']
        assert PASSWORD.encode() not in reply.content
    else: assert len(mount.deliveries)==1
    assert reply.status_code==status
    if status!=202:
        code={400:'invalid_request',403:'proof_required',503:'current_authority_unavailable'}[status]
        assert code in account_schema['components']['schemas']['AccountError']['properties']['code']['enum']
        assert f'data-code="{code}"'.encode() in reply.content

@pytest.mark.parametrize(('variant','expected'),[
   ('empty-key','400'),('unknown','400'),('supported-disabled','refused'),('uint64','conflict'),
   ('large','conflict'),('zero','conflict'),('false','400'),('negative','400'),('boundary-key','conflict')])
def test_restricted_surface(authority,owner,variant,expected):
    ctx=authority.authenticate_session(owner.reauth_session,T0)
    before=stores(authority)
    value={'uint64':2**64,'large':10**4300,'zero':0,'false':False,'negative':-1}.get(variant,13)
    key={'empty-key':'','boundary-key':'🟦'*256}.get(variant,'fixture-shape')
    action={'unknown':'not_registered','supported-disabled':'issue_key'}.get(variant,'change_password')
    try:
        rec,grant=authority.apply_account_action(ctx,action,expected_auth_generation=ctx.auth_generation+3,
            expected_principal_generation=value,idempotency_key=key,now=T0)
    except identity.SafeFailure as e:
        assert (e.status,e.code)==(400,'invalid_request')
        outcome='400'
    else:
        assert grant is None and set(rec)==set(action_schema['required'])
        assert rec['committed_at'] is rec['result_auth_generation'] is rec['result_principal_generation'] is None
        assert rec['action']==action and rec['idempotency_key']==key
        assert type(rec['expected_principal_generation']) is type(value) and rec['expected_principal_generation']==value
        outcome=rec['state']
    assert before==stores(authority)
    assert outcome==expected
