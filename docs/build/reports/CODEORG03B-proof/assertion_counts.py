"""Compare executed assertions per mapped test group, before and after CODEORG03B.

Usage: python assertion_counts.py <test-id-map.json> <count-before.json> <count-after.json>

The counts come from a pytest plugin (``count_asserts.py``) run with
``-o enable_assertion_pass_hook=true``: each passing ``assert`` execution and each
``pytest.raises`` entry, per collected test. Old and new ids joined by the map form groups (a
merged table joins the old tests it merged). A group whose new tests execute fewer assert
statements or fewer ``pytest.raises`` than its old tests is reported; so is an old or new id with
no count (not run). Exit 1 on any report.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

# Executions the old suite repeated with identical arguments, which the new suite runs once. Each
# is keyed by one old test of its group, with the exact count and why the repeats are equal.
E1 = "tests/engine/codec/test_e1_repairs.py"
REPEATS = {
    f"{E1}::test_one_level_more_is_refused_by_both_with_reject_nesting_depth[0]": (
        4,
        "the two bracket asserts at the end of the old test do not use `frames`; they ran once "
        "per frames case (3x) and now run once in "
        "test_brackets_at_the_bound_or_inside_strings_parse",
    ),
    f"{E1}::test_the_dumps_allowlist_is_exact_and_not_stale": (
        8,
        "test_second_audit's two asserts per NEW_ENTRIES path (`codec_violations(text, relative) "
        "== []`, `codec_violations(text, 'engine/x/copy.py')`) repeat the e1 loop's asserts on "
        "the same four paths; both now run once per entry",
    ),
}
mapping = json.loads(Path(sys.argv[1]).read_text())["renamed"]
before, after = (json.loads(Path(arg).read_text()) for arg in sys.argv[2:4])
before.pop("<origin>"), after.pop("<origin>")
parent: dict[str, str] = {}


def find(x: str) -> str:
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def union(a: str, b: str) -> None:
    parent[find(a)] = find(b)


for old in before:
    for new in mapping.get(old, [old]):
        union("old:" + old, "new:" + new)
groups: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"old": [], "new": []})
for node in list(parent):
    side, _, test = node.partition(":")
    groups[find(node)][side].append(test)
problems, rows = [], []
for members in groups.values():
    olds, news = sorted(members["old"]), sorted(members["new"])
    if not olds:
        continue
    missing = [n for n in news if n not in after]
    if missing:
        problems.append({"group": olds, "not_run": missing})
        continue
    total = {
        side: {k: sum(src[t].get(k, 0) for t in tests) for k in ("assert", "raises")}
        for side, src, tests in (("old", before, olds), ("new", after, news))
    }
    repeats = sum(REPEATS[t][0] for t in olds if t in REPEATS)
    row = {"old_tests": olds, "new_tests": news, **total, "identical_repeats": repeats}
    rows.append(row)
    if total["new"]["assert"] < total["old"]["assert"] - repeats or (
        total["new"]["raises"] < total["old"]["raises"]
    ):
        problems.append(row)
summary = {
    k: {side: sum(r[side][k] for r in rows) for side in ("old", "new")}
    for k in ("assert", "raises")
}
print(
    json.dumps(
        {
            "groups": len(rows),
            "executed": summary,
            "identical_repeats": {k: v[1] for k, v in REPEATS.items()},
            "problems": problems,
            "rows": rows,
        },
        indent=1,
    )
)
sys.exit(1 if problems else 0)
