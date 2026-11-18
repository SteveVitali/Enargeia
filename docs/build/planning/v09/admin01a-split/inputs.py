"""Documentary packet views for reviewing the 115 split. Run from the repository root."""

import argparse
import json
from pathlib import Path

V09 = Path("docs/build/planning/v09")
PACKET = V09 / "packets/ADMIN01A"
OVERLAY = Path(__file__).with_name("requirement-owner-overlay.json")


def read(path):
    return json.loads(path.read_bytes())


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def closure(value, entries, indices, mode):
    if isinstance(value, list):
        for member in value:
            closure(member, entries, indices, mode)
    elif isinstance(value, dict):
        ref = None
        if mode == "nodes" and set(value) == {"$pack"}:
            ref = value["$pack"]
        if mode == "dictionary":
            ref = value.get("$packet_value", value.get("$packet_object"))
        if ref is not None and ref not in indices:
            indices.add(ref)
            closure(entries[ref], entries, indices, mode)
        for member in value.values():
            closure(member, entries, indices, mode)


def resolved_member(value, key, entries):
    if "$packet_value" in value:
        return resolved_member(entries[value["$packet_value"]], key, entries)
    if "$packet_object" in value:
        return value["set"].get(
            key, resolved_member(entries[value["$packet_object"]], key, entries)
        )
    return value[key]


def owner_ids(ticket):
    overlay = read(OVERLAY)
    owners = overlay["proposed_owner_by_id"]
    rows = read(PACKET / "requirements-owner.json")["roots"]
    if len(rows) != len(owners) or set(owners) != {r["id"] for r in rows}:
        raise ValueError("owner overlay differs from frozen ID set")
    if set(owners.values()) != {"ADMIN01A1", "ADMIN01A2"} or overlay["handler_owner_changes"]:
        raise ValueError("invalid successor or changed handler")
    if ticket not in ("A1", "A2"):
        raise ValueError("unknown candidate")
    return {k for k, v in owners.items() if v == "ADMIN01" + ticket}


def requirements(ticket, document):
    return requirements_for_ids(owner_ids(ticket), document)


def requirements_for_ids(ids, document):
    data = read(PACKET / document)
    used = set()
    if document == "requirements-owner.json":
        selected = {i: row for i, row in enumerate(data["roots"]) if row["id"] in ids}
        for row in selected.values():
            closure(row, data["nodes"], used, "nodes")
        return {
            "packaging": data["packaging"],
            "roots_by_index": selected,
            "nodes_by_index": {i: v for i, v in enumerate(data["nodes"]) if i in used},
        }
    (root,) = data["roots"]
    entries = data["dictionary"]
    selected = {}
    bodies = {}
    for i, row in enumerate(root["rows"]):
        owner_id = resolved_member(row, "id", entries)
        if owner_id not in ids:
            continue
        selected[i] = row
        digest = resolved_member(row, "definition_body_sha256", entries)
        bodies[digest] = root["definition_bodies"][digest]
    closure(list(selected.values()) + list(bodies.values()), entries, used, "dictionary")
    return {
        "encoding": data["encoding"],
        "decode_rule": data["decode_rule"],
        "dictionary": {k: v for k, v in entries.items() if k in used},
        "roots_0_rows_by_index": selected,
        "roots_0_definition_bodies": bodies,
        "proof": data["proof"],
    }


def contribution_clauses(ticket):
    overlay = read(OVERLAY)
    owners = overlay["proposed_owner_by_id"]
    bindings = overlay["contribution_selectors"]
    if set(bindings) != set(owners):
        raise ValueError("missing contributed requirement")
    data = read(PACKET / "requirements-owner.json")

    def unpack(v):
        if isinstance(v, list):
            return [unpack(w) for w in v]
        if isinstance(v, dict):
            if set(v) == {"$pack"}:
                return unpack(data["nodes"][v["$pack"]])
            return {k: unpack(w) for k, w in v.items()}
        return v

    result = {}
    for r in map(unpack, data["roots"]):
        key = r["id"]
        binding = bindings[key]
        if binding["contributor"] != ("ADMIN01A2" if owners[key] == "ADMIN01A1" else "ADMIN01A1"):
            raise ValueError("cross-contributor differs from owner complement")
        if binding["contributor"] == "ADMIN01" + ticket:
            selected = {}
            if key.startswith("REQ-UX-"):
                duty = "/full_conserved_row/meaning"
            else:
                duty = "/full_definition/" + ("new_duty" if "-ADMIN-" in key else "proposal")
            if binding["selectors"] != [duty, "/required_acceptance_layers"]:
                raise ValueError("changed required contribution selectors")
            for ptr in binding["selectors"]:
                body = r
                for name in ptr[1:].split("/"):
                    body = body[name]
                selected[ptr] = body
            result[key] = selected
    return result


def check():
    # Compare serialized values, preserving member order, scalar types, array order and null.
    for t in ("A1", "A2"):
        contribution_clauses(t)
    for document in ("requirements.json", "requirements-owner.json"):
        data = read(PACKET / document)
        left, right = (requirements(t, document) for t in ("A1", "A2"))
        owned_key = "roots_0_rows_by_index" if document == "requirements.json" else "roots_by_index"
        if set(left[owned_key]) & set(right[owned_key]):
            raise ValueError("overlapping requirement rows")

        def restore(key, source, left=left, right=right, document=document):
            actual = {**left[key], **right[key]}
            if set(actual) != set(source):
                raise ValueError(f"{document} incomplete {key}")
            for k in set(left[key]) & set(right[key]):
                if encoded(left[key][k]) != encoded(right[key][k]):
                    raise ValueError(f"{document} divergent shared {key} {k}")
            return {k: actual[k] for k in source}

        if document == "requirements.json":
            (root,) = data["roots"]
            rows = restore("roots_0_rows_by_index", dict(enumerate(root["rows"])))
            bodies = restore("roots_0_definition_bodies", root["definition_bodies"])
            rebuilt = {
                "encoding": left["encoding"],
                "decode_rule": left["decode_rule"],
                "dictionary": restore("dictionary", data["dictionary"]),
                "roots": [{"rows": list(rows.values()), "definition_bodies": bodies}],
                "proof": left["proof"],
            }
        else:
            rebuilt = {
                "packaging": left["packaging"],
                "roots": list(restore("roots_by_index", dict(enumerate(data["roots"]))).values()),
                "nodes": list(restore("nodes_by_index", dict(enumerate(data["nodes"]))).values()),
            }
        if encoded(rebuilt) != encoded(data):
            raise ValueError(f"original packet member order or value changed in {document}")


def registry():
    from registry_inputs import registry_view, verify_registry

    result = registry_view()
    verify_registry(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "ticket", choices=("A1", "A2", "check", "registry", "contribution-A1", "contribution-A2")
    )
    parser.add_argument(
        "document", nargs="?", choices=("requirements.json", "requirements-owner.json")
    )
    args = parser.parse_args()
    check()
    if args.ticket == "check":
        registry()
        print(
            "Both original requirements documents reconstruct exactly. Registration "
            "covers every owner."
        )
    elif args.ticket.startswith("contribution-"):
        print(encoded(contribution_clauses(args.ticket[-2:])))
    elif args.ticket == "registry":
        print(encoded(registry()))
    elif args.document:
        print(encoded(requirements(args.ticket, args.document)))
    else:
        parser.error("provide the document to read")
