from pathlib import Path
import subprocess,json
d=Path(__file__).resolve().parent;w=d/'tree';q=d/'predecessor-client';q.mkdir()
try:
    for name in ('client.ts','wire.generated.ts'):
        file='frontend/src/'+name
        (q/name).write_bytes(subprocess.check_output(['git','-C',str(w),'show','aaeb1491:'+file]))
    (q/'node_modules').symlink_to(w/'frontend/node_modules')
    rows=[]
    for case in ('unused','late'):
        p=subprocess.run(['node',str(d/'transport.mjs'),str(q/'client.ts'),case],capture_output=True,text=True,timeout=15)
        assert p.returncode==1 and 'physical body cancelled exactly once' in p.stderr, p.stderr
        rows.append([case,p.returncode,'0 != 1 cancels',str(q/'client.ts')])
    print(json.dumps(rows))
finally:
    for v in q.iterdir():v.unlink()
    q.rmdir()

