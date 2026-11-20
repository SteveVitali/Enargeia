"""Inert view comparisons. The only active calls are public form renders and pure data checks."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
from html.parser import HTMLParser

import django
os.environ["DJANGO_SETTINGS_MODULE"] = "engine.admin.admin01a1.settings"
django.setup()
from django.template import Context, engines
from django.template.loader import render_to_string
from django.test import Client
from engine.admin.admin01a1 import accounts, account_contract, routes
from engine.admin.admin01a1.terms import FIXTURE_TERMS, TERMS_TEXT
from engine.foundation.fund03 import identity
from engine.admin.admin01a1.runtime import runtime
from engine.foundation.fund03.identity import SafeFailure

project = Path.cwd().resolve()
out = Path(__file__).resolve().parent
assert Path(accounts.__file__).resolve().is_relative_to(project)
assert Path(identity.__file__).resolve().is_relative_to(project)
assert sys.prefix == str(project / ".venv")
print("origins",accounts.__file__,identity.__file__,sys.prefix)
class Fields(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.nodes=[]
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        self.nodes.append((tag,dict(attrs)))
    def attr(self, tag, key, value, name):
        return next(a.get(name) for t,a in self.nodes if t==tag and a.get(key)==value)
base="e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd"
rel="engine/admin/admin01a1/templates/account.html"
current=(project/rel).read_text()
previous=subprocess.check_output(["git","show",base+":"+rel],text=True)
# Distinct inert substitution of the rendered local path with another valid local module.
variant=current.replace("{{ return_to|urlencode }}","/workbench/catalog")
assert variant!=current
module="/workbench/operations"
for name,src in (("head",current),("base",previous),("fixed-other-module",variant)):
    template=engines["django"].engine.from_string(src)
    raw=template.render(Context(dict(path="/signin",return_to=module)))
    action=Fields(raw).attr("form","id","account-form","action")
    assert (action == "/signin?next="+module) == (name=="head")
    print(name,"action",action)
for val in ["/workbench",*("/workbench/"+x for x in routes.MODULES),"/workbench/reauth","/workbench/logout","//other.invalid","/workbench?x","/workbench/meaning#top",""]:
    want=val if val in {"/workbench",*("/workbench/"+x for x in routes.MODULES)} else "/workbench"
    assert accounts.safe_return(val)==want
    page=Client(enforce_csrf_checks=True,HTTP_HOST="localhost:8000",**{"wsgi.multiprocess":False}).get("/signin",{"next":val})
    assert page.status_code==200
    assert Fields(page.content.decode()).attr("form","id","account-form","action")=="/signin?next="+want

defs=json.loads((project/"docs/design/platform_v0_5/activation.schema.json").read_bytes())["$defs"]
fields=defs["ArtifactRef"]["properties"]
assert hashlib.sha256(TERMS_TEXT.encode()).hexdigest()==FIXTURE_TERMS[3]
rt=runtime()
orig=rt.terms
count=0
try:
    for kind in fields["kind"]["enum"]:
        for size in (1,256):
            for s in ("𝄞",'"',"\r","\x00","&"):
                ref=dict(kind=kind,id=s*size,version=s*size,digest=FIXTURE_TERMS[3])
                assert account_contract.valid_signup_reference(ref)
                rt.terms=(kind,ref["id"],ref["version"],ref["digest"])
                page=Client(enforce_csrf_checks=True,HTTP_HOST="localhost:8000",**{"wsgi.multiprocess":False}).get("/signup")
                raw=Fields(page.content.decode()).attr("input","name","privacy_terms_ref","value")
                assert json.loads(raw)==(ref if kind=="privacy_terms" else None)
                try: result=accounts._terms(raw,rt)
                except SafeFailure as err:
                    assert kind!="privacy_terms" and (err.status,err.code)==(503,"current_authority_unavailable")
                else: assert kind=="privacy_terms" and result==rt.terms
                count+=1
finally: rt.terms=orig
print("original kind, bounded scalar, Django hidden-field comparisons",count)
ack=[]
limit=sys.get_int_max_str_digits()
for rid in ("req_review","req_\u0085\u2029","req_\t\n𐐀<&\"'","req_"+"🪴"*252,"req_A\x00B","req_A\r\nB","req_A\rB"):
    for gen in (0,65537,10**(limit-1)):
        accepted=identity._public_result_supported(rid,gen)
        html=render_to_string("account.html",dict(done=True,path="/verify",request_id=rid,generation=gen))
        ack.append(dict(rid=rid,gen=str(gen),accepted=accepted,html=html))
for rid,gen in (("req_"+"x"*253,0),("req_\udfff",0),("req_x",True),("req_x",-1),("req_x",10**limit)):
    assert not identity._public_result_supported(rid,gen)
(out/"ack-cases.json").write_text(json.dumps(ack))
print("inert account-result cases prepared",len(ack),"plus five typed/decimal/length refusal neighbors")

paths=("/signup","/signin","/recover","/workbench/reauth")
for path in paths:
    # Fixed template with original owner pattern. Protected route is exercised intact in Chromium suite.
    ctx=dict(path=path,title=path,terms_text=TERMS_TEXT,password_pattern=r"[\s\S]{15,128}")
    (out/(path.split("/")[-1]+".html")).write_text(render_to_string("account.html",ctx))
