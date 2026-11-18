"""Lossless documentary views for scoped registry and typed read planning. No engine imports."""

import collections
import copy
import hashlib
import json
from functools import lru_cache
from itertools import pairwise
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
    (item,) = [e for e in INDEX if e["path"] == str(path)]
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
            applied.append(
                {
                    "stage": stage,
                    "path": item["path"],
                    "selector": ch["selector"],
                    "old_exists": exists,
                    "old_value_sha256": node_hash(old),
                    "new_value_sha256": node_hash(ch["new_value"]),
                }
            )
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
    variants = [
        values,
        {
            "dictionary": [json.loads(v) for v in unique],
            "indices": [positions[raw(v)] for v in values],
        },
    ]
    common, _ = counts.most_common(1)[0]
    variants.append(
        {
            "default": json.loads(common),
            "exceptions": {i: v for i, v in enumerate(values) if raw(v) != common},
        }
    )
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
        packed.append(
            {
                "indices": indices if len(indices) != len(rows) else "all",
                "columns": {key: column([rows[i][key] for i in indices]) for key in keys},
            }
        )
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
    names = (
        "E201-capabilities",
        "E201-openapi",
        "E201-contracts",
        "O207-owner-overlay",
        "O208-owner-overlay",
    )
    return {
        name: {k: indexed(name)[1][k] for k in ("path", "original_sha256", "effective_file_sha256")}
        for name in names
    }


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
        row["operation_id"],
        row["permission"],
        row["effect_owner"],
    ):
        raise ValueError(f"HTTP binding {row['operation_id']}")
    request = (
        wire.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
    )
    # Queued commands return receipts; x-result-schema is the declared eventual output.
    result = wire.get("x-result-schema")
    responses = [v for k, v in wire["responses"].items() if k.startswith("2")]
    schemas = [media["schema"] for r in responses for media in r.get("content", {}).values()]
    if request != row["request_schema"] or row["response_schema"] not in [result, *schemas]:
        raise ValueError(f"schema binding {row['operation_id']}")
    if any(
        g not in wire.get("x-mandatory-handler-guards", []) for g in row.get("milestone_guards", [])
    ):
        raise ValueError(f"guard binding {row['operation_id']}")


STAGES = ("original", "O207", "O208")
TOKEN = "@@E201_OPERATION_ID@@"


def operation_rows(api):
    rows = {}
    for path, methods in api["paths"].items():
        for method, body in methods.items():
            key = body["operationId"]
            if key in rows:
                raise ValueError(f"duplicate HTTP operation {key}")
            rows[key] = {"method": method, "path": path, "operation": body}
    return rows


def http_envelopes(ids):
    """Full source objects. Later snapshots inherit only byte-equal complete rows."""
    snapshots = {}
    previous = {}
    for stage, api in zip(STAGES, stages("E201-openapi"), strict=True):
        rows = operation_rows(api)
        if set(rows) != set(ids):
            raise ValueError("HTTP universe differs")
        changed = [
            i
            for i, key in enumerate(ids)
            if key not in previous or raw(previous[key]) != raw(rows[key])
        ]
        # Factor per-operation references before column coding. Reject any literal
        # collision; expansion restores the exact JSON object, including member order.
        packed = []
        for i in changed:
            key = ids[i]
            row = rows[key]
            body = raw(row["operation"])
            if TOKEN in body:
                raise ValueError("reserved documentary substitution token")
            packed.append(json.loads(body.replace(key, TOKEN)))
        snapshots[stage] = {
            "ordinal": changed,
            "method": column([rows[ids[i]]["method"] for i in changed]) if changed else [],
            "path": column([rows[ids[i]]["path"] for i in changed]) if changed else [],
            "operation": table(packed),
            "document": {k: v for k, v in api.items() if k != "paths"},
        }
        previous = rows
    return snapshots


def expand_http(snapshot, previous, ids):
    rows = previous.copy()
    changed = snapshot["ordinal"]
    if len(set(changed)) != len(changed) or any(
        type(i) is not int or i < 0 or i >= len(ids) for i in changed
    ):
        raise ValueError("invalid HTTP stage ordinal")
    methods = expand_column(snapshot["method"], len(changed))
    paths = expand_column(snapshot["path"], len(changed))
    for i, method, path, packed in zip(
        changed, methods, paths, expand_table(snapshot["operation"]), strict=True
    ):
        key = ids[i]
        rows[key] = {
            "method": method,
            "path": path,
            "operation": json.loads(raw(packed).replace(TOKEN, key)),
        }
    return rows


