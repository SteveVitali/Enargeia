"""Independent fixture-level interface comparisons. All refusals preserve the actual guards."""
import json
import os
import sys
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from engine.admin.admin01a1 import accounts, reader as reg, urls
from engine.foundation.fund03 import identity
from engine.foundation.fund03.authorization import CurrentAuthority
from tests.engine.admin.admin01a1.conftest import mount, client
from tests.engine.admin.admin01a1.test_mount import MAILBOX, PASSWORD, Fields, form, post
from tests.engine.admin.admin01a1.test_reader import reader
from tests.engine.foundation.fund03.conftest import authority, owner, T0
from tests.engine.foundation.fund03.test_challenge_transitions import stores

ROOT=Path(os.environ['WT'])
ORIGIN=Path(os.environ.get('ORIGIN_ROOT',str(ROOT)))
for mod in [accounts,reg,identity]:
    expected=ORIGIN.joinpath(*mod.__name__.split('.')).with_suffix('.py')
    assert Path(mod.__file__).resolve()==expected.resolve()
    print(mod.__name__,Path(mod.__file__).resolve())
AST=json.loads((ROOT/'docs/design/platform_v0_5/activation.schema.json').read_bytes())['$defs']
ACTION=json.loads((ROOT/'docs/design/G3_artifacts/P01_contract.json').read_bytes())['design_schema']['$defs']['AccountAction']
TERMS=accounts.FIXTURE_TERMS

@pytest.mark.parametrize('kind',AST['ArtifactRef']['properties']['kind']['enum'])
def test_kind_domain(mount,client,kind):
    fields={**form(client,'/signup'),'email':MAILBOX,'password':PASSWORD}
    raw=json.loads(fields['privacy_terms_ref'])
    raw['kind']=kind
    before=stores(mount.identity)
    r=post(client,'/signup',{**fields,'privacy_terms_ref':json.dumps(raw)})
    expected=202 if kind=='privacy_terms' else 403
    assert r.status_code==expected
    if expected==403:
        assert b'data-code="proof_required"' in r.content and stores(mount.identity)==before
        mount.terms=(kind,*TERMS[1:])
        bad=form(client,'/signup')
        r=post(client,'/signup',{**bad,'email':MAILBOX,'password':PASSWORD})
        assert r.status_code==503 and b'data-code="current_authority_unavailable"' in r.content
        assert not mount.deliveries and not mount.identity._signups
    else:
        assert len(mount.deliveries)==1

@pytest.mark.parametrize('bad',[('privacy_terms',{},'1','a'*64),('privacy_terms','ok',False,'a'*64),('privacy_terms','ok','1',[]),(),('privacy_terms','ok','1','a'*63)])
def test_unavailable_render(mount,client,bad):
    mount.terms=bad
    fields=form(client,'/signup')
    before=stores(mount.identity)
    reply=post(client,'/signup',{**fields,'email':MAILBOX,'password':PASSWORD})
    assert reply.status_code==503, 'configuration refusal classification'
    assert b'data-code="current_authority_unavailable"' in reply.content
    assert Fields(reply.content).forms[0]['request_key']==fields['request_key']
    assert stores(mount.identity)==before and not mount.identity._signups and not mount.deliveries

def test_scalar_form_roundtrip(mount,client):
    mount.terms=('privacy_terms','\x00\n<&"\\\U0010ffff','e\u0301','0123456789abcdef'*4)
    f={**form(client,'/signup'),'email':MAILBOX,'password':PASSWORD}
    obj=json.loads(f['privacy_terms_ref'])
    assert list(obj.values())==list(mount.terms)
    before=stores(mount.identity)
    for bad in ('false','23','["privacy_terms"]','{"kind": "privacy_terms", "kind": "privacy_terms"}'):
        r=post(client,'/signup',{**f,'privacy_terms_ref':bad})
        assert r.status_code==400 and b'data-code="invalid_request"' in r.content
        assert stores(mount.identity)==before and not mount.deliveries
    stale=post(client,'/signup',{**f,'privacy_terms_ref':json.dumps({**obj,'version':'é'})})
    assert stale.status_code==403
    assert post(client,'/signup',f).status_code==202
    assert [c.accepted_terms for c in mount.identity._challenges.values()]==[mount.terms]

