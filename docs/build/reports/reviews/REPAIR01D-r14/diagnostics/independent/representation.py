"""Inspect pure output construction. No identity store, credential or proof transaction."""
from pathlib import Path
import ast, hashlib, importlib, json, os, subprocess, sys
import django
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.test import RequestFactory
from engine.admin.admin01a1 import accounts, terms
from engine.foundation.fund03 import identity
from types import SimpleNamespace

root = Path.cwd().resolve()
evidence = Path(sys.argv[1]).resolve()
head = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
base = '26bddcbc9f731087457c54de1e1451f6e0a708dc'
assert Path(accounts.__file__).resolve().is_relative_to(root)
assert Path(identity.__file__).resolve().is_relative_to(root)
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings'
django.setup()
print('origins', accounts.__file__, identity.__file__, 'worktree', root, flush=True)
def version(revision, path):
    return subprocess.check_output(['git','show',revision+':'+path]).decode()
def refusal_clause(source):
    function = next(f for f in ast.walk(ast.parse(source)) if isinstance(f,ast.FunctionDef) and f.name=='_wire_challenge')
    pub = next(n for n in function.body if isinstance(n,ast.If) and ast.unparse(n.test)=='public')
    decision = pub.body[-1]
    assert isinstance(decision,ast.If)
    assert {n.id for n in ast.walk(decision.test) if isinstance(n,ast.Name)} <= {'public_id','str','type','len','ord','any','char'}
    return compile(ast.fix_missing_locations(ast.Expression(decision.test)), '<public id text expression>', 'eval')
def render_done(value,generation=3):
    return HttpResponse(render_to_string('account.html',dict(title='Verify your mailbox',path='/verify',done=True,message='Mailbox verified.',request_id=value,state='active',generation=generation))).content
ids={'issuer':'req_review','escaped':'req_&<"', 'supplementary':'req_'+'🌍'*252,'too-long':'req_'+'a'*253,'surrogate':'req_'+chr(0xd900),'carriage-return':'req_A\rB','nul':'req_A\0B','newline':'req_A\nB'}
expected_bad={'surrogate','too-long'}
for rev in [base,head]:
    pred=refusal_clause(version(rev,'engine/foundation/fund03/identity.py'))
    failed=[]
    for label,value in ids.items():
        rejected=eval(pred,{'public_id':value})
        if rejected != (label in expected_bad): failed.append(label)
    assert failed==(['surrogate'] if rev==base else [])
    print('text-only comparison',rev,{'differed_from_expected_rejection':failed})
for name,value in ids.items():
    if name not in expected_bad:
        (evidence/(name+'.html')).write_bytes(render_done(value))
try: render_done('req_review',10**sys.get_int_max_str_digits())
except ValueError as exc:
    assert 'integer string conversion' in str(exc).lower() or 'integer string' in str(exc).lower()
    print('acknowledgement response construction: decimal conversion limit',type(exc).__name__,sys.get_int_max_str_digits())
else: raise AssertionError('expected runtime decimal conversion limit not present')
assert b'data-generation="30"' in render_done('req_review',30)
decl=terms.FIXTURE_TERMS
assert hashlib.sha256(terms.TERMS_TEXT.encode()).hexdigest()==decl[3]
get=RequestFactory().get('/signup')
get.session={accounts.NONCE:'review'}
aliases=[decl,(decl[0],'A\0\r🌍','v<&"',decl[3]),(decl[0],'🌍'*256,'𐐀'*256,decl[3])]
def form(terms_value):
    runtime=SimpleNamespace(terms=terms_value)
    values=accounts.form_data(get,runtime)
    return runtime,values
for name,inp in [('fixture',aliases[0]),('punctuation',aliases[1]),('maximum',aliases[2]),('absent',None),('unknown-content',(*decl[:3],'f'*64)),('empty-id',(decl[0],'',*decl[2:]))]:
    runtime,values=form(inp)
    usable=name in {'fixture','punctuation','maximum'}
    assert bool(values['terms_text'])==usable
    expected=dict(zip(('kind','id','version','digest'),inp)) if usable else None
    assert json.loads(values['terms_ref'])==expected
    assert (accounts._terms(values['terms_ref'],runtime)==inp) if usable else True
    doc=render_to_string('account.html',dict(values,title='Create your account'))
    assert (' disabled' in doc)!=usable
    if not usable:
        try:accounts._terms(values['terms_ref'],runtime)
        except identity.SafeFailure as e: assert (e.status,e.code)==(503,'current_authority_unavailable')
        else: raise AssertionError(name)
    print('disclosure',name,'usable',usable)
# Compare the predecessor presentation only, with final owner and all authority paths intact.
from django.template import Context, Engine
template=Engine.get_default().from_string(version(base,'engine/admin/admin01a1/templates/account.html'))
_,values=form(None)
prior=template.render(Context(dict(values,title='Create your account')))
assert ' disabled' not in prior and 'terms are unavailable' not in prior
print('predecessor HTML-only comparison failed the disabled/unavailable presentation as expected; intact passed')
