"""Run unchanged Node oracles against separate, single-edit client copies."""
from pathlib import Path
import difflib, json, os, shutil, subprocess, sys, tempfile
c = Path(__file__).resolve().parent
w = Path(sys.argv[1]).resolve()
path = Path('frontend/src/client.ts')
source = (w / path).read_text()
old = subprocess.check_output(['git','-C',str(w),'show','9dd7f7d33e28ebf1006d77b8dbbf93d6c6ca3a0e:'+str(path)],text=True)
changes = [
    ('order','shared caller retains original omission order','  Object.freeze(page);','  // Removed for the independent consumer-order control.'),
    ('deadline','stopped and current projections retain their separate scheduling lifetimes','      serverDeadline = lastRead + after;','      serverDeadline = lastRead;'),
]
receipt = []
for key, title, original, removal in changes:
    assert source.count(original)==1
    changed = source.replace(original,removal)
    (c / (key+'-removal.patch')).write_text(''.join(difflib.unified_diff(source.splitlines(True),changed.splitlines(True),fromfile=str(path),tofile=str(path))))
    with tempfile.TemporaryDirectory(dir=w/'frontend',prefix='.independent-') as tmp:
        t = Path(tmp)
        shutil.copyfile(w/'frontend/src/wire.generated.ts',t/'wire.generated.ts')
        cases = [('intact',source,0),('removal',changed,1)]
        if key=='order': cases.append(('base',old,1))
        for name,body,expected in cases:
            module = w/path if name=='intact' else t/'client.ts'
            if name!='intact': module.write_text(body)
            run=subprocess.run(['node','--test','--test-name-pattern',title,str(c/'poll-check.mjs')],cwd=w,env=os.environ|{'REVIEW_MODULE':str(module)},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            (c/f'{key}-{name}.log').write_text(run.stdout)
            assert run.returncode==expected
            if expected:
                assert 'ERR_ASSERTION' in run.stdout
                assert ('two' in run.stdout and 'one' in run.stdout) if key=='order' else ('11099' in run.stdout or '100' in run.stdout)
            receipt.append({'case':key,'tree':name,'exit':run.returncode,'module':str(module)})
(c/'control-results.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(receipt)
