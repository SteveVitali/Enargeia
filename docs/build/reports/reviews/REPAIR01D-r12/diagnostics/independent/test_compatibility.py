import ast,os,subprocess
from pathlib import Path
from tests.engine.foundation.fund03 import test_identity as current
from tests.engine.foundation.fund03.conftest import owner,authority
from engine.foundation.fund03 import identity

def test_original_assertions(authority,owner):
    w=Path(os.environ['REVIEW_ORIGIN'])
    assert Path(identity.__file__).resolve().is_relative_to(w)
    print('imported product from',w)
    name='test_account_actions_commit_once_conflict_on_stale_generation'
    path='tests/engine/foundation/fund03/test_identity.py'
    old=ast.parse(subprocess.check_output(['git','-C',str(w),'show','4514775beb1dfe29df7263a91812ab7c9a666fd5:'+path]))
    node,=[n for n in old.body if getattr(n,'name',None)==name]
    env=vars(current).copy()
    exec(compile(ast.Module([node],[]),'baseline/'+path,'exec'),env)
    env[name](authority,owner)
