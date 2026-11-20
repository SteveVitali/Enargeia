import sys,ast,subprocess,os
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from unittest.mock import patch
from tests.engine.data.data00f0 import test_e1_repairs as val, test_repair01c_second_audit as row
for mod,name in [(val,'SHARED_VALUE'),(row,'SHARED_ROW')]:
 code=getattr(mod,name)
 cmd=[sys.executable,'-c',code]
 for label in ['original-capture','corrected']:
  with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True,cwd=Path.cwd()) as p:
   p.wait(timeout=30)
   if label=='original-capture':
    assert p.stdout.readline().strip()=='ready'
    data,_=p.communicate(timeout=5)
    assert p.returncode==0
   else:data=mod.output_after_ready(p,name)
   if name=='SHARED_VALUE':
    expected=[f'{n} refused: '+('/0'*39)+'/1: '+val.SHARED for n in ('validate','json_instance')]
    correct=data.splitlines()==expected
   else:
    import json
    parsed=json.loads(data) if data else None
    correct=bool(parsed and parsed[0] is False and len(parsed[1])==1 and parsed[1][0].startswith('row is not a plain JSON value: /instance/shared'+'/0'*39+'/1: ') and parsed[1][0].endswith('(shared)'))
   print(name,label,'exit',p.returncode,'result bytes',len(data),'matches original output checks',correct)
   assert correct==(label=='corrected') and (data=='' if not correct else True)

