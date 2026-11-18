"""Lossless documentary views for scoped registry and typed read planning. No engine imports."""
import collections
import copy
import hashlib
import json
from functools import lru_cache
from pathlib import Path

V09 = Path("docs/build/planning/v09")
DESIGN = Path("docs/design/engine-phase2")
INDEX = json.loads((V09 / "effective-index.json").read_bytes())["files"]
URI = "urn:enargeia:phase2:E201:contracts:1"
O203 = "O203-documentary-lookup-only"


def raw(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def sha(value):
    return hashlib.sha256(value).hexdigest()


def node_hash(value):
    return sha(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())


def indexed(name):
    path = DESIGN / (name + ".json")
    item, = [e for e in INDEX if e["path"] == str(path)]
    data = path.read_bytes()
    if sha(data) != item["original_sha256"]:
        raise ValueError(f"{path} immutable source identity")
    return json.loads(data), item


def parent(node, pointer):
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer[1:].split("/")]
    for key in parts[:-1]:
        node = node[int(key) if isinstance(node, list) else key]
    return node, int(parts[-1]) if isinstance(node, list) else parts[-1]


@lru_cache(None)
def stages(name):
    obj, item = indexed(name)
    current = copy.deepcopy(obj)
    snapshots = [obj]
    applied = []
    for ch in item["applied_selectors"]:
        if ch["stage"] != O203:
            continue
        target, key = parent(current, ch["selector"])
        if raw(target[key]) != raw(ch["old"]):
            raise ValueError("documentary lookup before-image")
        target[key] = ch["new"]
        applied.append(ch)
    for stage in ("O207", "O208"):
        overlay, _ = indexed(stage + "-owner-overlay")
        for ch in overlay["changes"]:
            if ch["file"] != item["path"]:
                continue
            if "baseline_sha256" in ch and ch["baseline_sha256"] != item["original_sha256"]:
                raise ValueError("overlay baseline digest")
            target, key = parent(current, ch["selector"])
            exists = isinstance(target, list) or key in target
            old = target[key] if exists else None
            if exists != ch["old_exists"] or raw(old) != raw(ch["old_value"]):
                raise ValueError(f"{stage} before-image {ch['selector']}")
            applied.append({"stage": stage, "path": item["path"], "selector": ch["selector"],
                            "old_exists": exists, "old_value_sha256": node_hash(old),
                            "new_value_sha256": node_hash(ch["new_value"])})
            target[key] = ch["new_value"]
        snapshots.append(copy.deepcopy(current))
    if applied != item["applied_selectors"]:
        raise ValueError(f"{name} ordered selector/identity inventory")
    effective = (json.dumps(current, ensure_ascii=False, indent=2) + "\n").encode()
    if sha(effective) != item["effective_file_sha256"]:
        raise ValueError(f"{name} effective document digest")
    return snapshots


def column(values):
    """Choose a readable exact direct, constant, or dictionary-coded column."""
    counts = collections.Counter(map(raw, values))
    if len(counts) == 1:
        return {"all": values[0]}
    unique = list(counts)
    positions = {v: i for i, v in enumerate(unique)}
    variants = [values, {"dictionary": [json.loads(v) for v in unique],
                         "indices": [positions[raw(v)] for v in values]}]
    common, _ = counts.most_common(1)[0]
    variants.append({"default": json.loads(common), "exceptions": {
        i: v for i, v in enumerate(values) if raw(v) != common}})
    return min(variants, key=lambda variant: len(raw(variant)))


def expand_column(col, count):
    if isinstance(col, list):
        return col
    if "all" in col:
        return [col["all"]] * count
    if "default" in col:
        result = [col["default"]] * count
        for i, v in col["exceptions"].items():
            result[int(i)] = v
        return result
    return [col["dictionary"][i] for i in col["indices"]]


def table(rows):
    groups = {}
    for i, row in enumerate(rows):
        groups.setdefault(tuple(row), []).append(i)
    packed = []
    for keys, indices in groups.items():
        packed.append({"indices": indices if len(indices) != len(rows) else "all",
                       "columns": {key: column([rows[i][key] for i in indices]) for key in keys}})
    return {"count": len(rows), "groups": packed}


