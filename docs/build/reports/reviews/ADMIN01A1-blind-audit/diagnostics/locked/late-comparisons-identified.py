from pathlib import Path
import os,sys,shutil,subprocess,runpy,contextlib,io,hashlib,json,builtins
d,c=map(Path,sys.argv[1:3]); d=d.resolve();c=c.resolve();root=Path.cwd()
copy=d/'catalog-oracle-copy'
if os.getenv('AUDIT_CATALOG_CHILD') is None:
 copy.mkdir(exist_ok=True)
 for f in ['engine/__init__.py','engine/admin/__init__.py','engine/admin/admin01a1/__init__.py','engine/admin/admin01a1/catalog.py']:
  path=copy/f;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/f,path)
 shutil.copytree(root/'engine/foundation',copy/'engine/foundation',ignore=shutil.ignore_patterns('__pycache__'),dirs_exist_ok=True)
 for f in ['docs/build/planning/v09/operation-owners.json','docs/build/planning/v09/effective-index.json',*['docs/design/engine-phase2/'+n+'.json' for n in ('E201-contracts','E201-openapi','E201-capabilities','O207-owner-overlay','O208-owner-overlay')]]:
  target=copy/f;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/f,target)
 env=dict(os.environ,AUDIT_CATALOG_CHILD='1',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(copy.resolve()),SOURCE_ORACLE=str(c/'late/052.txt'))
 raise SystemExit(subprocess.run([sys.executable,'-B',__file__,str(d),str(c)],env=env,cwd=copy).returncode)
from engine.admin.admin01a1 import catalog as product
assert Path(product.__file__).resolve()==copy/'engine/admin/admin01a1/catalog.py'
oracle=os.environ['SOURCE_ORACLE'];driver=str(c/'late/050.txt')
print('physical copy',product.__file__,'oracle',hashlib.sha256(Path(oracle).read_bytes()).hexdigest(),'substitutions',hashlib.sha256(Path(driver).read_bytes()).hexdigest(),flush=True)
realprint=builtins.print
def positive():
 with contextlib.redirect_stdout(io.StringIO()):runpy.run_path(oracle,run_name='__main__')
def first(l,r):
 if type(l)!=type(r):return '.'
 if isinstance(l,dict):
  if list(l)!=list(r):return '{keys}'
  for k in l:
   if l[k]!=r[k]:return '/'+k+first(l[k],r[k])
 if isinstance(l,list):
  for i,(x,y) in enumerate(zip(l,r)):
   if x!=y:return '/'+str(i)+first(x,y)
 return ''
records=[];caught=[]
def trace(frame,event,arg):
 if frame.f_code.co_filename!=oracle:return None
 frame.f_trace_lines=False
 if frame.f_code.co_name=='same' and event=='exception' and arg[0]==AssertionError:
  source=frame.f_back
  stage=frame.f_globals['stage']; key=source.f_locals.get('key') if source.f_code.co_name=='check' else None
  expected_value=frame.f_locals['y'] if source.f_code.co_name=='check' and source.f_lineno==25 else None
  caught.append((source.f_code.co_name,source.f_lineno,first(frame.f_locals['x'],frame.f_locals['y']),stage,key,expected_value))
 return trace
def log(*args,**kwargs):
 if args and args[-1]=='killed':
  assert len(caught)==1,(args,caught)
  method,line,field,stage,key,value=caught.pop()
  label=args[1]; expected={'resource-to-capability':'/resource_registry/0/capability_id','manual duty title':'/inherited_manual_duties/0/title','alias destination':'/operation_aliases/sem_c10_1','membership ordering':'/capabilities/0/operation_ids/0','same SG id; before':'/0/before','milestone requirement':'/O207/0/must','kind permission':'/KnowledgeDefinition/read','Problem required field':'/Problem/required/0','method':'/method','path':'/path','param':'/operation/parameters/0/schema/maxLength','security':'/operation/security/0/csrfHeader','content':'/operation/responses/200/content{keys}','current checks':'/operation/x-effect-contract/current_checks','protocol':'/operation/x-study-protocol-binding','queued schema':'/operation/x-result-schema/$ref','request':'/operation/requestBody/content/application/json/schema/$ref','binary':'/operation/responses/200/content{keys}','handler':'','permission':''}[label]
  assert field==expected,(label,field,expected)
  if args[0].startswith('('):
   mode,wanted_stage,wanted_key=__import__('ast').literal_eval(args[0])
   assert (stage,key)==(wanted_stage,wanted_key) and method=='check'
   if mode=='field':assert line==25 and value=={'handler':'FUND05','permission':'engine.operations.read'}[label]
   else:assert mode=='http' and line==26
  positive();records.append([args[0],label,method,line,stage,key,field,value,'intact restored'])
  return realprint(*records[-1],sep=' | ',flush=True)
 return realprint(*args,**kwargs)
positive();print('baseline positive passed')
sys.settrace(trace);builtins.print=log
try:runpy.run_path(driver,run_name='__main__')
finally:builtins.print=realprint;sys.settrace(None)
assert len(records)==44 and not caught
positive();print('all 44 expected mismatches verified and 46 intact oracle runs passed')
