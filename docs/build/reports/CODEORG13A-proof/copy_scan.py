"""List user-visible frontend strings that carry a ticket identifier (conventions rule 31).

Usage: uv run python docs/build/reports/CODEORG13A-proof/copy_scan.py <tree> [<tree> ...]
Each tree is a checkout root; its frontend/src sources (except the generated wire module) are read
by copy_strings.mjs with that tree's TypeScript, and every string literal, template chunk and JSX
text is matched with the shared ticket token (tests.support.ticket_ids.TICKET_TOKEN).
"""

import json
import subprocess
import sys
from pathlib import Path

from tests.support.ticket_ids import TICKET_TOKEN

HERE = Path(__file__).resolve().parent

for tree in map(Path, sys.argv[1:]):
    sources = sorted(
        str(p.relative_to(tree / "frontend"))
        for p in (tree / "frontend/src").rglob("*.ts*")
        if p.name != "wire.generated.ts"
    )
    out = subprocess.run(
        ["node", str(HERE / "copy_strings.mjs"), *sources],
        cwd=tree / "frontend",
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    rows = [json.loads(line) for line in out.splitlines()]
    hits = [r for r in rows if TICKET_TOKEN.search(r["text"])]
    print(f"{tree}: {len(sources)} sources, {len(rows)} strings, {len(hits)} with a ticket id")
    for r in hits:
        print(f"  {r['file']}:{r['line']}: {r['text'].strip()!r}")
