"""Count asserts, ``pytest.raises`` and refusal-helper calls per test file at a git revision
(or ``WT`` for the working tree): ``python assert_inventory.py <rev|WT> <file>...``."""

import ast
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HELPERS = {
    "rejects",
    "refused",
    "refused_in_savepoint",
    "base_refused_in_savepoint",
    "rejected",
    "base_rejected",
}


def source(rev: str, path: str) -> str:
    if rev == "WT":
        return Path(path).read_text()
    show = ["git", "show", f"{rev}:{path}"]
    return subprocess.run(show, capture_output=True, text=True, check=False).stdout


def counts(text: str) -> dict[str, int]:
    found: Counter[str] = Counter()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Assert):
            found["assert"] += 1
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "raises":
                found["raises"] += 1
            elif isinstance(func, ast.Name) and func.id in HELPERS:
                found["helper_refusal"] += 1
    return dict(found)


def main() -> None:
    rev, files = sys.argv[1], sys.argv[2:]
    print(json.dumps({f: counts(t) for f in files if (t := source(rev, f))}, indent=0))


if __name__ == "__main__":
    main()
