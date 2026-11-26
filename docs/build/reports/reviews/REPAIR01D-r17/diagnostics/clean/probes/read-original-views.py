from pathlib import Path
import sys,hashlib
p=Path.cwd(); src=[p/'docs/design/H6_design-system-accessibility-and-prototypes.md',p/'tests/engine/admin/admin01a1/test_password_entry.py',p/'tests/engine/admin/admin01a1/test_acknowledgement_representation.py',p/'tests/engine/admin/admin01a1/test_catalog.py',p/'frontend/src/wire.generated.ts']
for q in src:
 b=q.read_bytes()
 print(q.relative_to(p),len(b),hashlib.sha256(b).hexdigest())
