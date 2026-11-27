"""The source-level assertion inventory of CODEORG12B: every ``assert``, ``pytest.raises`` and
``pytest.fail`` in the workbench tests, their shared support and the files the ticket edits,
before (at the base commit) and after (the working tree), each old condition mapped to its new
location.

Usage: python assertion_inventory.py <base commit> <checkout> > assertion-inventory.json

The old files are first renamed exactly as the move renamed them: ``RENAMES`` (per old file, the
helpers that became support names and the one renamed test) everywhere, and ``FIXTURES`` (the
qualified fixture names) only inside a function that takes the fixture as a parameter. Conditions
are then compared as ``ast.unparse`` text, as a multiset over all the old and all the new files: a
condition that occurs in the new files at least as often as in the old ones is matched verbatim.
Every other old condition needs a ``MANUAL`` entry. Exit 1 when one has none, or when the number
of distinct asserted conditions drops. (Adapted from the CODEORG11B inventory.)
"""

import ast
import io
import json
import subprocess
import sys
import tokenize
from collections import Counter, defaultdict
from pathlib import Path

W = "tests/engine/workbench/"
COMMON = [
    W + f
    for f in (
        "conftest.py",
        "test_account_disclosure.py",
        "test_catalog.py",
        "test_escaped_password.py",
        "test_owner_eligibility.py",
        "test_page_copy.py",
        "test_password_entry.py",
        "test_reader_control_witness.py",
        "test_registration_release.py",
        "test_signin_return.py",
        "test_workbench_server.py",
    )
] + ["tests/support/workbench_server.py", "tests/architecture/test_support_imports.py"]
OLD_FILES = [
    *COMMON,
    *(W + f for f in ("test_mount.py", "test_reader.py", "test_snapshot_and_terms.py",
                      "test_error_precedence.py")),
]  # fmt: skip
NEW_FILES = [
    *COMMON,
    *(
        W + f
        for f in (
            "support.py",
            "test_account_forms.py",
            "test_session_lifecycle.py",
            "test_signup_terms_reference.py",
            "test_registration_snapshot_loss.py",
            "test_registration_read_disclosure.py",
            "test_registration_read_refusals.py",
            "test_registration_operation_guards.py",
            "test_registration_release_boundaries.py",
        )
    ),
]
RENAMES = {
    W + "test_reader.py": {
        "Witness": "ControlWitness",
        "Scoped": "ScopedProvider",
        "test_registration_uses_fund03_kind_authority_and_opaque_owning_command_grants_nothing": (
            "test_registration_uses_the_security_kind_authority_and_opaque_owning_command_grants_nothing"
        ),
    },
}
FIXTURES = {
    "mount": "workbench_mount",
    "client": "workbench_client",
    "reader": "registration_reader",
}
# (old function, condition text) -> (new location, why the text differs)
MANUAL: dict[tuple[str, str], tuple[str, str]] = {}


def _scoped_rename(text: str, renames: dict[str, str], scoped: dict[str, str]) -> str:
    """The move's renames: ``renames`` everywhere (not after '.', not a keyword argument),
    ``scoped`` only inside a function or lambda that takes the name as a parameter."""
    tree = ast.parse(text)
    spans = defaultdict(list)
    for f in ast.walk(tree):
        if isinstance(f, ast.FunctionDef | ast.Lambda):
            a = f.args
            for name in {x.arg for x in [*a.posonlyargs, *a.args, *a.kwonlyargs]} & set(scoped):
                spans[name].append(((f.lineno, f.col_offset), (f.end_lineno, f.end_col_offset)))
    toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    lines = text.splitlines(keepends=True)
    edits = defaultdict(list)
    depth = 0
    for i, tok in enumerate(toks):
        if tok.type == tokenize.OP and tok.string in "([{":
            depth += 1
        elif tok.type == tokenize.OP and tok.string in ")]}":
            depth -= 1
        if tok.type != tokenize.NAME:
            continue
        prev = toks[i - 1].string if i else ""
        nxt = toks[i + 1].string if i + 1 < len(toks) else ""
        if prev == "." or (nxt == "=" and depth > 0 and prev in ("(", ",")):
            continue
        new = renames.get(tok.string)
        if (
            new is None
            and tok.string in scoped
            and any(a <= tok.start <= b for a, b in spans[tok.string])
        ):
            new = scoped[tok.string]
        if new is not None:
            edits[tok.start[0]].append((tok.start[1], tok.end[1], new))
    for row, items in edits.items():
        line = lines[row - 1]
        for s, e, rep in sorted(items, reverse=True):
            line = line[:s] + rep + line[e:]
        lines[row - 1] = line
    return "".join(lines)


def _source(revision: str | None, checkout: Path, path: str) -> str | None:
    if revision is None:
        file = checkout / path
        return file.read_text(encoding="utf-8") if file.exists() else None
    result = subprocess.run(
        ["git", "-C", str(checkout), "show", f"{revision}:{path}"], capture_output=True, text=True
    )
    if result.returncode != 0:
        return None
    scoped = (
        {}
        if path.startswith("tests/support/") or path.startswith("tests/architecture/")
        else FIXTURES
    )
    return _scoped_rename(result.stdout, RENAMES.get(path, {}), scoped)


def _text(node: ast.AST) -> str:
    return ast.unparse(node)


def conditions(text: str, path: str) -> list[dict[str, object]]:
    """Every assert, pytest.raises and pytest.fail of a module, with its enclosing function."""
    found: list[dict[str, object]] = []

    def walk(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, ast.FunctionDef | ast.ClassDef) else function
            if isinstance(child, ast.FunctionDef) and function != "<module>":
                name = function  # a nested function belongs to its enclosing test
            if isinstance(child, ast.Assert):
                kind, condition = "assert", _text(child.test)
            elif (
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
                and isinstance(child.func.value, ast.Name)
                and child.func.value.id == "pytest"
                and child.func.attr in ("raises", "fail")
            ):
                kind, condition = child.func.attr, _text(child)
            else:
                walk(child, name)
                continue
            found.append(
                {
                    "where": f"{path}::{name}:{child.lineno}",
                    "function": name,
                    "kind": kind,
                    "condition": condition,
                }
            )
            walk(child, name)

    walk(ast.parse(text), "<module>")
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
                {"old": c["where"], "kind": c["kind"], "condition": key, "new": locations[key]}
                | {"match": "verbatim"}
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
        "added_conditions": sorted(distinct_new - distinct_old),
        "rows": rows,
    }
    json.dump(report, sys.stdout, indent=1)
    print()
    dropped = len(distinct_new) < len(distinct_old)
    return 1 if unmapped or report["stale_manual_entries"] or dropped else 0


if __name__ == "__main__":
    sys.exit(main())
