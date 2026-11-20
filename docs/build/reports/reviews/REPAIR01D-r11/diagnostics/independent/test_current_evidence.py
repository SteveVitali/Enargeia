import pytest
from contextlib import closing
from dataclasses import replace
from engine.admin.admin01a1 import reader as api
from engine.foundation.fund03.authorization import CurrentAuthority
from tests.engine.admin.admin01a1.conftest import mount,client
from tests.engine.admin.admin01a1.test_reader import reader

@pytest.mark.parametrize('mode',['unreadable','revoked','available','unreadable-and-revoked','timeout','connection'])
def test_public_owner_read_classification(reader,mount,client,monkeypatch,mode):
    provider,get=reader
    assert get().status_code==200
    provider.visits.clear()
    original=mount.identity.current_authority
    def lookup(ctx):
        if mode=='timeout': raise TimeoutError('current state temporarily unavailable')
        if mode=='connection': raise ConnectionRefusedError('current state temporarily unavailable')
        current=original(ctx)
        if mode=='unreadable': return CurrentAuthority(readable=False)
        if mode=='revoked': return replace(current,credential_state='revoked')
        if mode=='unreadable-and-revoked': return replace(current,readable=False,credential_state='revoked')
        return current
    monkeypatch.setattr(mount.identity,'current_authority',lookup)
    client.raise_request_exception=False
    reply=get()
    expected={'available':200,'revoked':401}.get(mode,503)
    if mode!='available': assert not provider.visits
    assert reply.status_code==expected, (mode,reply.status_code,expected)
    if expected!=200:
        assert reply.json()['code']==('unauthenticated' if expected==401 else 'current_authority_unknown')
        assert reply.json()['status']==expected
        assert 'no-store' in reply.headers['Cache-Control']
        assert reply.headers['Content-Type']=='application/problem+json'

@pytest.mark.parametrize('released',[0,1])
def test_unreadable_stream(reader,mount,monkeypatch,released):
    _,get=reader
    monkeypatch.setattr(api,'LIMITS',replace(api.LIMITS,release_chunk_bytes=64))
    with closing(get()) as response:
        assert response.status_code==200
        it=iter(response.streaming_content)
        if released: assert len(next(it))==64
        monkeypatch.setattr(mount.identity,'current_authority',lambda ctx:CurrentAuthority(readable=False))
        assert list(it)==[]
