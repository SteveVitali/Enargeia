from pathlib import Path
import os, subprocess, hashlib
control=Path(os.environ["CONTROL"])
tree=control/"diagnostics/environment/tree"
root=control/"diagnostics/reviewer/variants"
root.mkdir(exist_ok=False)
base="7f826f47ce23c4b9a084702bfe2928aadf963846"
name="frontend/src/client.ts"
intact=(tree/name).read_bytes()
original=b"return allCurrent ? serverDeadline : survivingDeadline;"
changed=b"return allCurrent ? serverDeadline : 0;"
assert intact.count(original)==1
for tag,body in [("base",subprocess.check_output(["git","-C",str(tree),"show",base+":"+name])),("removal",intact.replace(original,changed))]:
    d=root/tag; d.mkdir()
    (d/"node_modules").symlink_to(tree/"frontend/node_modules",target_is_directory=True)
    (d/"wire.generated.ts").write_bytes((tree/"frontend/src/wire.generated.ts").read_bytes())
    (d/"client.ts").write_bytes(body)
    print(tag,d/"client.ts",hashlib.sha256(body).hexdigest())
print("Single scheduling change:",original.decode(),"->",changed.decode())

