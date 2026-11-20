import json
import os
from pathlib import Path
from tests.engine.admin.admin01a1.conftest import mount,client
from tests.engine.admin.admin01a1.test_mount import MAILBOX,PASSWORD,form,post
from tests.engine.foundation.fund03.conftest import T0,authority,owner
from tests.engine.foundation.fund03.test_challenge_transitions import stores
from engine.foundation.fund03 import identity
from engine.admin.admin01a1 import accounts
import pytest
root=Path(os.environ['REVIEW_ORIGIN'])
assert all(Path(m.__file__).resolve().is_relative_to(root) for m in (accounts,identity))
print('product',root)

@pytest.mark.parametrize(('configured','expected'),[('astral',202),('non-scalar',503)])
def test_unedited_signup_form(mount,client,configured,expected):
    parts=list(mount.terms)
    parts[1]='🌍'*256 if configured=='astral' else chr(0xDFFF)
    mount.terms=tuple(parts)
    f=form(client,'/signup')
    assert json.loads(f['privacy_terms_ref'])['id']==parts[1]
    before=stores(mount.identity)
    reply=post(client,'/signup',{**f,'email':MAILBOX,'password':PASSWORD})
    if expected==503:
        assert stores(mount.identity)==before and not mount.deliveries
    else: assert len(mount.deliveries)==1
    assert reply.status_code==expected

def test_native_record_replay(authority,owner):
    ctx=authority.authenticate_session(owner.reauth_session,T0)
    schema=json.loads((Path(os.environ['REVIEW_INPUTS'])/'074.txt').read_text())
    assert identity.ACCOUNT_ACTIONS==set(schema['properties']['action']['enum'])
    args=dict(idempotency_key='🟦'*256,now=T0,expected_auth_generation=ctx.auth_generation,
              expected_principal_generation=ctx.principal_generation,new_password='the second fixture password')
    rec,grant=authority.apply_account_action(ctx,'change_password',**args)
    assert set(rec)==set(schema['required']) and grant is not None
    assert rec['state']=='committed' and rec['committed_at']==T0
    assert [rec[k] for k in ['result_auth_generation','result_principal_generation']]==[ctx.auth_generation+1,ctx.principal_generation+1]
    new=authority.authenticate_session(grant.secret,T0)
    assert new.principal_id==ctx.principal_id and new.credential_id!=ctx.credential_id
    before=stores(authority)
    replay,repeat_grant=authority.apply_account_action(ctx,'change_password',**args)
    assert repeat_grant is None and replay==rec and replay is not rec
    assert before==stores(authority)
