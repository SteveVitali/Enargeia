import json
from pathlib import Path
import pytest
from tests.engine.foundation.fund03.conftest import authority, owner, T0
from tests.engine.foundation.fund03.test_challenge_transitions import stores
from engine.foundation.fund03.identity import SafeFailure

@pytest.mark.parametrize('action,length',[('change_password',0),('change_password',1),('change_password',256),('change_password',257),('change_mfa',1),('grant_admin',1)])
def test_stale_no_effect_result_domain(authority,owner,action,length):
    actor=authority.authenticate_session(owner.reauth_session,T0)
    schema=json.loads(Path('docs/design/G3_artifacts/P01_contract.json').read_text())['design_schema']['$defs']['AccountAction']
    before=stores(authority)
    try:
        record,grant=authority.apply_account_action(actor,action,expected_auth_generation=actor.auth_generation+17,expected_principal_generation=0,idempotency_key='x'*length,now=T0)
    except SafeFailure as error:
        assert (error.status,error.code)==(400,'invalid_request')
        assert stores(authority)==before
        return
    assert grant is None and stores(authority)==before
    assert record['state']==('conflict' if action=='change_password' else 'refused')
    bounds=schema['properties']['idempotency_key']
    assert bounds['minLength']<=len(record['idempotency_key'])<=bounds['maxLength'], 'returned key outside G3 AccountAction length'
    assert record['action'] in schema['properties']['action']['enum'], 'returned action outside G3 AccountAction enum'
