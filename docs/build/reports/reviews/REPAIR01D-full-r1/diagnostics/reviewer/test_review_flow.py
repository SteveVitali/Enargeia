"""Independent happy-path integration across the real mounted owner and registration reader."""
import sys,secrets
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from tests.engine.admin.admin01a1.conftest import client,mount,ORIGIN,T0
from tests.engine.admin.admin01a1.test_mount import Fields,post,form
from tests.engine.admin.admin01a1.test_reader import Witness,Scoped
from engine.admin.admin01a1.accounts import SESSION
from engine.admin.admin01a1.reader import GrantScope,read_registration,ReadFailure
from engine.admin.admin01a1.catalog import catalog
import pytest
def test_restricted_replacement(mount,client):
    a=mount.identity;mailbox='review-'+secrets.token_hex(5)+'@example.invalid'
    first=secrets.token_urlsafe(25);second=secrets.token_urlsafe(26)
    d=a.begin_signup(mailbox,T0,'local');ids=a.verify_mailbox(d.code,first,'independent',T0)
    def signin(pw):
        f=form(client,'/signin');return post(client,'/signin',{**f,'email':mailbox,'password':pw})
    assert signin(first).status_code==200
    reauth=form(client,'/workbench/reauth')
    assert post(client,'/workbench/reauth',{**reauth,'password':first}).status_code==200
    csrf=Fields(client.get('/workbench').content).csrf
    def read(token):
        return client.get('/workbench/registration',HTTP_X_CSRF_TOKEN=token,HTTP_ORIGIN=ORIGIN)
    assert read(csrf).status_code==503
    def context():
        return a.authenticate_session(client.session[SESSION],T0)
    def grant(actor):
        return GrantScope(actor.principal_id,actor.tenant_id,actor.principal_scope_ref,mount.realm,'workbench_registration',frozenset({'arch_c01_4'}),frozenset({'engine.operations.read'}),'current',actor.expires_at,True,True,True)
    actor=context();mount.identity.control=Witness();provider=Scoped(grant(actor));mount.provider=provider
    prepared=read_registration(a,actor,mount.realm,provider,mount.now,lambda:(mount.identity,mount.realm,mount.provider))
    served=read(csrf);assert served.status_code==200 and served.content==prepared.response().content
    args=dict(expected_auth_generation=actor.auth_generation,expected_principal_generation=actor.principal_generation,idempotency_key='fixture-holder-action',now=T0,new_password=second)
    record,rotated=a.apply_account_action(actor,'change_password',**args)
    assert record['state']=='committed' and a.authenticate_session(rotated.secret,T0).principal_id==ids['principal_id']
    assert a.apply_account_action(actor,'change_password',**args)==(record,None)
    with pytest.raises(ReadFailure) as err:prepared.response()
    assert err.value.status==401 and read(csrf).status_code==401
    assert signin(second).status_code==200
    nextactor=context();assert (nextactor.principal_id,nextactor.tenant_id)==(actor.principal_id,actor.tenant_id)
    provider.scope=grant(nextactor);fresh=Fields(client.get('/workbench').content).csrf;renewed=read(fresh)
    assert renewed.status_code==200 and renewed.json()==served.json()
    print('default 503; permitted 200; restricted replacement and safe replay; stale prepared and mounted 401; newly authenticated 200, exact original catalog')

