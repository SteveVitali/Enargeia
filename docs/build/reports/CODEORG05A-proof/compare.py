"""Compare two fingerprint JSON files: report every difference after normalizing set reprs."""

import json
import re
import sys

FROZENSET = re.compile(r"frozenset\(\{([^}]*)\}\)")


def norm(value):
    if isinstance(value, str):
        return FROZENSET.sub(
            lambda m: "frozenset({" + ", ".join(sorted(m.group(1).split(", "))) + "})", value
        )
    if isinstance(value, list):
        return [norm(v) for v in value]
    if isinstance(value, dict):
        return {k: norm(v) for k, v in value.items()}
    return value


def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: only in {'b' if k not in a else 'a'}")
            else:
                walk(a[k], b[k], f"{path}/{k}", out)
    elif a != b:
        out.append(f"{path}: {str(a)[:300]!r} != {str(b)[:300]!r}")


def load(path):
    with open(path) as f:
        return norm(json.load(f))


a, b = load(sys.argv[1]), load(sys.argv[2])
diffs: list[str] = []
walk(a, b, "", diffs)
print(f"{len(diffs)} differences")
for d in diffs:
    print(d)
