"""The source-level assertion inventory of CODEORG11B: every ``assert``, ``pytest.raises`` and
``pytest.fail`` in the files the ticket dissolves, splits or edits, before (at the base commit)
and after (the working tree), each old condition mapped to its new location.

Usage: python assertion_inventory.py <base commit> <checkout> > assertion-inventory.json

The old files are first renamed exactly as the move renamed them: ``RENAMES`` (per old file, the
helpers that became support names) everywhere, and ``FIXTURES`` (per area, the qualified fixture
names) only inside a function that takes the fixture as a parameter. Conditions are then compared
as ``ast.unparse`` text, as a multiset over all the old and all the new files: a condition that
occurs in the new files at least as often as in the old ones is matched verbatim. Every other old
condition needs a ``MANUAL`` entry: its new location and why the text differs. Exit 1 when one has
none, or when the number of distinct asserted conditions drops.
"""

import ast
import io
import json
import subprocess
import sys
import tokenize
from collections import Counter, defaultdict
from pathlib import Path

SYN = "tests/engine/synthetic/"
C, K, R = SYN + "contract_cases/", SYN + "corpus/", SYN + "review_journey/"
SCH = "tests/engine/schemas/"
COMMON = [
    C + "conftest.py",
    C + "test_conformance.py",
    C + "test_consumers.py",
    K + "conftest.py",
    K + "test_corpus.py",
    K + "test_ownership.py",
    R + "conftest.py",
    R + "test_closure.py",
    R + "test_integrity.py",
    R + "test_records.py",
    R + "test_source.py",
    SYN + "test_checkout.py",
    SCH + "support.py",
    SCH + "test_ref_memo_equivalence.py",
    SCH + "test_plain_json_instances.py",
    SCH + "test_validation_issue.py",
    "tests/support/schemas.py",
    "tests/architecture/test_support_imports.py",
]
OLD_FILES = [
    *COMMON,
    C + "test_e1_repairs.py",
    C + "test_repair01c_final_recheck.py",
    C + "test_repair01c_recheck.py",
    C + "test_repair01c_second_audit.py",
    K + "test_review.py",
    K + "test_recheck.py",
    K + "test_second_audit.py",
    K + "test_adverse.py",
    K + "test_a3.py",
]
NEW_FILES = [
    *COMMON,
    SYN + "conftest.py",
    SYN + "support.py",
    "tests/support/contract_cases.py",
    *(
        C + f
        for f in (
            "test_case_forgery.py",
            "test_non_json_rows.py",
            "test_member_order.py",
            "test_pinned_assignments.py",
            "test_report_passing.py",
            "test_record_reads.py",
        )
    ),
    *(
        K + f
        for f in (
            "test_handles.py",
            "test_corpus_seal.py",
            "test_generation_inputs.py",
            "test_c202_resolution.py",
            "test_reference_resolution.py",
            "test_source_pins.py",
            "test_record_identity.py",
            "test_record_schemas.py",
            "test_inventory.py",
        )
    ),
]

RENAMES = {
    "tests/engine/synthetic/contract_cases/test_e1_repairs.py": {
        "_with_records": "journey_with_records"
    },
    "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py": {
        "CASE": "SEAM_PACKET_POS_CASE",
        "INDEX": "SEAM_PACKET_POS_INDEX",
        "PINNED": "SEAM_PACKET_POS_ASSIGNMENT",
        "_row": "case_row",
    },
    "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py": {
        "_AlwaysEqual": "AlwaysEqual",
        "_assignment": "case_assignment",
        "_entry": "c202_entry",
        "_row": "case_row",
    },
    "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py": {
        "_assignment": "case_assignment",
        "_entry": "c202_entry",
        "_leaves": "leaves",
        "_row": "case_row",
        "_set": "set_leaf",
        "_with_records": "journey_with_records",
    },
    "tests/engine/synthetic/corpus/conftest.py": {
        "PACKET": "CORPUS_PACKET",
        "decode": "decode_corpus_companion",
        "plain": "plain_source",
    },
    "tests/engine/synthetic/corpus/test_a3.py": {"PACKET": "CORPUS_PACKET"},
    "tests/engine/synthetic/corpus/test_adverse.py": {"_codes": "corpus_problem_codes"},
    "tests/engine/synthetic/corpus/test_corpus.py": {
        "E201": "E201_LITERAL_PATH",
        "decode": "decode_corpus_companion",
        "plain": "plain_source",
    },
    "tests/engine/synthetic/corpus/test_second_audit.py": {
        "_INDEX": "WRAPPER_INDEX",
        "_forged_wrapper": "forged_wrapper",
        "_with_record": "corpus_with_record",
    },
}
FIXTURES = {
    "contract_cases": {
        "fixture": "journey_fixture",
        "validator": "composed_validator",
        "report": "case_report",
    },
    "corpus": {
        "companion": "corpus_companion",
        "c202_fixture": "journey_fixture",
        "corpus": "fixture_corpus",
        "source_bytes": "corpus_source_bytes",
        "rebuild": "rebuild_corpus",
        "altered": "altered_binding",
    },
    "review_journey": {
        "raw": "journey_source_bytes",
        "document": "journey_document",
        "loaded": "journey_fixture",
        "journey": "journey_copy",
        "recipe": "journey_recipe",
        "packet_root": "journey_packet_root",
        "interface_audit": "journey_interface_audit",
    },
}
# The recorded field rename (ADR-093): ``CaseOutcome.f0_validated`` / ``CaseReport.f0_validated``
# are ``schema_validated``; applied to attribute reads too.
FIELD_RENAMES = {"f0_validated": "schema_validated"}

# (old function, condition text) -> (new location, why the text differs)
MANUAL = {
    ("test_the_qualification_withholds_runtime_claims", "REALM == REALM"): (
        C + "test_conformance.py::test_the_qualification_withholds_runtime_claims",
        "the tautology is made meaningful (coordinator routing note of 2026-11-27T04:27:18Z): "
        "it now pins REALM's literal value, REALM == 'synthetic-fixture'",
    ),
    ("case_row", "isinstance(row, dict)"): (
        "tests/support/contract_cases.py::case_row",
        "the contract-case copy of the row helper and the schema tests' identical case_row are "
        "one helper now (routing note of 2026-11-27T05:52:44Z); the one copy asserts the same",
    ),
    ("decode_shared_fixtures_companion", "isinstance(roots, dict)"): (
        SCH + "support.py::decode_shared_fixtures_companion",
        "three identical copies become two: the contract-case conftest's copy of the "
        "shared-fixtures companion decoder (conftest decode) was unused after CODEORG11A and is "
        "removed (routing note of 2026-11-27T05:52:44Z); the schema tests' decoder of the same "
        "packet and the corpus decoder (support.py::decode_corpus_companion) keep the condition",
    ),
}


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


def _area(path: str) -> str:
    rest = path[len(SYN) :] if path.startswith(SYN) else ""
    return rest.split("/")[0] if "/" in rest else ""


def _source(revision: str | None, checkout: Path, path: str) -> str | None:
    if revision is None:
        file = checkout / path
        return file.read_text(encoding="utf-8") if file.exists() else None
    result = subprocess.run(
        ["git", "-C", str(checkout), "show", f"{revision}:{path}"], capture_output=True, text=True
    )
    if result.returncode != 0:
        return None
    text = _scoped_rename(result.stdout, RENAMES.get(path, {}), FIXTURES.get(_area(path), {}))
    for old, new in FIELD_RENAMES.items():
        text = text.replace(old, new)
    return text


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
