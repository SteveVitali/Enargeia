import sys
from pathlib import Path
import json
import pytest
from engine.foundation.fund03.identity import SafeFailure
from tests.engine.foundation.fund03.conftest import owner,authority,T0
from tests.engine.foundation.fund03.test_challenge_transitions import stores

@pytest.mark.parametrize('field',['expected_auth_generation','expected_principal_generation'])
@pytest.mark.parametrize('case',['last-renderable','next-integer','negative','zero'])
def test_native_action_boundary(authority,owner,field,case):
    limit=sys.get_int_max_str_digits()
    assert 0<limit<10000
    lower=10**limit
    value={'last-renderable':lower-1,'next-integer':lower,'negative':-1,'zero':0}[case]
    actor=authority.authenticate_session(owner.reauth_session,T0)
    values={'expected_auth_generation':actor.auth_generation+11,'expected_principal_generation':actor.principal_generation+11,field:value}
    assert values['expected_auth_generation']!=actor.auth_generation or values['expected_principal_generation']!=actor.principal_generation
    schema=json.loads(Path('docs/design/G3_artifacts/P01_contract.json').read_bytes())
    assert schema['design_schema']['$defs']['AccountAction']['properties'][field]=={'type':'integer','minimum':0}
    before=stores(authority)
    try:
        record,grant=authority.apply_account_action(actor,'change_password',**values,idempotency_key='native-shape',now=T0)
    except SafeFailure as exc:
        assert case=='negative' and (exc.status,exc.code)==(400,'invalid_request')
    else:
        assert case!='negative' and record['state']=='conflict' and grant is None
        assert type(record[field]) is int and record[field]==value
    assert before==stores(authority)
