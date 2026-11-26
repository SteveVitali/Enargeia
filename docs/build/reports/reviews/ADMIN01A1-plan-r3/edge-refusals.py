from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a1-repair-plan').resolve()))
import check_plan as ck
x=ck.x
for status,old,new,name,why in [('T','100644','120000','sample','unsupported Git change'),('A','000000','160000','submodule','unsupported Git change'),('M','100644','100644','tab\tname','unsupported or held Git path'),('R','100644','100644','moved','unsupported Git change')]:
    response=(f':{old} {new} '+('0'*40)+' '+('e'*40)+f' {status}\0{name}\0').encode()
    with patch.object(x.m,'git',return_value=response):
        ck.reject(why,lambda:x.changed_entries('format-check',name))
    print('refused',status,old,new,why)
