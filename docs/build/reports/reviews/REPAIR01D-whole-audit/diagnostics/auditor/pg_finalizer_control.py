from pathlib import Path
import subprocess,sys,json,importlib.util
from unittest.mock import Mock,patch
from contextlib import ExitStack,contextmanager
d=Path(__file__).resolve().parent;w=d/'tree';sys.path.insert(0,str(w))
path=w/'tests/conftest.py';source=path.read_text()
old='["docker", "rm", "--force", "--volumes", cid]'
if source.count(old)!=1:
    import ast
    target=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.List) and [x.value for x in n.elts if isinstance(x,ast.Constant)][:4]==['docker','rm','--force','--volumes'])
    old=ast.get_source_segment(source,target)
assert source.count(old)==1
mutant=source.replace(old,old.replace('"--volumes", ',''))
assert mutant!=source
def run(file,external=False):
    spec=importlib.util.spec_from_file_location('observed_harness',file);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    calls=Mock(side_effect=['owned','127.0.0.1:12345']);cleanup=Mock(return_value=subprocess.CompletedProcess([],0));ready=Mock()
    with ExitStack() as stack:
        stack.enter_context(patch.dict(m.os.environ,{m.DSN_ENV:'fake'} if external else {},clear=True))
        for obj,name,value in [(m,'_docker',calls),(m,'_wait_ready',ready),(m.shutil,'which',lambda _: '/docker'),(m.subprocess,'run',cleanup)]:
            stack.enter_context(patch.object(obj,name,value))
        with contextmanager(m.pg_dsn.__wrapped__)():cleanup.assert_not_called()
    if external:
        calls.assert_not_called();cleanup.assert_not_called();return []
    return cleanup.call_args.args[0]
expected=['docker','rm','--force','--volumes','owned']
positive=run(path);assert positive==expected
q=d/'finalizer_copy.py';q.write_text(mutant)
try:
    removed=run(q)
    assert removed==['docker','rm','--force','owned'] and removed!=expected
    external=run(path,True)
finally:q.unlink()
print(json.dumps({'origin':str(path),'intact':positive,'removed':removed,'specific_comparison_failed':removed!=expected,'external_docker_calls':external}))
