from pathlib import Path
import ast,os,sys,subprocess as s
d=Path(sys.argv[1]);root=Path.cwd();base='26bddcbc9f731087457c54de1e1451f6e0a708dc'
def src(rev,path):
 return s.check_output(['git','show',rev+':'+path],text=True)
def func(code,name):
 return next(x for x in ast.walk(ast.parse(code)) if isinstance(x,ast.FunctionDef) and x.name==name)
p='engine/foundation/fund03/identity.py'; q='engine/admin/admin01a1/accounts.py'
def text_expr(v):
 return ast.unparse(next(n for n in func(src(v,p),'_wire_challenge').body if isinstance(n,ast.If) and ast.unparse(n.test)=='public').body[-1].test)
def decl(v):
 return ast.unparse(func(src(v,q),'_declared_reference'))
def desc(v):
 body=func(src(v,q),'form_data').body[-1].value
 return ast.unparse(body.values[next(i for i,k in enumerate(body.keys) if k.value=='terms_text')])
template='engine/admin/admin01a1/templates/account.html'
template_head=src('HEAD',template)
mutations={
 'text':(' or any(',None),
 'content':('return ref if ref[\'digest\'] == FIXTURE_TERMS[3] else None','return ref'),
 'alias':('declaration is not None','rt.terms == FIXTURE_TERMS'),
 'fallback':('|default:"Account terms are unavailable. Try signing up again later."',''),
 'button':('{% if path == "/signup" and not terms_text %} disabled{% endif %}',''),
}
for case in ('intact','predecessor',*mutations):
 copy=d/'text-comparisons'/case;copy.mkdir(parents=True,exist_ok=True)
 v=base if case=='predecessor' else 'HEAD'
 expr=text_expr(v);declaration=decl(v);display=desc(v);html=src(v,template)
 if case=='text':
  assert expr.startswith(text_expr(base)+' or any(');expr=text_expr(base)
 if case=='content':
  old,new=mutations[case];assert declaration.count(old)==1;declaration=declaration.replace(old,new)
 if case=='alias':
  old,new=mutations[case];assert display.count(old)==1;display=display.replace(old,new)
 if case in ('button','fallback'):
  old,new=mutations[case];assert html.count(old)==1;html=html.replace(old,new)
 module='from engine.admin.admin01a1.account_contract import valid_signup_reference\nfrom engine.admin.admin01a1.terms import FIXTURE_TERMS, TERMS_TEXT\n'+declaration+'\ndef rejected(public_id):\n    return '+expr+'\ndef disclosure(rt,declaration):\n    return '+display+'\n'
 (copy/'review_values.py').write_text(module)
 (copy/'account.html').write_text(html)
 env=dict(os.environ,PYTHONPATH=str(copy),PYTHONDONTWRITEBYTECODE='1',DJANGO_SETTINGS_MODULE='engine.admin.admin01a1.settings')
 r=s.run([sys.executable,str(d/'compare-values.py'),str(copy)],env=env,capture_output=True,text=True)
 expected={'intact':[], 'predecessor':['text','content','alias','fallback','button']}.get(case,[case])
 assert r.returncode==bool(expected) and not r.stderr and r.stdout.splitlines()==[str(copy/'review_values.py'),','.join(expected)],(case,r.returncode,r.stdout,r.stderr)
 print(case,'exit',r.returncode,'specific failed comparisons',expected,'intact neighboring checks passed','module',copy/'review_values.py')
