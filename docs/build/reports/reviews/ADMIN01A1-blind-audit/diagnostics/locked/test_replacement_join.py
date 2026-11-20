from dataclasses import replace
from tests.engine.admin.admin01a1.test_mount import active,Fields,MAILBOX,NEW,PASSWORD,form,post
from tests.engine.admin.admin01a1.conftest import ORIGIN,T0
from tests.engine.admin.admin01a1.test_reader import Scoped,Witness
from engine.admin.admin01a1 import accounts
from engine.admin.admin01a1.reader import GrantScope,read_registration
import json

def test_real_restricted_password_replacement_and_registration(mount,client):
    active(mount,client)
    assert post(client,'/workbench/reauth',{**form(client,'/workbench/reauth'),'password':PASSWORD}).status_code==200
    a=mount.identity
    ctx=a.authenticate_session(client.session[accounts.SESSION],T0)
    mount.identity.control=Witness()
    p=mount.provider=Scoped(GrantScope(ctx.principal_id,ctx.tenant_id,ctx.principal_scope_ref,mount.realm,
        'workbench_registration',frozenset({'arch_c01_4'}),frozenset({'engine.operations.read'}),'epoch-a',ctx.expires_at,True,True,True))
    def get(token):
        return client.get('/workbench/registration',HTTP_ORIGIN=ORIGIN,HTTP_X_CSRF_TOKEN=token)
    def csrf():return Fields(client.get('/workbench/knowledge').content).csrf
    token=csrf();before=get(token)
    assert before.status_code==200 and before.json()['items'][0]['operations'][0]['operation_id']=='arch_c01_4'
    rec,grant=a.apply_account_action(ctx,'change_password',now=T0,idempotency_key='replace-fixture',
        new_password=NEW,expected_auth_generation=ctx.auth_generation,expected_principal_generation=ctx.principal_generation)
    assert rec['state']=='committed'
    stale=get(token)
    assert stale.status_code==401 and 'items' not in stale.json()
    successor=a.authenticate_session(grant.secret,T0)
    p.scope=replace(p.scope,principal_scope_ref=successor.principal_scope_ref)
    read=read_registration(a,successor,mount.realm,p,mount.now,lambda:(a,mount.realm,p))
    assert json.loads(read.response().content)==before.json()
    assert post(client,'/signin',{**form(client,'/signin'),'email':MAILBOX,'password':NEW}).status_code==200
    renewed=a.authenticate_session(client.session[accounts.SESSION],T0)
    assert renewed.principal_id==ctx.principal_id and renewed.principal_generation==ctx.principal_generation+1
    assert len({renewed.principal_scope_ref,successor.principal_scope_ref,ctx.principal_scope_ref})==3
    p.scope=replace(p.scope,principal_scope_ref=renewed.principal_scope_ref)
    refreshed=get(csrf())
    assert refreshed.status_code==200 and refreshed.json()==before.json()
