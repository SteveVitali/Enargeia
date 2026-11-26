"""Supported changed terms declaration, same admitted synthetic text/digest under next version."""
import json
from html.parser import HTMLParser
from tests.engine.admin.admin01a1.conftest import mount,client
from tests.engine.admin.admin01a1.test_mount import form,post,MAILBOX,PASSWORD
from engine.admin.admin01a1.terms import FIXTURE_TERMS,TERMS_TEXT
class Visible(HTMLParser):
    def __init__(self):
        super().__init__();self.content=[];self.links=[]
    def handle_data(self, data):self.content.append(data)
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.links.append(dict(attrs).get('href'))
def test_supported_nondefault_terms(mount,client):
    observations=[]
    for version in (FIXTURE_TERMS[2],'2'):
        mount.terms=(*FIXTURE_TERMS[:2],version,FIXTURE_TERMS[3])
        page=client.get('/signup')
        v=Visible();v.feed(page.content.decode())
        fields=form(client,'/signup')
        assert json.loads(fields['privacy_terms_ref'])['version']==version
        observations.append((page.status_code,TERMS_TEXT in ' '.join(v.content),v.links))
    result=post(client,'/signup',{**fields,'email':MAILBOX,'password':PASSWORD})
    assert result.status_code==202 and len(mount.deliveries)==1
    print('default_and_changed', observations, 'changed_acceptance',result.status_code)
    assert observations[0][1]
    assert observations[1][1] or any('terms' in (x or '') for x in observations[1][2]), 'accepted configured terms are visible or linked before signup'

