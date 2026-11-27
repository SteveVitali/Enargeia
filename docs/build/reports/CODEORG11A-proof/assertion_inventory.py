"""The source-level assertion inventory of CODEORG11A: every ``assert``, ``pytest.raises`` and
``pytest.fail`` in the files the ticket dissolves, splits or edits, before (at the base commit)
and after (the working tree), each old condition mapped to its new location.

Usage: python assertion_inventory.py <base commit> <checkout> > assertion-inventory.json

Conditions are compared as ``ast.unparse`` text after renaming the fixtures and helpers this
ticket renamed (``NORMALIZE``), as a multiset over all the old and all the new files: a condition
that occurs in the new files at least as often as in the old ones is matched verbatim. Every
other old condition needs a ``MANUAL`` entry: its new location and why the text differs. Exit 1
when one has none, or when the number of distinct asserted conditions drops.
"""

import ast
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

S = "tests/engine/schemas/"
C = "tests/engine/synthetic/contract_cases/"
EDITED = [
    S + f
    for f in (
        "conftest.py",
        "test_companion.py",
        "test_registry.py",
        "test_validator.py",
        "test_strictness.py",
        "test_checkout.py",
    )
]
SPLIT = [
    C + f
    for f in ("test_e1_repairs.py", "test_repair01c_recheck.py", "test_repair01c_second_audit.py")
]
OLD_FILES = [
    S + "test_e1_repairs.py",
    S + "test_second_audit.py",
    S + "test_adverse.py",
    C + "child_output.py",
    *SPLIT,
    *EDITED,
]
NEW_FILES = [
    S + f
    for f in (
        "support.py",
        "test_nested_roots.py",
        "test_ref_targets.py",
        "test_review_journey_import_guard.py",
        "test_pointer_parity.py",
        "test_singleton_construction.py",
        "test_public_immutability.py",
        "test_numeric_limits.py",
        "test_plain_json_instances.py",
        "test_ref_memo_equivalence.py",
        "test_validation_issue.py",
        "test_construction_refusals.py",
        "test_policy_validator_differential.py",
        "test_decisive_checks.py",
    )
] + [*SPLIT, *EDITED, "tests/support/deadlines.py", "tests/harness/test_deadlines.py"]

NORMALIZE = {
    "closure_companion": "companion",
    "shared_fixtures_companion_by_closure_decoder": "f0_companion",
    "composed_registry": "registry",
    "composed_validator": "validator",
    "journey_fixture": "fixture",
    "closure_originals": "originals",
    "closure_selectors": "_selections",
    "register_with_digest_prefix": "_register_with_digest_prefix",
    "DIGEST_ANCHOR": "_ANCHOR",
    "digest_instance": "_digest",
    "ir_chain": "_chain",
    "c202_entry": "_entry",
    "policy_record_corpus": "_fund04_corpus",
    "mutants": "_mutants",
    "POLICY_VALIDATOR_ONLY_ACCEPTS": "FUND04_ONLY_ACCEPTS",
    "case_assignment": "_assignment",
    "case_row": "_row",
    "_closure_with": "_j0_with",
    "decode_closure_companion": "decode_companion",
    "decode_shared_fixtures_companion": "decode",
    "SHARED_FIXTURES_COMPANION": "COMPANION",
}

# (old function, condition text) -> (new location, why the text differs)
MANUAL = {
    (
        "test_the_audit_probe_ref_to_a_string_is_reported_by_closure",
        "text.count(anchor) == 1",
    ): (
        S + "support.py::register_with_digest_prefix",
        "the probe now goes through the shared re-hashing builder, which asserts the same anchor "
        "count (text.count(DIGEST_ANCHOR) == 1, the same anchor text)",
    ),
    (
        "test_the_import_guard_catches_every_form",
        "review_journey_import_violations(JOURNEY_IMPORT_FORMS[form])",
    ): (
        S + "test_review_journey_import_guard.py::test_the_import_guard_catches_every_form",
        "the guard now reads each form as the source of a named module (relative forms resolve "
        "through the shared scan) and the table is a pytest.param list, so the form is the "
        "parameter itself: review_journey_import_violations(form, module=SEEDED_MODULE)",
    ),
    (
        "test_the_import_guard_allows_unrelated_text",
        "review_journey_import_violations(text) == []",
    ): (
        S + "test_review_journey_import_guard.py::test_the_import_guard_allows_unrelated_text",
        "the same allowed texts (plus one relative import of another package) read as the "
        "source of a named module: review_journey_import_violations(text, module=SEEDED_MODULE)",
    ),
    (
        "test_no_schemas_module_reaches_the_review_journey",
        "review_journey_import_violations(path.read_text(encoding='utf-8')) == []",
    ): (
        S
        + "test_review_journey_import_guard.py::test_no_schemas_module_reaches_the_review_journey",
        "each engine.schemas module is scanned with its own dotted name, so its relative imports "
        "resolve: review_journey_import_violations(text, module=name, is_package=...) == []",
    ),
}


