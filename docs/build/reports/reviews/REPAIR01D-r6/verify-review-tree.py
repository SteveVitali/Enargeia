from pathlib import Path
from subprocess import check_output as out
import hashlib,json,os
c=Path(__file__).resolve().parent;w=Path.cwd().resolve()
a=json.loads((c/'admission.json').read_text())
git=lambda *args:out(['git',*args],cwd=w)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert git('rev-parse','HEAD').decode().strip()==a['head']
assert git('status','--porcelain')==b''
paths=git('diff','--name-only',a['base'],a['head'],'--','frontend','engine','tools','tests','.github','Makefile','pyproject.toml','uv.lock').decode().splitlines()
assert paths==a['changed_code']
p=git('diff','--no-ext-diff',a['base'],a['head'],'--',*paths)
assert p==(c/'early/056.txt').read_bytes()
matched=0
for row in a['inventory']:
    if (c/'early'/row['file']).is_symlink() and not Path(row['source']).is_absolute():
        assert sha((w/row['source']).read_bytes())==row['sha256']
        matched+=1
r=dict(head=a['head'],base=a['base'],tree=git('rev-parse','HEAD^{tree}').decode().strip(),base_tree=git('rev-parse',a['base']+'^{tree}').decode().strip(),patch_sha256=sha(p),file_sha256={s:sha((w/s).read_bytes()) for s in paths},detached=str(w),clean_status=True,linked_repository_inputs_verified=matched,dist_sha256=sha((w/'frontend/dist/workbench.js').read_bytes()),node=out(['node','-v'],text=True).strip(),npm=out(['npm','-v'],text=True).strip(),python=out([w/'.venv/bin/python','-V'],text=True).strip(),playwright=out([w/'frontend/node_modules/.bin/playwright','--version'],text=True).strip(),chromium=out([next((Path.home()/'Library/Caches/ms-playwright/chromium_headless_shell-1248').rglob('chrome-headless-shell')),'--version'],text=True).strip())
print(json.dumps(r,indent=2))
