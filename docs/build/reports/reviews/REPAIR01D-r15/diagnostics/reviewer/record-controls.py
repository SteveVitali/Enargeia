import ast, os, pathlib, subprocess, sys, hashlib
P=pathlib.Path; d=P(__file__).resolve().parent; tree=d/'tree'; rel='engine/foundation/fund03/identity.py'
def module(text, name):
 return next(n for n in ast.walk(ast.parse(text)) if isinstance(n, ast.FunctionDef) and n.name==name)
def src(node,text): return ast.get_source_segment(text,node)
head=(tree/rel).read_text();old=subprocess.check_output(['git','show','52d1128498cb6748feb27ace747888e1ca0704fd:'+rel],cwd=tree,text=True)
w=module(old,'_wire_challenge')
public=next(x for x in w.body if isinstance(x,ast.If) and ast.unparse(x.test)=='public')
old_test=next(x.test for x in public.body if isinstance(x,ast.If))
pure_current='\n\n'.join(src(module(head,n),head) for n in ('_generation','_public_result_supported'))
pure_old='def _public_result_supported(public_id, generation):\n    return not ('+ast.unparse(old_test)+')\n'
pure_tight=pure_current.replace('or "\\r" in request_id','or "\\n" in request_id\n        or "\\r" in request_id')
assert pure_tight!=pure_current
for name,code,expect in [('current',pure_current,0),('before',pure_old,1),('stricter',pure_tight,1)]:
 p=d/'record-control'/name;p.mkdir(parents=True,exist_ok=True);(p/'data_only.py').write_text(code+'\n')
 probe="""import data_only as f,os
from pathlib import Path
assert Path(f.__file__).resolve().parent==Path(os.environ['PYTHONPATH'])
print('predicate source',f.__file__,flush=True)
assert f._public_result_supported('req_example',3)
assert not f._public_result_supported('req_X\\rY',3),'CR changes in HTML tokenization'
assert f._public_result_supported('req_X\\nY',3),'LF survives in a quoted attribute'
"""
 r=subprocess.run([sys.executable,'-c',probe],cwd=p,env={**os.environ,'PYTHONPATH':str(p)},capture_output=True,text=True)
 msg=r.stderr.strip().splitlines()[-1] if r.stderr else ''
 print(name,r.stdout.strip(),r.returncode,msg,flush=True)
 assert r.returncode==expect and msg=={'current':'','before':'AssertionError: CR changes in HTML tokenization','stricter':'AssertionError: LF survives in a quoted attribute'}[name]
