"""Validate prospective contracts, both requirement encodings and exact source selections."""

import re
from unittest.mock import patch

import current_inputs as current
import inputs
import smaller_inputs as s
from check_repair import reject


def compare(left, right, label):
    if inputs.encoded(left) != inputs.encoded(right):
        raise ValueError(label)


def union(parts, key, original, unique=False):
    pooled = {}
    for part in parts:
        for k, v in part[key].items():
            if k in pooled:
                if unique:
                    raise ValueError("double accountable row")
                compare(pooled[k], v, "divergent shared base")
            pooled[k] = v
    if pooled.keys() != original.keys():
        raise ValueError("uncovered or extra original selectors")
    rebuilt = {k: pooled[k] for k in original}
    compare(rebuilt, original, key)
    return rebuilt


def check_documents():
    src = inputs.PACKET
    for doc in ("requirements-owner.json", "requirements.json"):
        orig = inputs.read(src / doc)
        parts = [inputs.requirements_for_ids(set(s.ids(n, True)), doc) for n in range(1, 8)]
        if doc == "requirements-owner.json":
            roots = union(parts, "roots_by_index", dict(enumerate(orig["roots"])), True)
            nodes = union(parts, "nodes_by_index", dict(enumerate(orig["nodes"])))
            actual = dict(
                packaging=parts[0]["packaging"],
                roots=list(roots.values()),
                nodes=list(nodes.values()),
            )
        else:
            (root,) = orig["roots"]
            rows = union(parts, "roots_0_rows_by_index", dict(enumerate(root["rows"])), True)
            bodies = union(parts, "roots_0_definition_bodies", root["definition_bodies"])
            dictionary = union(parts, "dictionary", orig["dictionary"])
            actual = dict(
                encoding=parts[0]["encoding"],
                decode_rule=parts[0]["decode_rule"],
                dictionary=dictionary,
                roots=[dict(rows=list(rows.values()), definition_bodies=bodies)],
                proof=parts[0]["proof"],
            )
        compare(actual, orig, doc)
    norm = inputs.read(src / "normative.json")
    parts = [s.normative(n) for n in range(1, 8)]
    union(parts, "dictionary", norm["dictionary"])
    union(parts, "roots_by_original_index", dict(enumerate(norm["roots"])))
    union(parts, "root_selectors", dict(enumerate(norm["root_selectors"])))
    if set(i for group in s.PROSE_READS for i in group) != set(range(len(s.PROSE))):
        raise ValueError("prose coverage")
    # Every selected block is an exact original substring. Source comments and order are preserved.
    original = (src / "prose.md").read_text()
    if s.prose(7) != original:
        raise ValueError("all six original prose blocks not preserved")
    for n in range(1, 8):
        text = s.contract(n).read_text()
        sections = current.sections(text)
        if (
            s.contract(n).name not in sections[""]
            or "Gate status:** proposed and held" not in sections[""]
        ):
            raise ValueError("contract header")
        deps = current.one(
            (line for line in text.splitlines() if line.startswith("- **Depends on:** ")), "deps"
        )
        compare(
            deps.removeprefix("- **Depends on:** ").split(", "),
            [*s.BASE, *s.prior(n)],
            "dependencies",
        )
        for label, owned in (
            ("Requirement IDs to satisfy and stamp in the PR", True),
            ("Contributing requirement IDs", False),
        ):
            matches = re.findall(r"^REQ-[A-Z0-9-]+$", sections[label], re.M)
            compare(matches, s.ids(n, owned), "contract/requirement routing")
        compare(list(s.contributions(n)), s.ids(n, False), "contribution order")
        for row in s.ports(n):
            if not row:
                raise ValueError("missing port")
    ops = inputs.read(inputs.V09 / "operation-owners.json")
    if len(ops) != 478 or any(owner.startswith("ADMIN01A") for owner in ops.values()):
        raise ValueError("handler ownership reassigned")
    data = inputs.read(s.OVERLAY)
    for label, edit in [
        ("changed accountable owner", lambda rows: rows["REQ-UX-0500"].update(owner="ADMIN01A3")),
        ("missing nonowner", lambda rows: rows["REQ-UX-0500"]["contributors"].pop("ADMIN01A2")),
        ("missing contributing layer", lambda rows: rows["REQ-UX-0500"]["source_clauses"].pop()),
    ]:
        import copy

        modified = copy.deepcopy(data)
        edit(modified["requirements"])
        original_read = inputs.read
        with patch.object(
            inputs,
            "read",
            lambda path, modified=modified, original_read=original_read: (
                modified if path == s.OVERLAY else original_read(path)
            ),
        ):

            def compare_routing(label=label):
                for n in range(1, 8):
                    sections = current.sections(s.contract(n).read_text())
                    for field, owner in (
                        ("Requirement IDs to satisfy and stamp in the PR", True),
                        ("Contributing requirement IDs", False),
                    ):
                        compare(
                            re.findall(r"^REQ-[A-Z0-9-]+$", sections[field], re.M),
                            s.ids(n, owner),
                            label,
                        )
                    s.contributions(n)

            reject(label, compare_routing)
    print(
        "Seven contract headers/dependencies/stamps, exact original requirement files, "
        "normative roots and prose verified."
    )
    print(
        "Three ownership, contributor and layer substitutions rejected. 478 domain "
        "handler assignments preserved."
    )


if __name__ == "__main__":
    check_documents()
