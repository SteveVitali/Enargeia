import hashlib, subprocess
from pathlib import Path
root=Path.cwd(); out=Path(__file__).resolve().parent/'css';out.mkdir(exist_ok=True)
src=Path('frontend/src/workbench.css'); head=src.read_bytes(); old=subprocess.check_output(['git','show','82107e0dcf4aa80e6e19ef0a9df07b98b498f6cc:'+str(src)])
needle=b'color: var(--block);\n  overflow-wrap: anywhere;'; assert head.count(needle)==1 and head.replace(needle,b'color: var(--block);')==old
for mode,raw in [('intact',head),('predecessor',old),('neutralized',head.replace(needle,b'color: var(--block);\n  overflow-wrap: normal;'))]:
 dest=out/mode;dest.mkdir(exist_ok=True)
 (dest/'input.css').write_bytes(raw);target=dest/'compiled.css'
 subprocess.run([str(root/'frontend/node_modules/.bin/esbuild'),str(dest/'input.css'),'--bundle','--minify','--target=es2022','--outfile='+str(target)],check=True)
 print(mode,hashlib.sha256(raw).hexdigest(),hashlib.sha256(target.read_bytes()).hexdigest())
assert (out/'intact/compiled.css').read_bytes()==Path('frontend/dist/workbench.css').read_bytes()
