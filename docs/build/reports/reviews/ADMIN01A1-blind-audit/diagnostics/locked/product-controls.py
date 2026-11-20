"""Compare detached product output to an independent source oracle, then change only an observation."""
import copy,json,sys
from pathlib import Path
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a-split').resolve()))
import registry_inputs as source
from engine.admin.admin01a1.catalog import catalog
def exact(label,left,right):
 if source.raw(left)!=source.raw(right):raise AssertionError(label)
def control(label,actual,expected,change):
 exact(label,actual,expected)
 other=copy.deepcopy(actual);change(other)
 try:exact(label,other,expected)
 except AssertionError as e:assert e.args==(label,)
 else:raise AssertionError('substitution survived '+label)
 exact(label,actual,expected)
 print(label,'intact / intended mismatch / intact')
for i,stage in enumerate(source.STAGES):
 c=catalog(stage);book=source.stages('E201-capabilities')[i]
 control(stage+' descriptor membership order',c.manifest(),book,lambda v:v['capabilities'][0]['operation_ids'].reverse())
 control(stage+' resource operation order',c.manifest(),book,lambda v:v['resource_registry'][0]['operations'].reverse())
 control(stage+' manual duties order',c.manifest(),book,lambda v:v['inherited_manual_duties'].reverse())
 wire=source.original_http_oracle()[i][1]
 for key,field in [('sem_c07_4','x-study-protocol-binding'),('e201_ops_2','x-effect-contract'),('e201_result_part_bytes','responses'),('e201_delivery_content','responses'),('arch_c01_4','parameters')]:
  row=c.operation(key).http();control(stage+' '+key+' '+field,row,json.loads(wire[key]),lambda v,f=field:v['operation'].update({f:None}))
control('effective Problem required',catalog().bootstrap(),source.read_adapter(),lambda v:v['definitions']['Problem']['required'].remove('status'))
