"""Shared support for the schema tests: the two planning-companion decoders, altered copies of the
pinned sources, C202 and IR instance builders, and the policy-record corpus.

The DATA00J0 companion (``docs/build/planning/v09/packets/DATA00J0/companion.json``) is decoded by
``decode_closure_companion`` with its own ``decode_rule`` (``$packet_value`` expands a dictionary
entry; ``$packet_object`` expands a base object and replaces exactly the named keys, same key set,
no implicit deletion; it also reads the DATA00F0 ``delete``/``set`` form). The DATA00F0 companion
is decoded by ``decode_shared_fixtures_companion``, its own decoder (``{$packet_object: id, delete:
[...], set: {...}}`` expands the base object, deletes exactly the listed keys, then adds/replaces
each ``set`` key; malformed packet nodes are refused; the dictionary ids used are recorded). The two
are kept deliberately independent: each is the reading of one packet's own decode rule, and
``test_companion.py`` checks the 110 selections the packets share under both readings. Neither
uses the library, so the library's inventory and bodies are checked against the planning
contracts, never against themselves.

Altered sources are always private copies: the probes re-hash their own changed bytes, and no
committed byte is edited.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from engine.schemas import (
    C201,
    C202,
    D201,
    F2,
    SchemaDocument,
    SchemaEntry,
    SchemaRegistry,
    SchemaValidator,
    Selection,
    register,
)
from tests.support.paths import REPO_ROOT, packet
from tests.support.schemas import CLOSURE_SELECTIONS

CLOSURE_COMPANION = packet("DATA00J0") / "companion.json"
SHARED_FIXTURES_COMPANION = packet("DATA00F0") / "companion.json"


class DecodeError(ValueError):
    pass


def decode_closure_companion(path: Path) -> dict[str, Any]:
    """The losslessly decoded ``roots`` of a dictionary-encoded companion (DATA00J0's rule)."""
    packet = json.loads(path.read_bytes())
    dictionary = packet["dictionary"]

    def decode(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node) == {"$packet_value"}:
                return decode(dictionary[node["$packet_value"]])
            if set(node) == {"$packet_object", "set"}:
                # DATA00J0 rule: replace exactly the named keys; same key set as the base.
                base = decode(dictionary[node["$packet_object"]])
                explicit = {k: decode(v) for k, v in node["set"].items()}
                if not isinstance(base, dict) or not set(explicit) <= set(base):
                    raise DecodeError(f"override keys {sorted(explicit)} not in the base object")
                return {k: explicit.get(k, v) for k, v in base.items()}
            if set(node) == {"$packet_object", "delete", "set"}:
                # DATA00F0 rule: delete exactly the listed keys, then add/replace each set key.
                base = decode(dictionary[node["$packet_object"]])
                if not isinstance(base, dict) or not set(node["delete"]) <= set(base):
                    raise DecodeError(f"deleted keys {node['delete']} not in the base object")
                kept = {k: v for k, v in base.items() if k not in node["delete"]}
                return kept | {k: decode(v) for k, v in node["set"].items()}
            return {k: decode(v) for k, v in node.items()}
        if isinstance(node, list):
            return [decode(item) for item in node]
        return node

    roots = decode(packet["roots"])
    assert isinstance(roots, dict)
    return roots


def decode_shared_fixtures_companion(
    path: Path = SHARED_FIXTURES_COMPANION,
) -> tuple[dict[str, Any], set[str]]:
    """The DATA00F0 decoder: the decoded ``roots`` and the set of dictionary ids it used."""
    packet = json.loads(path.read_bytes())
    dictionary = packet["dictionary"]
    used: set[str] = set()

    def expand(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node) == {"$packet_value"}:
                used.add(node["$packet_value"])
                return expand(dictionary[node["$packet_value"]])
            if set(node) == {"$packet_object", "delete", "set"}:
                used.add(node["$packet_object"])
                base = expand(dictionary[node["$packet_object"]])
                if not isinstance(base, dict) or not set(node["delete"]) <= set(base):
                    raise DecodeError(f"deleted keys {node['delete']} are not in the base")
                kept = {k: v for k, v in base.items() if k not in node["delete"]}
                return kept | {k: expand(v) for k, v in node["set"].items()}
            if "$packet_value" in node or "$packet_object" in node:
                raise DecodeError(f"malformed packet node {sorted(node)}")
            return {k: expand(v) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(item) for item in node]
        return node

    roots = expand(packet["roots"])
    assert isinstance(roots, dict)
    return roots, used


def file_bytes(path: str) -> bytes:
    """The committed bytes of a repository path."""
    return (REPO_ROOT / path).read_bytes()


def closure_selectors(document: object) -> list[str]:
    """The DATA00J0 selectors of ``document``, in registration order."""
    return [selector for d, selector in CLOSURE_SELECTIONS if d is document]


# The C201 ``Digest`` definition's opening line: members inserted after it start that body.
DIGEST_ANCHOR = '    "Digest": {\n'


def register_with_digest_prefix(original: bytes, inserted: str) -> SchemaRegistry:
    """Register the DATA00J0 selections with ``inserted`` (keyword members) added at the start of
    C201 ``Digest``, in re-hashed source bytes."""
    text = original.decode("utf-8")
    assert text.count(DIGEST_ANCHOR) == 1
    data = text.replace(DIGEST_ANCHOR, DIGEST_ANCHOR + "      " + inserted + "\n").encode("utf-8")
    changed = dataclasses.replace(C201, sha256=hashlib.sha256(data).hexdigest())
    documents = {C201: changed, C202: C202, D201: D201, F2: F2}
    selections = [Selection(documents[d], s) for d, s in CLOSURE_SELECTIONS]
    return register("X", selections, sources={C201.path: data})


def synthetic_document(name: str, defs: dict[str, Any]) -> tuple[SchemaDocument, dict[str, bytes]]:
    """A 2020-12 schema document ``urn:test:<name>:1`` holding ``defs``, and its source bytes."""
    data = json.dumps(
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"urn:test:{name}:1",
            "$defs": defs,
        }
    ).encode()
    document = SchemaDocument(
        path=f"tests/synthetic/{name}.json",
        uri=f"urn:test:{name}:1",
        version="1",
        sha256=hashlib.sha256(data).hexdigest(),
    )
    return document, {document.path: data}


