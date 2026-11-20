from pathlib import Path
import shutil,os,sys,subprocess
r=Path(os.environ['REVIEW_ROOT']);tree=r/'tree';d=r/'pg-control';td=d/'tests';td.mkdir(parents=True,exist_ok=True)
for name in ['tests/__init__.py','tests/test_pg_teardown.py','tests/conftest.py','pyproject.toml']:
 shutil.copy2(tree/name,d/name)
for label,edit,selected in [
 ('intact',False,'test_session_removes_its_container_and_anonymous_volumes'),
 ('removal',True,'test_session_removes_its_container_and_anonymous_volumes'),
 ('external-dsn',False,'test_external_server_never_touches_docker')]:
 path=td/'conftest.py';s=(tree/'tests/conftest.py').read_text()
 old='["docker", "rm", "--force", "--volumes", container]'
 assert s.count(old)==1
 path.write_text(s.replace(old,'["docker", "rm", "--force", container]') if edit else s)
 p=subprocess.run([sys.executable,'-m','pytest','-q','--tb=short','tests/test_pg_teardown.py::'+selected],cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 (r/('pg-control-'+label+'.log')).write_text(p.stdout)
 print(label,p.returncode,'actual harness',path.resolve())
 assert p.returncode==(1 if edit else 0)
 if edit:assert '--volumes' in p.stdout and 'AssertionError' in p.stdout

