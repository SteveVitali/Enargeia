from pathlib import Path
import subprocess,sys,json,ast
w=Path.cwd();sys.path.insert(0,str(w))
from tests.engine.data.data00f0.test_e1_repairs import SHARED_VALUE,SHARED
from tests.engine.data.data00f0.test_repair01c_second_audit import SHARED_ROW
from tests.engine.data.data00f0.child_output import output_after_ready
rows=[]
for kind,program in [('value',SHARED_VALUE),('row',SHARED_ROW)]:
    for before in [True,False]:
        with subprocess.Popen([sys.executable,'-c',program],cwd=w,stdout=subprocess.PIPE,text=True) as p:
            p.wait(timeout=90)
            if before:
                assert p.stdout.readline().strip()=='ready'
                out,_=p.communicate(timeout=5)
            else:out=output_after_ready(p,kind)
            assert p.returncode==0
        if before:
            assert out==''
        elif kind=='row':
            passed,errors,_=json.loads(out)
            assert passed is False and len(errors)==1
            assert errors[0].startswith('row is not a plain JSON value: /instance/shared'+'/0'*39+'/1: ') and errors[0].endswith('(shared)')
        else:
            decisive='/0'*39+'/1: '+SHARED
            assert out.splitlines()==['validate refused: '+decisive,'json_instance refused: '+decisive]
        rows.append({'subject':kind,'capture':'original readline + communicate' if before else 'installed output_after_ready','program_exit':p.returncode,'result_lines':len(out.splitlines())})
print(json.dumps(rows))