def expand_table(packed):
    out = [None] * packed["count"]
    for group in packed["groups"]:
        indices = group["indices"]
        if indices == "all":
            indices = list(range(len(out)))
        cols = {k: expand_column(v, len(indices)) for k, v in group["columns"].items()}
        for j, i in enumerate(indices):
            if out[i] is not None:
                raise ValueError("duplicate row")
            out[i] = {k: v[j] for k, v in cols.items()}
    if None in out:
        raise ValueError("missing row")
    return out


def header():
    names = ("E201-capabilities", "E201-openapi", "E201-contracts",
             "O207-owner-overlay", "O208-owner-overlay")
    return {name: {k: indexed(name)[1][k] for k in ("path", "original_sha256", "effective_file_sha256")}
            for name in names}


def unique_ops(book):
    ops = {}
    for cap in book["capabilities"]:
        if cap["operation_ids"] != [o["operation_id"] for o in cap["operations"]]:
            raise ValueError("membership order")
        for row in cap["operations"]:
            key = row["operation_id"]
            if raw(ops.setdefault(key, row)) != raw(row):
                raise ValueError(f"divergent alias {key}")
    return ops


def check_wire(row, api):
    wire = api["paths"][row["route"]][row["method"].lower()]
    if (wire["operationId"], wire["x-current-permission"], wire["x-effect-contract"]["owner"]) != (
            row["operation_id"], row["permission"], row["effect_owner"]):
        raise ValueError(f"HTTP binding {row['operation_id']}")
    request = wire.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
    # Queued commands return receipts; x-result-schema is the declared eventual output.
    result = wire.get("x-result-schema")
    responses = [v for k, v in wire["responses"].items() if k.startswith("2")]
    schemas = [media["schema"] for r in responses for media in r.get("content", {}).values()]
    if request != row["request_schema"] or row["response_schema"] not in [result, *schemas]:
        raise ValueError(f"schema binding {row['operation_id']}")
    if any(g not in wire.get("x-mandatory-handler-guards", []) for g in row.get("milestone_guards", [])):
        raise ValueError(f"guard binding {row['operation_id']}")


def http_guard_stages(ids):
    result = {}
    for stage, book, api in zip(("original", "O207", "O208"), stages("E201-capabilities"), stages("E201-openapi")):
        values = {}
        rows = unique_ops(book)
        for i, op in enumerate(ids):
            row = rows[op]
            wire = api["paths"][row["route"]][row["method"].lower()]
            guards = {k:v for k,v in wire.items() if "guard" in k}
            if guards:
                values[i] = guards
        result[stage] = {"row_indices": list(values), "bindings": column(list(values.values()))}
    return result


