from tests.engine.admin.admin01a1.conftest import mount, client
from tests.engine.admin.admin01a1.test_reader import reader
from test_interfaces import check_problem,offline
from engine.admin.admin01a1 import reader as api
import pytest

@pytest.mark.parametrize('mode',['result','connection','timeout'])
def test_refusal_before_encoding(reader,mount,monkeypatch,mode):
    _,get=reader
    assert get().status_code==200
    original=mount.identity.current_authority
    calls=[]
    def lookup(context):
        calls.append(True)
        if len(calls)==1: return original(context)
        return offline(mode)(context)
    emit=api.json.dumps
    def observe(body,*a,**kw):
        if isinstance(body,dict) and 'policy_epoch' in body and 'items' in body:
            pytest.fail('registration serialization reached')
        return emit(body,*a,**kw)
    monkeypatch.setattr(mount.identity,'current_authority',lookup)
    monkeypatch.setattr(api.json,'dumps',observe)
    reply=get()
    assert len(calls)==2
    check_problem(reply,503)
