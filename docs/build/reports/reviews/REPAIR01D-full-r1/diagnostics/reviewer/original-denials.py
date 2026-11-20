import os,shutil,subprocess,sys,json
from pathlib import Path
c=Path(os.environ['CONTROL']);r=Path(os.environ['REVIEW_ROOT']);tree=r/'tree';d=r/'original-mount';sub=Path('tests/engine/admin/admin01a1');here=d/sub;here.mkdir(exist_ok=True,parents=True)
for filename in ('conftest.py','test_mount.py','test_reader.py'):
 shutil.copyfile(tree/sub/filename,here/filename)
for p in [here,*here.parents]:
 if p==d:break
 (p/'__init__.py').touch()
doc=Path('docs/design/engine-phase2/E201-journeys.json');(d/doc).parent.mkdir(parents=True,exist_ok=True);(d/doc).symlink_to(tree/doc)
probe=here/'test_source_negatives_r3.py';shutil.copyfile(c/'late/049.txt',probe);assert probe.read_bytes()==(c/'late/049.txt').read_bytes()
print('intact production module',tree/'engine/admin/admin01a1/reader.py','original probe',probe)
cmd=[sys.executable,'-m','pytest','-q','-v','--tb=line',str(probe)]
p=subprocess.run(cmd,cwd=d);sys.exit(p.returncode)