@lru_cache(None)
def original_http_oracle():
    """Build a separate expectation directly from original OpenAPI bytes and overlay documents.

    Do not use stages(), the capability row order, the registry projector or its decoder.
    Keep immutable serialized values outside the mutable projected snapshot.
    """
    api, entry = indexed("E201-openapi")
    expected = []
    for stage in STAGES:
        if stage != "original":
            overlay, _ = indexed(stage + "-owner-overlay")
            for change in overlay["changes"]:
                if change["file"] != entry["path"]:
                    continue
                node, key = parent(api, change["selector"])
                if (key in node) != change["old_exists"] or raw(node.get(key)) != raw(
                    change["old_value"]
                ):
                    raise ValueError("independent OpenAPI overlay precondition")
                node[key] = change["new_value"]
        operations = {
            body["operationId"]: raw({"method": method, "path": path, "operation": body})
            for path, verbs in api["paths"].items()
            for method, body in verbs.items()
        }
        if len(operations) != sum(map(len, api["paths"].values())):
            raise ValueError("duplicate original HTTP identity")
        expected.append(
            (
                raw({k: v for k, v in api.items() if k != "paths"}),
                operations,
                sha(raw(api).encode()),
            )
        )
    if (
        sha((json.dumps(api, ensure_ascii=False, indent=2) + "\n").encode())
        != entry["effective_file_sha256"]
    ):
        raise ValueError("independent effective OpenAPI digest")
    return expected


def verify_http(snapshots, ids):
    prior = {}
    if list(snapshots) != list(STAGES):
        raise ValueError("HTTP stages or order differ")
    for stage, (metadata, source, _seal) in zip(STAGES, original_http_oracle(), strict=True):
        snapshot = snapshots[stage]
        actual = expand_http(snapshot, prior, ids)
        if raw(snapshot["document"]) != metadata or set(actual) != set(source):
            raise ValueError(f"{stage} HTTP document or operation set differs")
        for key, row in actual.items():
            if raw(row) != source[key]:
                raise ValueError(f"{stage} full HTTP envelope differs for {key}")
        prior = actual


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
    for b, api in zip(stages_by_id, apis, strict=True):
        wire_ids = [
            row["operationId"] for methods in api["paths"].values() for row in methods.values()
        ]
        if len(wire_ids) != len(b) or set(wire_ids) != set(b):
            raise ValueError("OpenAPI operation universe")
    operation_rows = []
    for s in ids:
        row = dict(ops[s])
        for ss, api in zip(stages_by_id, apis, strict=True):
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
        caps.append(
            {
                k: ([positions[i] for i in v] if k == "operation_ids" else v)
                for k, v in cap.items()
                if k != "operations"
            }
        )
    resources = [
        {k: ([positions[i] for i in v] if k == "operations" else v) for k, v in r.items()}
        for r in book["resource_registry"]
    ]
    fields = {k: v for k, v in book.items() if k not in ("capabilities", "resource_registry")}
    guards = {}
    for stage, snapshot in zip(("original", "O207", "O208"), stages_by_id, strict=True):
        guards[stage] = {
            i: snapshot[s]["milestone_guards"]
            for i, s in enumerate(ids)
            if "milestone_guards" in snapshot[s]
        }
    return {
        "identities": header(),
        "legend": "Operation ordinals are zero-based table row indices. "
        "@Wire(operation_id) = {$ref: E201 URI#/$defs/Wire_<operation_id>}; "
        "@E201:<name> = {$ref: E201 URI#/$defs/<name>}. Cap operations expand from "
        "ordered operation_ids.",
        "E201_URI": URI,
        "manifest": fields,
        "operation_table": table(operation_rows),
        "descriptors": table(caps),
        "resource_registry": table(resources),
        "milestone_guard_stages": guards,
        "http_envelopes": http_envelopes(ids),
        "milestone_protocol_stages": [b.get("milestone_protocol_binding") for b in books],
        "stage_guard_definitions": {
            s: indexed(s + "-owner-overlay")[0]["handler_guards"] for s in ("O207", "O208")
        },
    }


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
        if raw(cap) != raw({k: v for k, v in source.items() if k != "operations"}) or raw(
            bindings
        ) != raw(source["operations"]):
            raise ValueError(f"descriptor/operation field mismatch {source['id']}")
    for row, source in zip(
        expand_table(view["resource_registry"]), book["resource_registry"], strict=True
    ):
        row["operations"] = [ids[i] for i in row["operations"]]
        if raw(row) != raw(source):
            raise ValueError("resource field mismatch")
    if raw(view["manifest"]) != raw(
        {k: v for k, v in book.items() if k not in ("capabilities", "resource_registry")}
    ):
        raise ValueError("manifest metadata")
    for stage, b in zip(("original", "O207", "O208"), books, strict=True):
        source = unique_ops(b)
        wanted = {
            str(i): source[s]["milestone_guards"]
            for i, s in enumerate(ids)
            if "milestone_guards" in source[s]
        }
        if raw(view["milestone_guard_stages"][stage]) != raw(wanted):
            raise ValueError("wrong milestone stage")
    if raw(view["milestone_protocol_stages"]) != raw(
        [b.get("milestone_protocol_binding") for b in books]
    ):
        raise ValueError("wrong protocol binding snapshot")
    verify_http(view["http_envelopes"], ids)
    for stage in ("O207", "O208"):
        if raw(view["stage_guard_definitions"][stage]) != raw(
            indexed(stage + "-owner-overlay")[0]["handler_guards"]
        ):
            raise ValueError("wrong guard definition")
    if view["identities"] != header() or view["E201_URI"] != URI:
        raise ValueError("wrong document identity")