def _source(revision: str | None, checkout: Path, path: str) -> str | None:
    if revision is None:
        file = checkout / path
        return file.read_text(encoding="utf-8") if file.exists() else None
    result = subprocess.run(
        ["git", "-C", str(checkout), "show", f"{revision}:{path}"], capture_output=True, text=True
    )
    return result.stdout if result.returncode == 0 else None


class _Normalize(ast.NodeTransformer):
    def visit_Name(self, node: ast.Name) -> ast.Name:
        node.id = NORMALIZE.get(node.id, node.id)
        return node


def _text(node: ast.AST) -> str:
    return ast.unparse(_Normalize().visit(ast.parse(ast.unparse(node))))


def conditions(text: str, path: str) -> list[dict[str, object]]:
    """Every assert, pytest.raises and pytest.fail of a module, with its enclosing function."""
    found: list[dict[str, object]] = []
    tree = ast.parse(text)

    def walk(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, ast.FunctionDef | ast.ClassDef) else function
            if isinstance(child, ast.FunctionDef) and function != "<module>":
                name = function  # a nested function belongs to its enclosing test
            if isinstance(child, ast.Assert):
                found.append(
                    {
                        "where": f"{path}::{name}:{child.lineno}",
                        "function": name,
                        "kind": "assert",
                        "condition": _text(child.test),
                    }
                )
            elif (
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
                and isinstance(child.func.value, ast.Name)
                and child.func.value.id == "pytest"
                and child.func.attr in ("raises", "fail")
            ):
                found.append(
                    {
                        "where": f"{path}::{name}:{child.lineno}",
                        "function": name,
                        "kind": child.func.attr,
                        "condition": _text(child),
                    }
                )
            walk(child, name)

    walk(tree, "<module>")
    return found


def main() -> int:
    base, checkout = sys.argv[1], Path(sys.argv[2])
    old = [c for p in OLD_FILES if (t := _source(base, checkout, p)) for c in conditions(t, p)]
    new = [c for p in NEW_FILES if (t := _source(None, checkout, p)) for c in conditions(t, p)]
    available = Counter(c["condition"] for c in new)
    locations: dict[object, list[object]] = {}
    for c in new:
        locations.setdefault(c["condition"], []).append(c["where"])
    rows, unmapped, used_manual = [], [], set()
    for c in old:
        key = c["condition"]
        if available[key] > 0:
            available[key] -= 1
            rows.append(
                {
                    "old": c["where"],
                    "kind": c["kind"],
                    "condition": key,
                    "new": locations[key],
                    "match": "verbatim",
                }
            )
            continue
        manual = MANUAL.get((c["function"], key))
        if manual is None:
            unmapped.append(c)
            continue
        used_manual.add((c["function"], key))
        rows.append(
            {
                "old": c["where"],
                "kind": c["kind"],
                "condition": key,
                "new": [manual[0]],
                "match": "manual",
                "why": manual[1],
            }
        )
    distinct_old = {c["condition"] for c in old}
    distinct_new = {c["condition"] for c in new}
    report = {
        "base": base,
        "old_conditions": len(old),
        "new_conditions": len(new),
        "distinct_old": len(distinct_old),
        "distinct_new": len(distinct_new),
        "verbatim": sum(r["match"] == "verbatim" for r in rows),
        "manual": sum(r["match"] == "manual" for r in rows),
        "unmapped": unmapped,
        "stale_manual_entries": [list(k) for k in MANUAL if k not in used_manual],
        "added_conditions": sorted(set(distinct_new) - set(distinct_old)),
        "rows": rows,
    }
    json.dump(report, sys.stdout, indent=1)
    print()
    dropped = len(distinct_new) < len(distinct_old)
    return 1 if unmapped or report["stale_manual_entries"] or dropped else 0


if __name__ == "__main__":
    sys.exit(main())
