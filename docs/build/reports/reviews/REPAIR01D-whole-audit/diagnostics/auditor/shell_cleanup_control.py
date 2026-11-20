from pathlib import Path
import os,shutil,subprocess,json,hashlib
d=Path(__file__).resolve().parent;w=d/'tree';front=w/'frontend'
folder=d/'pagehide-control';folder.mkdir();out=folder/'build';out.mkdir()
target=front/'dist/workbench.js';original=target.read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(original)=='99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609'
try:
    src=front/'src/index.tsx';s=src.read_text();a='      client.dispose();';assert s.count(a)==1
    (folder/'index.tsx').write_text(s.replace(a,'      client.close();'))
    for name in ['workbench.css','client.ts']:(folder/name).symlink_to(front/'src'/name)
    (folder/'node_modules').symlink_to(front/'node_modules')
    cmd=[str(front/'node_modules/.bin/esbuild'),str(folder/'index.tsx'),'--bundle','--minify','--format=esm','--target=es2022','--tsconfig='+str(front/'tsconfig.json'),'--outfile='+str(out/'workbench.js')]
    subprocess.run(cmd,cwd=front,check=True,capture_output=True)
    altered=(out/'workbench.js').read_bytes()
    target.write_bytes(altered)
    p=subprocess.run([str(front/'node_modules/.bin/playwright'),'test','--grep','same browser account lifecycle'],cwd=front,capture_output=True,timeout=140)
    lines=(p.stdout+p.stderr).decode(errors='replace').splitlines()
    import re
    clean=re.sub(r'\x1b\[[0-9;]*m','','\n'.join(lines))
    kept=[l for l in clean.splitlines() if any(t in l for t in ('SHA-256','Expected:','Received:','peer_closed','1 failed','Timeout','Error: expect','Running 1 test'))]
    assert sha(altered) in clean and p.returncode==1 and 'peer_closed' in clean and 'Expected: true' in clean and 'Received: false' in clean, kept
    print(json.dumps({'source':'frontend/src/index.tsx','change':'pagehide/unmount cleanup invokes close instead of dispose','served_mutant':sha(altered),'actual_module':str(folder/'index.tsx'),'intact':sha(original),'inner_exit':p.returncode,'specific_comparison':kept},indent=2))
finally:
    target.write_bytes(original);assert sha(target.read_bytes())==sha(original)
    shutil.rmtree(folder)

