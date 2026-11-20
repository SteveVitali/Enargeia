import os,subprocess,shutil
from pathlib import Path
r=Path(os.environ['REVIEW_ROOT']);t=r/'tree/frontend';base='aaeb1491';h='405cfd63';cur=(t/'src/client.ts').read_text()
for variant,source in [('pre',subprocess.check_output(['git','show',base+':frontend/src/client.ts'],text=True)),('removal',cur.replace('if (mediaType(response) !== capabilityRead.problem)\n    void response.body?.cancel().catch(() => undefined);','/* Independent lifetime control: omit disposal of an unused media body. */'))]:
 d=r/variant;d.mkdir(exist_ok=True);(d/'client.ts').write_text(source);shutil.copyfile(t/'src/wire.generated.ts',d/'wire.generated.ts')
 if not (d/'node_modules').is_symlink():(d/'node_modules').symlink_to(t/'node_modules',target_is_directory=True)
 assert variant!='removal' or source!=cur
modes=[('intact',t/'src/client.ts',z,0) for z in ('unused','replace','attached')]+[(z,r/z/'client.ts','unused',1) for z in ('pre','removal')]
for group,path,mode,want in modes:
 p=subprocess.run(['node',str(r/'transport.mjs'),str(path),mode],capture_output=True,text=True,timeout=15)
 print(group,mode,'exit',p.returncode,p.stdout.strip())
 if want:print('physical cancellation assertion:', 'physical body cancellation' in p.stderr)
 assert want==p.returncode and (not want or 'physical body cancellation' in p.stderr)