def registry_view():
    books = stages("E201-capabilities")
    apis = stages("E201-openapi")
    stages("E201-contracts")
    book = books[-1]
    ops = unique_ops(book)
    owners = json.loads((V09 / "operation-owners.json").read_bytes())
    if len(ops) != 478 or set(ops) != set(owners) or owners["arch_c01_4"] != "FUND05":
        raise ValueError("operation owner universe")
    if any(v.startswith("ADMIN01A") for v in owners.values()):
        raise ValueError("parent would own a handler")
    ids = list(ops)
    positions = {s: i for i, s in enumerate(ids)}
    stages_by_id = [unique_ops(b) for b in books]
    for b, api in zip(stages_by_id, apis):
        wire_ids = [row["operationId"] for methods in api["paths"].values() for row in methods.values()]
        if len(wire_ids) != len(b) or set(wire_ids) != set(b):
            raise ValueError("OpenAPI operation universe")
    operation_rows = []
    for s in ids:
        row = dict(ops[s])
        for ss, api in zip(stages_by_id, apis):
            check_wire(ss[s], api)
        if row["response_schema"] == {"$ref": URI + "#/$defs/Wire_" + s}:
            row["response_schema"] = "@Wire(operation_id)"
        if isinstance(row["request_schema"], dict):
            ref = row["request_schema"].get("$ref")
            if ref and ref.startswith(URI + "#/$defs/"):
                row["request_schema"] = "@E201:" + ref.split("/$defs/")[1]
        row["handler_ticket"] = owners[s]
        operation_rows.append(row)
    caps = []
    for cap in book["capabilities"]:
        caps.append({k: ([positions[i] for i in v] if k == "operation_ids" else v)
                     for k, v in cap.items() if k != "operations"})
    resources = [{k: ([positions[i] for i in v] if k == "operations" else v) for k, v in r.items()}
                 for r in book["resource_registry"]]
    fields = {k: v for k, v in book.items() if k not in ("capabilities", "resource_registry")}
    guards = {}
    for stage, snapshot in zip(("original", "O207", "O208"), stages_by_id):
        guards[stage] = {i: snapshot[s]["milestone_guards"] for i, s in enumerate(ids) if "milestone_guards" in snapshot[s]}
    return {"identities": header(), "legend": "Operation ordinals are zero-based table row indices. "
            "@Wire(operation_id) = {$ref: E201 URI#/$defs/Wire_<operation_id>}; "
            "@E201:<name> = {$ref: E201 URI#/$defs/<name>}. Cap operations expand from ordered operation_ids.",
            "E201_URI": URI, "manifest": fields, "operation_table": table(operation_rows),
            "descriptors": table(caps), "resource_registry": table(resources), "milestone_guard_stages": guards,
            "http_guard_stages": http_guard_stages(ids),
            "milestone_protocol_stages": [b.get("milestone_protocol_binding") for b in books],
            "stage_guard_definitions": {s: indexed(s + "-owner-overlay")[0]["handler_guards"] for s in ("O207", "O208")}}


def verify_registry(view):
    """Re-expand from the supplied documentary object. Expected values are read independently."""
    books = stages("E201-capabilities")
    book = books[-1]
    owners = json.loads((V09 / "operation-owners.json").read_bytes())
    ops = expand_table(view["operation_table"])
    for op in ops:
        s = op["operation_id"]
        if op.pop("handler_ticket") != owners[s]:
            raise ValueError("wrong handler")
        if op["response_schema"] == "@Wire(operation_id)":
            op["response_schema"] = {"$ref": URI + "#/$defs/Wire_" + s}
        r = op["request_schema"]
        if isinstance(r, str) and r.startswith("@E201:"):
            op["request_schema"] = {"$ref": URI + "#/$defs/" + r[6:]}
    ids = [row["operation_id"] for row in ops]
    if len(ids) != len(set(ids)) or set(ids) != set(owners):
        raise ValueError("operation universe")
    for cap, source in zip(expand_table(view["descriptors"]), book["capabilities"], strict=True):
        bindings = [ops[i] for i in cap["operation_ids"]]
        cap["operation_ids"] = [o["operation_id"] for o in bindings]
        if raw(cap) != raw({k:v for k,v in source.items() if k != "operations"}) or raw(bindings) != raw(source["operations"]):
            raise ValueError(f"descriptor/operation field mismatch {source['id']}")
    for row, source in zip(expand_table(view["resource_registry"]), book["resource_registry"], strict=True):
        row["operations"] = [ids[i] for i in row["operations"]]
        if raw(row) != raw(source):
            raise ValueError("resource field mismatch")
    if raw(view["manifest"]) != raw({k:v for k,v in book.items() if k not in ("capabilities", "resource_registry")}):
        raise ValueError("manifest metadata")
    for stage, b in zip(("original","O207","O208"), books):
        source = unique_ops(b)
        wanted = {str(i): source[s]["milestone_guards"] for i, s in enumerate(ids) if "milestone_guards" in source[s]}
        if raw(view["milestone_guard_stages"][stage]) != raw(wanted):
            raise ValueError("wrong milestone stage")
    if raw(view["milestone_protocol_stages"]) != raw([b.get("milestone_protocol_binding") for b in books]):
        raise ValueError("wrong protocol binding snapshot")
    if raw(view["http_guard_stages"]) != raw(http_guard_stages(ids)):
        raise ValueError("wrong HTTP guard snapshot")
    for stage in ("O207","O208"):
        if raw(view["stage_guard_definitions"][stage]) != raw(indexed(stage+"-owner-overlay")[0]["handler_guards"]):
            raise ValueError("wrong guard definition")
    if view["identities"] != header() or view["E201_URI"] != URI:
        raise ValueError("wrong document identity")