@pytest.mark.parametrize('phase',['lookup','encode','headers','first','second'])
@pytest.mark.parametrize('signal',['returned','reset','timeout'])
@pytest.mark.parametrize('expired',[True,False])
def test_dependency(reader,mount,monkeypatch,phase,signal,expired):
    provider,get=reader
    if phase in ('first','second'):
        monkeypatch.setattr(reg,'LIMITS',replace(reg.LIMITS,release_chunk_bytes=80))
    with closing(get()) as ok:
        assert ok.status_code==200
        positive=list(ok.streaming_content) if ok.streaming else [ok.content]
        assert b'ARCH-C01' in b''.join(positive)
    orig=mount.identity.current_authority
    n=0
    target=['lookup','encode','headers','first','second'].index(phase)+1
    def prepare(authority,ctx,realm,provider,clock,installed):
        def observed():
            nonlocal n
            n+=1
            return ctx.expires_at if expired and n==target else clock()
        return reg.read_registration(authority,ctx,realm,provider,observed,installed)
    def snapshot(ctx):
        if n!=target:return orig(ctx)
        if signal=='returned':return CurrentAuthority(readable=False)
        if signal=='reset':raise ConnectionResetError
        raise TimeoutError
    monkeypatch.setattr(urls,'read_registration',prepare)
    monkeypatch.setattr(mount.identity,'current_authority',snapshot)
    with closing(get()) as r:
        if r.streaming:
            assert list(r.streaming_content)==(positive[:1] if phase=='second' else [])
            assert n==target
        else:
            status,code=(401,'unauthenticated') if expired else (503,'current_authority_unknown')
            assert r.status_code==status,'known expiry versus unknown snapshot'
            p=r.json()
            assert p.pop('request_id').startswith('req_')
            assert p==dict(type='urn:enargeia:engine:error',status=status,code=code,detail='The requested workbench read is unavailable.',operation_id='arch_c01_4',retryable=False,next_operation_ids=[],field_errors=[])
            assert r.headers['Content-Type']=='application/problem+json'
            assert set(r.headers['Cache-Control'].split(', '))=={'private','no-store'}

def test_programming_failure(reader,mount,monkeypatch):
    _,get=reader
    def bug(ctx):raise LookupError('fixture implementation error')
    monkeypatch.setattr(mount.identity,'current_authority',bug)
    with pytest.raises(LookupError,match='fixture implementation error'):get()

def test_action_domain(authority,owner):
    actor=authority.authenticate_session(owner.reauth_session,T0)
    before=stores(authority)
    marker=actor.auth_generation+1
    def invoke(action,k,g):
        return authority.apply_account_action(actor,action,idempotency_key=k,expected_auth_generation=marker,expected_principal_generation=g,now=T0)
    for g in (0,1,2**63-1,2**63,10**4300):
        for action in ACTION['properties']['action']['enum']:
            record,grant=invoke(action,'shape-only',g)
            assert set(record)==set(ACTION['required']) and grant is None
            assert record['expected_principal_generation']==g,'conflict record preserves the supplied integer'
            assert type(record['expected_principal_generation']) is int
            assert record['state']==('refused' if action in ('issue_key','change_mfa','change_membership') else 'conflict')
            assert record['result_principal_generation'] is None and record['committed_at'] is None
            assert stores(authority)==before
    for action,k,g in [('change_password','k',False),('close','k',-1),('suspend','k',1.0),('close','\udfff',1),('invalid','k',1)]:
        with pytest.raises(identity.SafeFailure) as err:invoke(action,k,g)
        assert (err.value.status,err.value.code)==(400,'invalid_request')
        assert stores(authority)==before

def test_current_config_scalar(mount,client):
    fields={**form(client,'/signup'),'email':MAILBOX,'password':PASSWORD}
    mount.terms=('privacy_terms',TERMS[1],'\udfff',TERMS[3])
    before=stores(mount.identity)
    r=post(client,'/signup',fields)
    assert stores(mount.identity)==before and not mount.deliveries
    assert r.status_code==503,'configuration refusal classification'
