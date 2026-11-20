import os,subprocess,shutil
from pathlib import Path
r=Path(os.environ['REVIEW_ROOT']);src=(r/'tree/frontend/src/client.ts').read_text()
# Exact base and single-decision changes only concern physical response disposal.
d=r/'removal';wire=r/'tree/frontend/src/wire.generated.ts'
def emit(name,old,new):
 assert src.count(old)==1;p=d/(name+'.ts');p.write_text(src.replace(old,new));return p
handoff=emit('handoff','lifetime.signal.addEventListener("abort", discard, { once: true });','void discard;')
close=emit('later-close','if (this.stopped && this.retiringAfterRefusal) return;','if (this.stopped) return;')
for tag,path in [('base',r/'pre/client.ts'),('removed',handoff),('intact',r/'tree/frontend/src/client.ts')]:
 p=subprocess.run(['node',str(r/'transport.mjs'),str(path),'replace'],capture_output=True,text=True,timeout=6)
 print('handoff',tag,p.returncode,p.stdout.strip());assert p.returncode==int(tag=='removed') and (tag!='removed' or 'physical body cancellation' in p.stderr)
for tag,path in [('base',r/'pre/client.ts'),('removed',close),('intact',r/'tree/frontend/src/client.ts')]:
 for label,srcnum in [('stream',36),('peer',52)]:
  # The same issued original probe and assertions, only point its module selector at the exact isolated file.
  s=(Path(os.environ['CONTROL'])/f'late/{srcnum:03}.txt').read_text()
  if label=='stream': old="realpathSync(resolve('frontend/src/client.ts'))"
  else:old="realpathSync(resolve('frontend/src/client.ts'))"
  if old not in s:
   old='realpathSync(resolve("frontend/src/client.ts"))'
  assert old in s,label
  s=s.replace(old,'realpathSync(process.env.REVIEW_CLIENT)')
  for a in ["assert.ok(file.startsWith(realpathSync(process.cwd())+'/'));",'assert.ok(file.startsWith(realpathSync(process.cwd())+"/"));']:
   s=s.replace(a,'assert.equal(file, realpathSync(process.env.REVIEW_CLIENT));')
  s=s.replace('assert.ok(path.startsWith(realpathSync(process.cwd())+"/"));','assert.equal(path,realpathSync(process.env.REVIEW_CLIENT));')
  pth=r/f'original-{label}-selector.mjs';pth.write_text(s)
  result=subprocess.run(['node',str(pth)],env={**os.environ,'REVIEW_CLIENT':str(path)},capture_output=True,text=True,timeout=8)
  print(label,tag,result.returncode,result.stdout.strip())
  assert result.returncode==0,(result.stderr[:250])
  if label=='stream':
   desired='close { cancelled: true, settled: true, notices: 1 }'; prior='close { cancelled: false, settled: false, notices: 1 }'
  else:desired='close socket closed true promise settled true';prior='close socket closed false promise settled false'
  assert (desired if tag=='intact' else prior) in result.stdout

