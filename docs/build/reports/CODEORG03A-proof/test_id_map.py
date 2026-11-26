"""Compare before/after collected test ids under the committed old->new map; print the map.

Usage: python test_id_map.py <before collect.txt> <after collect.txt> > test-id-map.json
CODEORG03A moves tests/engine/foundation/fund02/ to tests/engine/codec/ (file names unchanged);
every other id must be kept, and any id only in the after list is reported as new.
"""

import json
import sys
from pathlib import Path

RENAMES = {"tests/engine/foundation/fund02/": "tests/engine/codec/"}


def renamed(test_id: str) -> str:
    for old, new in RENAMES.items():
        if test_id.startswith(old):
            return new + test_id[len(old) :]
    return test_id


before = sorted(
    {line.strip() for line in Path(sys.argv[1]).read_text().splitlines() if "::" in line}
)
after = {line.strip() for line in Path(sys.argv[2]).read_text().splitlines() if "::" in line}
moves = {old: renamed(old) for old in before if renamed(old) != old}
lost = [old for old in before if renamed(old) not in after]
expected = {renamed(old) for old in before}
print(
    json.dumps(
        {
            "before": len(before),
            "after": len(after),
            "rule": RENAMES,
            "lost": lost,
            "renamed": moves,
            "new": sorted(after - expected),
        },
        indent=1,
    )
)
sys.exit(1 if lost else 0)
