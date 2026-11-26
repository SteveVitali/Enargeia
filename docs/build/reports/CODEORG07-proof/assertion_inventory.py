"""The source-level assertion inventory of CODEORG07: every ``assert`` and ``pytest.raises`` in
the security and identity tests and the patched workbench/architecture tests, before and after,
each old condition mapped to the test that holds it now (pure row-map reads normalised to the
``snapshot`` seam on both sides).

Usage: python assertion_inventory.py <old checkout> <new checkout> > assertion-inventory.json

Conditions are compared per test function (functions keep their names when they move), as
``ast.unparse`` text after the mechanical renames the split made (``stores`` -> ``snapshot``,
``identity.X`` -> the flow module that owns ``X``, ``_issue``/``_redeem`` -> ``issue``/``redeem``).
Every old condition must occur in its new function at least as often as before, or have a
``MANUAL`` entry naming its new location and why the text differs. Exit 1 otherwise.
"""

import ast
import json
import re
import sys
from collections import Counter
from pathlib import Path

OLD_GLOBS = ["tests/engine/security/*.py"]
NEW_GLOBS = ["tests/engine/security/*.py", "tests/engine/security/identity/*.py"]
SHARED = [
    "tests/engine/admin/admin01a1/test_owner_eligibility.py",
    "tests/engine/admin/admin01a1/test_mount.py",
    "tests/engine/database/test_isolation_pg.py",
    "tests/architecture/test_django_free_imports.py",
    "tests/architecture/test_dependency_rules.py",
]
RENAMES = [
    ("stores(", "snapshot("),
    ("['_challenges']", "['challenges']"),
    ("identity.SafeFailure", "SafeFailure"),
    ("identity.LIMITS", "LIMITS"),
    ("identity.SESSION", "SESSION"),
    ("identity.CONTROL_UNAVAILABLE", "authority.CONTROL_UNAVAILABLE"),
    ("identity.IdentityAuthority", "authority.IdentityAuthority"),
    ("_issue(", "issue("),
    ("_redeem(", "redeem("),
]
MERGED = (
    "tests/engine/security/identity/test_challenges.py::test_redemption_interval_and_boundaries"
)
DJANGO = "tests/architecture/test_django_free_imports.py::test_a_seeded_django_import_is_reported"
MANUAL = {
    ("test_redemption_interval_and_boundaries", "redeem(now)"): (
        MERGED,
        "merged body calls redeem_at(now) (the form-chosen redeem); same assertion",
    ),
    ("test_redemption_interval_and_boundaries", "unchanged"): (
        MERGED,
        "the merged body asserts snapshot(a) == before directly (was via `unchanged`)",
    ),
    (
        "test_redemption_interval_and_boundaries",
        "ch.state == ('expired' if purpose == 'change_email' and case in ('expiry', 'later')"
        " else 'pending')",
    ): (
        MERGED,
        "the oracle is per form: expired for every restricted elapsed lookup (change_email "
        "has only the restricted form), pending for public forms",
    ),
    (
        "test_redemption_interval_and_boundaries",
        "(error.value.code, error.value.status) == ('expired', 410)",
    ): (
        MERGED,
        "asserted as (status, code) == (410, 'expired') for public elapsed forms, and now "
        "also every other refusal's diagnostic",
    ),
    (
        "test_fresh_interval_decides_each_entry_form",
        "redeem(a, purpose, public, message.code, now)",
    ): (MERGED, "merged into the interval test (redeem_at(now))"),
    (
        "test_fresh_interval_decides_each_entry_form",
        "ch.state == 'consumed' and ch.consumed_at == now",
    ): (MERGED, "same assertion, operands in the interval test's order"),
    (
        "test_fresh_interval_decides_each_entry_form",
        "(refused.value.status, refused.value.code) == expected",
    ): (MERGED, "(error.value.status, error.value.code) == expected, same oracle"),
    ("test_fresh_interval_decides_each_entry_form", "snapshot(a) == before"): (MERGED, "same"),
    ("test_fresh_interval_decides_each_entry_form", "ch.consumed_at is None"): (MERGED, "same"),
    ("test_fresh_interval_decides_each_entry_form", "SafeFailure"): (MERGED, "same pytest.raises"),
    (
        "test_an_eager_middleware_import_in_the_security_root_is_reported",
        "result['engine'] == str(copy / '__init__.py')",
    ): (DJANGO, "parametrized seeded control"),
    (
        "test_an_eager_middleware_import_in_the_security_root_is_reported",
        "result['django'] != []",
    ): (DJANGO, "parametrized seeded control (three seeds)"),
}


def files(root, globs):
    out = []
    for g in globs:
        out += sorted(p for p in root.glob(g) if p.name.startswith("test_"))
    return out + [root / s for s in SHARED if (root / s).exists()]


def conditions(path, rel):
    tree = ast.parse(path.read_text("utf-8"))
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test_"
        ):
            items = []
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assert):
                    items.append(ast.unparse(sub.test))
                elif isinstance(sub, ast.Call) and ast.unparse(sub.func) == "pytest.raises":
                    items.append(ast.unparse(sub.args[0]) if sub.args else "")
            found[node.name] = (f"{rel}::{node.name}", items)
    return found


# A pure read of a row map became a read of the inspection seam: ``a._effects`` is now
# ``snapshot(a)['effects']`` (same truth value and length).
SEAM_READ = re.compile(
    r"\b(authority|a)\._(effects|memberships|mailbox_evidence|credentials|tenants)\b(?![\[.])"
)


def norm(text):
    for old, new in RENAMES:
        text = text.replace(old, new)
    return SEAM_READ.sub(lambda m: f"snapshot({m.group(1)})['{m.group(2)}']", text)


def main(old_root, new_root):
    old, new = {}, {}
    for p in files(old_root, OLD_GLOBS):
        for name, (loc, items) in conditions(p, p.relative_to(old_root).as_posix()).items():
            old[name] = (loc, [norm(i) for i in items])
    for p in files(new_root, NEW_GLOBS):
        for name, (loc, items) in conditions(p, p.relative_to(new_root).as_posix()).items():
            assert name not in new, f"duplicate test name {name}"
            new[name] = (loc, [norm(i) for i in items])
    rows, missing = [], []
    for name, (loc, items) in sorted(old.items()):
        target = new.get(name)
        have = Counter(target[1]) if target else Counter()
        for cond, count in Counter(items).items():
            if have[cond] >= count:
                rows.append({"old": loc, "condition": cond, "new": target[0], "how": "verbatim"})
                continue
            manual = MANUAL.get((name, cond))
            if manual is None:
                missing.append(
                    {"old": loc, "condition": cond, "new_candidate": target[0] if target else None}
                )
            else:
                rows.append({"old": loc, "condition": cond, "new": manual[0], "how": manual[1]})
    gone = sorted(n for n in old if n not in new)
    report = {
        "old_functions": len(old),
        "new_functions": len(new),
        "conditions": len(rows),
        "functions_not_kept_by_name": gone,
        "missing": missing,
        "rows": rows,
    }
    json.dump(report, sys.stdout, indent=1)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
