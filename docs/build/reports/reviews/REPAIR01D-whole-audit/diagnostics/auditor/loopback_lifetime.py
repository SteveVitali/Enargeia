from pathlib import Path
import json,subprocess,shutil
d=Path(__file__).resolve().parent;w=d/'tree';late=d.parents[1]/'late';rows=[]
for version in ('final','base','single-removal'):
    root=w if version=='final' else d/('physical-'+version)
    f=root/'frontend/src/client.ts'
    if root!=w:
        f.parent.mkdir(parents=True)
        for name in ['client.ts','wire.generated.ts']:
            data=(w/'frontend/src'/name).read_bytes()
            if version=='base':data=subprocess.check_output(['git','-C',str(w),'show','aaeb1491:frontend/src/'+name])
            elif name=='client.ts':
                a=b'if (this.stopped && this.retiringAfterRefusal) return;';assert data.count(a)==1
                data=data.replace(a,b'if (this.stopped) return;')
            (f.parent/name).write_bytes(data)
        (root/'frontend/node_modules').symlink_to(w/'frontend/node_modules')
    try:
        for script in ['040','056']:
            output=subprocess.run(['node','--input-type=module','-'],input=(late/(script+'.txt')).read_bytes(),cwd=root,capture_output=True,timeout=20,check=True).stdout.decode()
            lines=output.splitlines();assert str(f) in lines[0]
            correct=version=='final'
            cond = ('close { cancelled: true, settled: true' if correct else 'close { cancelled: false, settled: false') if script=='040' else ('close socket closed true promise settled true' if correct else 'close socket closed false promise settled false')
            assert cond in output
            assert ('reset { cancelled: true, settled: true' if script=='040' else 'reset socket closed true promise settled true') in output
            rows.append(dict(version=version,original=script,observation=lines[1:],expected_final_comparison_passed=correct))
    finally:
        if root!=w:shutil.rmtree(root)
print(json.dumps(rows,indent=2))

