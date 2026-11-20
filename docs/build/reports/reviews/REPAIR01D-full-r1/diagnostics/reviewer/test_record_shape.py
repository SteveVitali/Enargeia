import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from tests.engine.foundation.fund03.conftest import authority,owner,T0
from engine.foundation.fund03.identity import SafeFailure
def test_conflict_fields_keep_account_action_schema(authority,owner):
 ctx=authority.authenticate_session(owner.reauth_session,T0)
 args=dict(expected_auth_generation=ctx.auth_generation+10,expected_principal_generation=ctx.principal_generation,idempotency_key="synthetic-check",now=T0)
 before=authority.principal_record(owner.principal_id)
 record,_=authority.apply_account_action(ctx,'change_password',**args)
 assert record['state']=='conflict' and type(record['expected_principal_generation']) is int
 args['expected_principal_generation']=True
 try:
  record,_=authority.apply_account_action(ctx,'change_password',**args)
 except SafeFailure:
  return
 assert authority.principal_record(owner.principal_id)==before and not authority._actions
 print('conflict with unchanged owner and empty action store; emitted generation field type',type(record['expected_principal_generation']).__name__)
 assert type(record['expected_principal_generation']) is int