# The C201 ``Digest`` definition, by URI, and its pinned version and digest.
DIGEST = f"{C201.uri}#/$defs/Digest"
PINNED = {"version": C201.version, "digest": C201.sha256}


def digest_instance(hex_value: str, subject: str = "manifest") -> dict[str, Any]:
    """A C201 ``Digest`` instance."""
    return {"algorithm": "sha256", "subject": subject, "hex": hex_value}


# The C202 recursive ``IRExpression`` definition, and a leaf it refuses and one it accepts.
IR = "/$defs/IRExpression"
INVALID_LEAF = {"op": "read", "selector": ""}  # minLength 1
VALID_LEAF = {"op": "read", "selector": "a"}


def ir_chain(levels: int, leaf: dict[str, Any]) -> dict[str, Any]:
    """``levels`` IRExpression objects: ``levels - 1`` ``preserve_native`` wrappers around
    ``leaf``."""
    value = leaf
    for _ in range(levels - 1):
        value = {"op": "preserve_native", "input": value}
    return value


def c202_entry(validator: SchemaValidator, selector: str) -> SchemaEntry:
    """The registered C202 entry at ``selector``, at C202's pinned version and digest."""
    return validator.registry.require(C202.uri, selector, version=C202.version, digest=C202.sha256)


def policy_record_corpus() -> list[tuple[str, object]]:
    """The use-policy records built from ``World`` as (F2 definition, instance) pairs."""
    from engine.use_policy import Binding, Evaluation, evaluate_use, gate
    from tests.support.use_policy import T1, World, ref

    corpus: list[tuple[str, object]] = []
    world = World()
    world.decide()
    world.entitle()
    requests = [world.request(), world.request(purpose_class="sensitive_unknown")]
    for request in requests:
        evaluation = evaluate_use(request, world.registry, world.control, T1)
        assert isinstance(evaluation, Evaluation)
        record = evaluation.to_json()
        corpus += [("F1UseEvaluation", record), ("F1UseScope", record["request_scope"])]
        corpus += [("F1VersionRef", r) for r in record["input_lineage_refs"]]
        corpus += [("F1VersionRef", r) for r in record["decision_versions"]]
        corpus += [("F1KnownValue", record["request_scope"]["actor_nexus"])]
        bound = gate(
            evaluation, act="serve", stage="serve", policy=world.registry, control=world.control,
            retention_ref=ref("RD-1"), retention_allowed=True, evidence_locator="fund04:e",
            now=T1,
        )  # fmt: skip
        if isinstance(bound, Binding):
            binding = bound.to_json()
            corpus += [("PolicyBinding", binding), ("VersionRef", binding["retention_ref"])]
    corpus.append(("F1KnownValue", {"value": None, "unknown_owner": "operator"}))
    return corpus


def mutants(instance: object) -> Iterator[object]:
    """Missing member, extra member, wrong type, bad date-time and enum violations, at every
    object and leaf of the instance (one change per mutant)."""
    if isinstance(instance, dict):
        for key in instance:
            yield {k: v for k, v in instance.items() if k != key}  # missing (required?) member
            for child in mutants(instance[key]):
                yield {**instance, key: child}
        yield {**instance, "unexpected_member": "x"}  # extra member
        yield [instance]  # wrong type
    elif isinstance(instance, list):
        for i, item in enumerate(instance):
            for child in mutants(item):
                yield [*instance[:i], child, *instance[i + 1 :]]
        yield {}  # wrong type
    elif isinstance(instance, str):
        yield 5  # wrong type
        yield "zz-not-an-enum-member"  # enum violation where the string is an enum
        yield "2030-01-01 00:00:00"  # bad RFC 3339 date-time (space separator)
        yield "2030-13-45T25:61:61Z"  # bad date-time
        yield ""  # minLength
    elif isinstance(instance, bool) or instance is None:
        yield "true"
    elif isinstance(instance, int):
        yield -1
        yield "1"
        yield True
