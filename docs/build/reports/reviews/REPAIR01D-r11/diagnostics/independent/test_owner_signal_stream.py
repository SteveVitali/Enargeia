from contextlib import closing
from dataclasses import replace
import pytest
from engine.admin.admin01a1 import reader as api
from tests.engine.admin.admin01a1.conftest import mount,client
from tests.engine.admin.admin01a1.test_reader import reader

@pytest.mark.parametrize('released',[0,1])
def test_lost_read_after_headers(reader,mount,monkeypatch,released):
    _,get=reader
    monkeypatch.setattr(api,'LIMITS',replace(api.LIMITS,release_chunk_bytes=64))
    with closing(get()) as response:
        assert response.status_code==200
        it=iter(response.streaming_content)
        if released: assert len(next(it))==64
        def down(ctx): raise ConnectionRefusedError('fixture current state offline')
        monkeypatch.setattr(mount.identity,'current_authority',down)
        try: outcome=next(it,None)
        except ConnectionRefusedError: outcome='raised dependency exception'
        assert outcome is None
