import json,sys,subprocess
from pathlib import Path
w=Path.cwd();sys.path.insert(0,str(w))
from tests.engine.data.data00f0.child_output import output_after_ready
rows=[]
for label,script,expected in [('eager',"print('ready');print('first');print('last')",'first\nlast\n'),('wrong-ready',"print('not ready');print('first')",None),('nonzero',"print('ready');raise SystemExit(3)",None)]:
    with subprocess.Popen([sys.executable,'-c',script],stdout=subprocess.PIPE,text=True) as child:
        child.wait(timeout=5)
        try:value=output_after_ready(child,label)
        except AssertionError:
            assert expected is None
            rows.append([label,child.returncode,'assertion as required'])
        else:
            assert value==expected and expected is not None
            rows.append([label,child.returncode,'complete two lines'])
print(json.dumps(rows))
