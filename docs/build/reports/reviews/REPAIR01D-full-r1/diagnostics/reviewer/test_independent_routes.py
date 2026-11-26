"""Only intact, local account form and read routes, using a synthetic owner and its own grants."""
import os,sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path.cwd()))
from tests.engine.admin.admin01a1.conftest import mount,client
from tests.engine.admin.admin01a1.test_mount import post,form,MAILBOX,PASSWORD
from tests.engine.admin.admin01a1.test_reader import reader
from engine.admin.admin01a1.catalog import catalog
from dataclasses import replace
def test_form_shape(mount,client):
    known=form(client,'/signup')
    for label,submitted,wanted in [('normal',known['privacy_terms_ref'],202),('wrong-schema','{"version":1.1}',400)]:
        client.raise_request_exception=False
        reply=post(client,'/signup',{**known,'email':MAILBOX,'password':PASSWORD,'privacy_terms_ref':submitted})
        print(label,reply.status_code,reply.headers.get('Content-Type'), 'expected',wanted)
        assert reply.status_code==wanted
def test_unavailable_current_reader(reader,client):
    p,get=reader
    assert get().status_code==200
    def offline(*args):raise TimeoutError('fixture current-control read timed out')
    current=p.current
    p.current=lambda *args:None
    r=get();assert (r.status_code,r.json()['code'])==(503,'current_authority_unknown')
    client.raise_request_exception=False;p.current=offline
    r=get()
    print('current provider timeout',r.status_code,r.headers.get('Content-Type'))
    assert r.status_code==503 and r.json()['code']=='current_authority_unknown'
def test_stream_timeout(reader):
    p,get=reader;c=catalog()
    p.scope=replace(p.scope,operations=frozenset(c.operation_ids),permissions=frozenset(c.operation(k).permission for k in c.operation_ids))
    p.visible_capabilities=lambda _:frozenset(row['id'] for row in c.manifest()['capabilities'])
    p.proof=None
    response=get();parts=iter(response.streaming_content);assert response.status_code==200 and next(parts)
    def offline(*args):raise TimeoutError('fixture current-control read timed out')
    p.current=offline
    try:assert next(parts,None) is None
    finally:response.close()

