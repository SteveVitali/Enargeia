import json
from dataclasses import replace
from tests.engine.admin.admin01a1.conftest import mount,client,ORIGIN
from tests.engine.admin.admin01a1.test_mount import active,form,post,Fields,MAILBOX,PASSWORD,NEW
from tests.engine.admin.admin01a1.browser_fixture import Provider,Control
from engine.admin.admin01a1 import reader
from engine.admin.admin01a1.accounts import SESSION
def test_supported_rotation_with_prepared_stream(mount,client,monkeypatch):
    ids=active(mount,client)
    def current_token():
        return Fields(client.get('/workbench').content).csrf
    def get(token):
        return client.get('/workbench/registration',HTTP_ORIGIN=ORIGIN,HTTP_X_CSRF_TOKEN=token)
    assert get(current_token()).status_code==503
    mount.identity.control=Control()
    mount.provider=Provider(ids)
    fields=form(client,'/workbench/reauth')
    assert post(client,'/workbench/reauth',{**fields,'password':PASSWORD}).status_code==200
    token=current_token()
    actor=mount.identity.authenticate_session(client.session[SESSION],mount.now())
    allowed=get(token)
    assert allowed.status_code==200 and allowed.json()['items']
    version=allowed.json()['version']
    monkeypatch.setattr(reader,'LIMITS',replace(reader.LIMITS,release_chunk_bytes=64))
    with_response=get(token)
    assert with_response.streaming
    stream=iter(with_response.streaming_content)
    assert len(next(stream))==64
    record,grant=mount.identity.apply_account_action(actor,'change_password',
        expected_auth_generation=actor.auth_generation,expected_principal_generation=actor.principal_generation,
        idempotency_key='fixture-rotation',now=mount.now(),new_password=NEW)
    assert grant is not None and record['state']=='committed'
    assert list(stream)==[];with_response.close()
    assert get(token).status_code==401
    fields=form(client,'/signin')
    assert post(client,'/signin',{**fields,'email':MAILBOX,'password':NEW}).status_code==200
    restored=get(current_token());assert restored.status_code==200
    body=json.loads(b''.join(restored.streaming_content));restored.close()
    assert body['version']==version and body['items']==allowed.json()['items']
    print('default 503; authenticated permitted 200; first 64 bytes; ordinary password rotation; no remaining chunks; stale GET 401; new sign-in and matching registration 200')

