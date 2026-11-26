"""Data-only check of response preparation. No IdentityAuthority call, proof, session or account action."""
import ast,os,json,sys
from pathlib import Path
root=Path.cwd()
sys.path.insert(0,str(root))
import django
from django.shortcuts import render
from django.test import RequestFactory
os.environ['DJANGO_SETTINGS_MODULE']='engine.admin.admin01a1.settings';django.setup()
path=root/'engine/foundation/fund03/identity.py'
tree=ast.parse(path.read_text())
wire=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_wire_challenge')
outer=next(n for n in wire.body if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=='public')
predicate=next(n for n in outer.body if isinstance(n,ast.If)).test
expr=compile(ast.Expression(predicate),str(path),'eval')
def prepare(value):
    rejected=eval(expr,{'__builtins__':{'type':type,'str':str,'len':len}},{'public_id':value})
    try:
        response=render(RequestFactory().get('/verify'),'account.html',{'done':True,'path':'/verify','state':'active','request_id':value,'generation':1})
        response.content.decode('utf8')
        rendered=True
    except UnicodeEncodeError:
        rendered=False
    return [rejected,rendered]
positive=prepare('req_ordinary');missing=prepare('');invalid=prepare('req_'+chr(0xD800))
print(json.dumps({'predicate_line':predicate.lineno,'valid':[positive],'empty':missing,'unencodable':invalid}))
assert positive==[False,True] and missing[0]
assert invalid[0] or invalid[1], 'public acknowledgement predicate admits an unrenderable request ID'