def read_adapter():
    """Read the bounded first typed consumer. Domain owners subsequently activate their routes."""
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
    result = {
        "identities": header(),
        "method": "GET",
        "path": path,
        "owner": "FUND05",
        "operation": operation,
        "components": api["components"],
        "registry": api["x-contract-registry"],
        "authentication": api["x-authentication"],
        "wire_schema_uri": contract["$id"],
        "definitions": definitions,
    }
    verify_adapter(result)
    return result


@lru_cache(None)
def source_contract_bytes():
    """Produce an immutable independent schema oracle with the registered effective digest."""
    doc, entry = indexed("E201-contracts")
    for edit in entry["applied_selectors"]:
        if edit["stage"] == O203:
            node, key = parent(doc, edit["selector"])
            if raw(node[key]) != raw(edit["old"]):
                raise ValueError("contract lookup before-image")
            node[key] = edit["new"]
    for stage in STAGES[1:]:
        overlay, _ = indexed(stage + "-owner-overlay")
        for edit in overlay["changes"]:
            if edit["file"] == entry["path"]:
                node, key = parent(doc, edit["selector"])
                exists = isinstance(node, list) or key in node
                if exists != edit["old_exists"] or raw(node[key] if exists else None) != raw(
                    edit["old_value"]
                ):
                    raise ValueError("contract overlay before-image")
                node[key] = edit["new_value"]
    data = (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()
    if sha(data) != entry["effective_file_sha256"]:
        raise ValueError("independent effective E201 schema identity")
    return data


def verify_adapter(candidate):
    document, operations, _seal = original_http_oracle()[-1]
    meta = json.loads(document)
    source = json.loads(operations["arch_c01_4"])
    schemas = json.loads(source_contract_bytes())
    # The original typed GET is the sole activated client shape in this split.
    expected = {
        "Wire_arch_c01_4",
        "CapabilityDescriptor",
        "ActionAvailability",
        "Ref",
        "VersionedRef",
        "UnversionedRef",
        "Problem",
    }
    if set(candidate["definitions"]) != expected or any(
        raw(candidate["definitions"][key]) != raw(schemas["$defs"][key]) for key in expected
    ):
        raise ValueError("wrong effective typed definition")
    if (
        candidate["method"],
        candidate["path"],
        raw(candidate["operation"]),
        candidate["owner"],
    ) != (source["method"].upper(), source["path"], raw(source["operation"]), "FUND05"):
        raise ValueError("wrong original typed GET or owner")
    for key, orig in (
        ("components", "components"),
        ("registry", "x-contract-registry"),
        ("authentication", "x-authentication"),
    ):
        if raw(candidate[key]) != raw(meta[orig]):
            raise ValueError(f"typed GET {key}")
    if candidate["identities"] != header() or candidate["wire_schema_uri"] != schemas["$id"]:
        raise ValueError("typed GET schema/source identity")


def consumer_bindings():
    """Material interpreted for safe discovery. Never a router for future operations."""
    snapshots = []
    original_documents = original_http_oracle()
    for stage, api, (metadata, original, seal) in zip(
        STAGES, stages("E201-openapi"), original_documents, strict=True
    ):
        by_id = operation_rows(api)
        # Every remaining literal is an opaque exact method/path/operation join for its
        # original owner. The stage seal also makes changes to any unknown extension visible.
        whole = sha(raw(api).encode())
        if whole != seal:
            raise ValueError(f"{stage} full HTTP source identity differs")
        compact = {}
        for key, row in by_id.items():
            if raw(row) != original[key]:
                raise ValueError(f"{stage} source association differs for {key}")
            op = row["operation"]
            if (
                "x-kind-permissions" in op
                or op.get("x-read-only")
                or "x-current-projection" in op
                or any(
                    media.get("schema") == {"type": "string", "format": "binary"}
                    for response in op["responses"].values()
                    for media in response.get("content", {}).values()
                )
                or key == "sem_c07_4"
            ):
                compact[key] = row
        conditions = {}
        for key, row in by_id.items():
            # Exact associations of all stage-specific protocol and handler guard references.
            rules = {
                k: v
                for k, v in row["operation"].items()
                if k
                in (
                    "x-study-protocol-binding",
                    "x-milestone-binding",
                    "x-mandatory-handler-guards",
                    "x-converged-guard-contract",
                )
            }
            if rules:
                conditions[key] = rules
        snapshots.append(
            {
                "stage": stage,
                "full_openapi_stage_seal": whole,
                "document": json.loads(metadata),
                "interpreted_examples": compact,
                "protocol_by_operation": conditions,
            }
        )

    # Store the exact initial rows once. Factor repeated structures by member and
    # encode later per-operation edits at their changed top-level members only.
    def rows(items):
        return {"ids": list(items), "rows": table(list(items.values()))}

    def changes(before, after):
        return {
            "removed": [key for key in before if key not in after],
            "replace": {
                key: value
                for key, value in after.items()
                if key not in before or raw(value) != raw(before[key])
            },
        }

    def wire_rows(items):
        return {
            key: {"method": row["method"], "path": row["path"], **row["operation"]}
            for key, row in items.items()
        }

    first = snapshots[0]
    result = [
        {
            "stage": first["stage"],
            "full_openapi_stage_seal": first["full_openapi_stage_seal"],
            "document": first["document"],
            "interpreted_examples": rows(wire_rows(first["interpreted_examples"])),
            "protocol_by_operation": rows(first["protocol_by_operation"]),
        }
    ]
    for old, new in pairwise(snapshots):
        delta = {
            "stage": new["stage"],
            "full_openapi_stage_seal": new["full_openapi_stage_seal"],
            "document": changes(old["document"], new["document"]),
        }
        for section in ("interpreted_examples", "protocol_by_operation"):
            prior = old[section]
            updated = new[section]
            if section == "interpreted_examples":
                prior, updated = wire_rows(prior), wire_rows(updated)
            patch = {
                key: changes(prior.get(key, {}), value)
                for key, value in updated.items()
                if key not in prior or raw(value) != raw(prior[key])
            }
            delta[section] = {
                "removed_ids": [k for k in prior if k not in updated],
                "edits_by_id": patch,
            }
        result.append(delta)
    contracts = stages("E201-contracts")[-1]
    adapter = read_adapter()
    verify_adapter(adapter)
    if raw(contracts["x-authoring-kind-permissions"]) != raw(
        json.loads(source_contract_bytes())["x-authoring-kind-permissions"]
    ):
        raise ValueError("wrong effective kind permission rules")
    packet = {
        "source_join": "For each ordinal in the versioned capability book, join its "
        "original era method/path "
        "to the entire OpenAPI operation and require equal operationId. Compare the "
        "whole object and document "
        "against the original and both ordered overlays, including all unrecognized "
        "fields. Stage seals use "
        "SHA-256 of compact ordered UTF-8 source JSON. Only the first stage is full "
        "below, successors apply "
        "removals then replacements at document and per-ID member level. Decode "
        "original ids/rows with expand_table. No operation receipt/result/body beyond "
        "arch_c01_4 is a typed client here.",
        "stages": result,
        "effective_contract_kind_permissions": contracts["x-authoring-kind-permissions"],
        "typed_bootstrap": adapter,
    }

    verify_consumer_bindings(packet)
    return packet


def verify_consumer_bindings(packet):
    """Decode the consumer's supplied bytes against a direct raw-document operation oracle."""
    examples = {
        "e201_ops_2",
        "e201_precondition_read",
        "e201_artifact_content",
        "e201_authoring_create",
        "e201_authoring_read",
        "sem_c07_4",
        "e201_result_part_bytes",
        "e201_delivery_content",
    }
    protocol_fields = (
        "x-study-protocol-binding",
        "x-milestone-binding",
        "x-mandatory-handler-guards",
        "x-converged-guard-contract",
    )

    def apply(node, delta):
        for key in delta["removed"]:
            del node[key]
        node.update(delta["replace"])

    def unpack_rows(packed):
        pairs = list(zip(packed["ids"], expand_table(packed["rows"]), strict=True))
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate semantic row")
        return copy.deepcopy(dict(pairs))

    current = {}
    for stage, snapshot, (metadata, raw_ops, seal) in zip(
        STAGES, packet["stages"], original_http_oracle(), strict=True
    ):
        if snapshot["stage"] != stage or snapshot["full_openapi_stage_seal"] != seal:
            raise ValueError("semantic stage identity differs")
        if stage == "original":
            doc = copy.deepcopy(snapshot["document"])
            current = {
                k: unpack_rows(snapshot[k])
                for k in ("interpreted_examples", "protocol_by_operation")
            }
        else:
            apply(doc, snapshot["document"])
            for group, data in current.items():
                for key in snapshot[group]["removed_ids"]:
                    del data[key]
                for key, delta in snapshot[group]["edits_by_id"].items():
                    apply(data.setdefault(key, {}), delta)
        if raw(doc) != metadata or set(current["interpreted_examples"]) != examples:
            raise ValueError("semantic document or exceptional operation set differs")
        rules = {}
        for key, encoded in raw_ops.items():
            row = json.loads(encoded)
            operation = row["operation"]
            if key in examples:
                fields = {"method": row["method"], "path": row["path"], **operation}
                if raw(current["interpreted_examples"][key]) != raw(fields):
                    raise ValueError(f"{stage} interpreted envelope differs {key}")
            required = {k: v for k, v in operation.items() if k in protocol_fields}
            if required:
                rules[key] = required
        # Lookup iteration order can differ across overlays. Each associated value is exact.
        if set(current["protocol_by_operation"]) != set(rules) or any(
            raw(current["protocol_by_operation"][k]) != raw(v) for k, v in rules.items()
        ):
            raise ValueError("wrong operation-specific stage protocol bindings")
    verify_adapter(packet["typed_bootstrap"])
    if raw(packet["effective_contract_kind_permissions"]) != raw(
        json.loads(source_contract_bytes())["x-authoring-kind-permissions"]
    ):
        raise ValueError("wrong semantic permission contract")


def semantic_registration():
    """Interpreted bindings for the generic projector. Verify every bulk row independently."""
    whole = registry_view()
    verify_registry(whole)
    book = stages("E201-capabilities")[-1]
    ids = list(unique_ops(book))
    rc = book["resource_registry"]
    cap = book["capabilities"]
    ops = unique_ops(book)
    return {
        "identities": header(),
        "legend": whole["legend"],
        "fixed_rule": book["fixed_denominator_rule"],
        "selection": "Mechanical data only: every literal unimplemented "
        "label/route/URI/guard/owner is copied by a generic typed "
        "projection, exhaustive independent field-by-field equivalence "
        "across all source rows is mandatory. A consumer interpreting any "
        "further value must add the actual source closure and remeasure.",
        "shapes": {
            "descriptor": len({tuple(row) for row in cap}),
            "descriptor_fields": sorted({tuple(row) for row in cap}),
            "operation_fields": sorted({tuple(row) for row in ops.values()}),
            "resource_fields": sorted({tuple(row) for row in rc}),
        },
        "source_family_counts": [
            len(cap),
            sum(len(c["operations"]) for c in cap),
            len(ids),
            len(rc),
            len(book["inherited_manual_duties"]),
        ],
        "resource_examples": [rc[0], rc[-1]],
        "manual_duties": table(book["inherited_manual_duties"]),
        "pruned": book["pruned_operations"],
        "aliases": book["operation_aliases"],
        "study_binding": book["study_protocol_binding"],
        "current_milestone_binding": book["milestone_protocol_binding"],
        "guard_definitions": whole["stage_guard_definitions"],
        "http_source_associations_and_interpreted_rules": consumer_bindings(),
        "binary_operations": [
            r
            for r in ops.values()
            if r["response_schema"] == {"type": "string", "format": "binary"}
        ],
        "bootstrap": read_adapter(),
    }


if __name__ == "__main__":
    import sys

    result = registry_view()
    verify_registry(result)
    if sys.argv[1:] == ["registry"]:
        print(raw(result))
    elif sys.argv[1:] == ["semantic"]:
        print(raw(semantic_registration()))
    elif sys.argv[1:] == ["reader"]:
        print(raw(consumer_bindings()))
    elif sys.argv[1:] == ["adapter"]:
        print(raw(read_adapter()))
    else:
        print(
            "Verified registry and",
            len(read_adapter()["definitions"]),
            "bootstrap schema selections",
        )
