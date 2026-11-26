from pathlib import Path
import os,subprocess
r=Path(os.environ['REVIEW_ROOT']);c=Path(os.environ['CONTROL']);t=r/'tree'
for n,title,expected in [(36,'diagnostic',['close { cancelled: true, settled: true, notices: 1 }','reset { cancelled: true, settled: true, notices: 2 }']),(52,'loopback',['close socket closed true promise settled true','reset socket closed true promise settled true'])]:
 source=c/f'late/{n:03}.txt';p=r/('r6-'+title+'.mjs');p.write_bytes(source.read_bytes())
 run=subprocess.run(['node',str(p)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=10)
 print(run.stdout);assert run.returncode==0;assert all(v in run.stdout for v in expected),expected

