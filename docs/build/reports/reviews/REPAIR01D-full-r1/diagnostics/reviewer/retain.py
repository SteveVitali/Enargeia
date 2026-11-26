import os,sys,ast,hashlib,subprocess
from pathlib import Path
def source(commit,path):
 return subprocess.check_output(['git','show',f'{commit}:{path}']).decode()
def node(text,name):
 tree=ast.parse(text)
 for item in tree.body:
  if getattr(item,'name',None)==name or isinstance(item,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in item.targets):
   return ast.get_source_segment(text,item)
 raise LookupError(name)
commits=['97cb4401','3f15f864','HEAD']
for file,names in [('test_e1_repairs.py',['SHARED','SHARED_VALUE','time_limit']),('test_repair01c_second_audit.py',['SHARED_ROW','INVALID_LEAF','IR','_entry','_chain','test_a_deep_invalid_ir_chain_completes_quickly'])]:
 path='tests/engine/data/data00f0/'+file
 for name in names:
  versions=[node(source(c,path),name) for c in commits];assert len(set(versions))==1
  print('identical three commits',name,hashlib.sha256(versions[0].encode()).hexdigest())
for rel in ['engine/data/data00f0/validator.py','tests/engine/data/data00f0/test_adapter.py','tests/engine/data/data00f0/conftest.py','uv.lock']:
 vals=[subprocess.check_output(['git','rev-parse',c+':'+rel]).strip() for c in commits];assert len(set(vals))==1;print('identical',rel)
for item,label in [('test_e1_repairs.py','test_a_shared_container_value_is_refused_quickly'),('test_repair01c_second_audit.py','test_a_shared_container_row_is_refused_quickly_through_the_adapter')]:
 path='tests/engine/data/data00f0/'+item
 old=node(source(commits[0],path),label);new=node(source('HEAD',path),label)
 def asserts(text):return [ast.dump(n.test) for n in ast.walk(ast.parse(text)) if isinstance(n,ast.Assert)]
 expected=[t for t in asserts(old) if 'stdout' not in t and 'returncode' not in t]
 assert set(expected)<=set(asserts(new)),label
 helper=Path('tests/engine/data/data00f0/child_output.py').read_text()
 for fact in ['readline().strip() == "ready"','wait(timeout=5)','process.kill()','process.wait()','process.returncode == 0','process.stdout.read()']:assert fact in helper
 print('entrypoint, original output oracle, wait, reap and exit checks retained',label)
for key,path in [('9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9','docs/2_canonical_design_spec_v0.9.1.md'),('4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8','docs/design/engine-phase2/packet-index-v0.9.1-canonical.json')]:
 assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==key
# Tree identities also cover historical fixture, SQL and immutable source data without reading held paths.
for rel in ['docs/research','docs/design','engine/data','engine/foundation/fund02','engine/foundation/fund04','engine/semantics','engine/foundation/fund01_1/sql','engine/foundation/fund01_2/sql','engine/foundation/fund02_1/sql','frontend/package-lock.json','uv.lock','tools/generate_workbench_wire.py']:
 assert subprocess.check_output(['git','rev-parse','aaeb1491:'+rel])==subprocess.check_output(['git','rev-parse','HEAD:'+rel])
 print('pre-ticket through final identical',rel)

