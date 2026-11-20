import json
import os
import sys
from pathlib import Path

import pytest

from engine.admin.admin01a1 import accounts
from engine.foundation.fund03 import identity
from tests.engine.admin.admin01a1.conftest import mount, client
from tests.engine.admin.admin01a1.test_mount import MAILBOX, PASSWORD, form, post
from tests.engine.foundation.fund03.conftest import authority,owner,T0
from tests.engine.foundation.fund03.test_challenge_transitions import stores

root=Path(os.environ['WT'])
origin=Path(os.environ.get('ORIGIN_ROOT',str(root)))
for m in (accounts,identity):
    assert Path(m.__file__).resolve()==origin.joinpath(*m.__name__.split('.')).with_suffix('.py').resolve()
    print(m.__name__,Path(m.__file__).resolve())

def test_integer_record_edge(authority,owner):
    ctx=authority.authenticate_session(owner.reauth_session,T0)
    before=stores(authority)
    limit=sys.get_int_max_str_digits()
    assert limit==4300
    schema=json.loads((root/'docs/design/G3_artifacts/P01_contract.json').read_bytes())['design_schema']['$defs']['AccountAction']
    for n in (0,2**53+1,2**63,10**limit-1,10**limit):
        for a,p in ((ctx.auth_generation+13,n),(n,ctx.principal_generation+13)):
            record,grant=authority.apply_account_action(ctx,'change_password',expected_auth_generation=a,
                 expected_principal_generation=p,idempotency_key='boundary',now=T0)
            assert grant is None and stores(authority)==before
            assert record['state']=='conflict' and set(record)==set(schema['required'])
            assert type(record['expected_principal_generation']) is int,'integer domain at returned record'
            assert type(record['expected_auth_generation']) is int
            assert (record['expected_auth_generation'],record['expected_principal_generation'])==(a,p)
            assert all(schema['properties'][k]=={'type':'integer','minimum':0} for k in ('expected_principal_generation','expected_auth_generation'))
            if n<10**limit:
                assert json.loads(json.dumps(record))==record
            else:
                with pytest.raises(ValueError,match='integer string conversion'):
                    json.dumps(record)

def test_rendering_failure_category(mount,client):
    mount.terms=('privacy_terms','valid',None,'f'*64)
    fields={**form(client,'/signup'),'email':MAILBOX,'password':PASSWORD}
    before=stores(mount.identity)
    reply=post(client,'/signup',fields)
    assert stores(mount.identity)==before and not mount.identity._signups and not mount.deliveries
    assert reply.status_code==503,'rendered unavailable diagnostic'