def read_adapter():
    """Only the narrow first typed consumer. Domain owners activate their own types and endpoints."""
    api = stages("E201-openapi")[-1]
    contract = stages("E201-contracts")[-1]
    path = "/v1/engine/capabilities"
    operation = api["paths"][path]["get"]
    definitions = {}
    def visit(node):
        if isinstance(node, dict):
            if "$ref" in node:
                base, key = node["$ref"].split("#/$defs/")
                if base != contract["$id"]:
                    raise ValueError("unregistered imported schema in bootstrap")
                if key not in definitions:
                    definitions[key] = contract["$defs"][key]
                    visit(definitions[key])
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)
    visit(operation)
    return {"identities": header(), "method":"GET", "path":path, "owner":"FUND05", "operation":operation,
            "components":api["components"], "registry":api["x-contract-registry"], "authentication":api["x-authentication"],
            "wire_schema_uri":contract["$id"], "definitions":definitions}


def semantic_registration():
    """Interpreted bindings for a generic pass-through implementation; bulk rows use verify_registry."""
    whole = registry_view()
    verify_registry(whole)
    book = stages("E201-capabilities")[-1]
    original, prospect, eff = stages("E201-openapi")
    ids = list(unique_ops(book))
    # Include every distinct structured guard body and the complete classifications of exceptional routes.
    guard_examples = {}
    for stage, api in zip(("original", "O207", "O208"), (original, prospect, eff)):
        for path, methods in api["paths"].items():
            for method, row in methods.items():
                guards = {k:v for k,v in row.items() if "guard" in k}
                if guards:
                    guard_examples.setdefault(raw(guards), (stage, method, path, row["operationId"], guards))
    rc = book["resource_registry"]
    cap = book["capabilities"]
    ops = unique_ops(book)
    return {"identities": header(), "legend": whole["legend"], "fixed_rule": book["fixed_denominator_rule"],
            "selection": "Mechanical data only: every literal unimplemented label/route/URI/guard/owner is copied by a generic typed projection, exhaustive independent field-by-field equivalence across all source rows is mandatory. A consumer interpreting any further value must add the actual source closure and remeasure.",
            "shapes": {"descriptor": len({tuple(row) for row in cap}),
                       "descriptor_fields": sorted({tuple(row) for row in cap}),
                       "operation_fields": sorted({tuple(row) for row in ops.values()}),
                       "resource_fields": sorted({tuple(row) for row in rc})},
            "source_family_counts": [len(cap), sum(len(c["operations"]) for c in cap), len(ids), len(rc),
                                     len(book["inherited_manual_duties"])],
            "resource_examples": [rc[0], rc[-1]],
            "manual_duties": table(book["inherited_manual_duties"]),
            "pruned": book["pruned_operations"], "aliases": book["operation_aliases"],
            "study_binding": book["study_protocol_binding"], "current_milestone_binding": book["milestone_protocol_binding"],
            "guard_definitions": whole["stage_guard_definitions"], "http_guard_examples": list(guard_examples.values()),
            "binary_operations": [r for r in ops.values() if r["response_schema"] == {"type":"string","format":"binary"}],
            "bootstrap": read_adapter()}


if __name__ == "__main__":
    import sys
    result = registry_view()
    verify_registry(result)
    if sys.argv[1:] == ["registry"]:
        print(raw(result))
    elif sys.argv[1:] == ["semantic"]:
        print(raw(semantic_registration()))
    elif sys.argv[1:] == ["adapter"]:
        print(raw(read_adapter()))
    else:
        print("Verified registry and", len(read_adapter()["definitions"]), "bootstrap schema selections")
