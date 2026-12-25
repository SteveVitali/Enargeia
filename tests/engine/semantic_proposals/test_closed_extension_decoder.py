"""The closed E201 ``OntologyExtensionDraft`` decoder agrees with the pinned definition.

E201 is not one of the registry's schema documents, so the oracle is the committed definition
itself: every mutation is derived mechanically from its ``properties`` (each string's bounds, each
enum, each array's bound and item schema, each E201 ``Ref`` branch, each nullable ref) and must be
refused at the mutated member; the valid body, each property at its bounds, and both ``Ref``
branches are accepted. The proposed signature is the ontology owner's closed ``OntologyVersion``
decoder (``decode_module_version``), reached at ``/proposed_signature``.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from typing import Any

import pytest

from engine.semantic_proposals import ProposalRefusal, decode_extension
from tests.support.paths import REPO_ROOT
from tests.support.semantic_proposals import evidence_ref, extension_body

E201_PATH = REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json"
DEFS: dict[str, Any] = json.loads(E201_PATH.read_text(encoding="utf-8"))["$defs"]
DEFINITION: dict[str, Any] = DEFS["OntologyExtensionDraft"]
REF = "urn:enargeia:phase2:E201:contracts:1#/$defs/Ref"


def accepted(body: Any) -> bool:
    try:
        decode_extension(copy.deepcopy(body))
    except ProposalRefusal:
        return False
    return True


def refusal(body: Any) -> ProposalRefusal:
    with pytest.raises(ProposalRefusal) as caught:
        decode_extension(copy.deepcopy(body))
    return caught.value


def _ref_mutations() -> Iterator[Any]:
    versioned = DEFS["VersionedRef"]
    good = evidence_ref("mutated")
    yield {}
    yield "not-a-ref"
    yield {**good, "extra": "x"}
    yield {k: v for k, v in good.items() if k != "digest"}  # version without digest
    for name, schema in versioned["properties"].items():
        if "pattern" in schema:
            yield {**good, name: "A" * 64}
            yield {**good, name: "a" * 63}
        else:
            yield {**good, name: ""}
            yield {**good, name: "x" * (schema["maxLength"] + 1)}
            yield {**good, name: 7}


def mutations(schema: dict[str, Any]) -> Iterator[Any]:
    """Values ``schema`` refuses, derived from its own keywords."""
    if schema.get("$ref") == REF:
        yield from _ref_mutations()
    elif "anyOf" in schema:
        assert {"type": "null"} in schema["anyOf"]
        (branch,) = [s for s in schema["anyOf"] if s != {"type": "null"}]
        yield from mutations(branch)
    elif "enum" in schema:
        yield "not-a-declared-value"
        yield 1
    elif schema.get("type") == "string":
        yield ""
        yield "x" * (schema["maxLength"] + 1)
        yield None
    elif schema.get("type") == "array":
        yield "not-an-array"
        yield [None] * (schema["maxItems"] + 1)
        for item in mutations(schema["items"]):
            yield [item]


PROPERTIES = sorted(p for p in DEFINITION["properties"] if p != "proposed_signature")


def test_the_decoder_holds_exactly_the_pinned_members() -> None:
    assert set(DEFINITION["required"]) == set(DEFINITION["properties"])
    assert DEFINITION["additionalProperties"] is False
    body = extension_body()
    assert set(body) == set(DEFINITION["properties"])
    assert accepted(body)
    for name in DEFINITION["required"]:
        missing = {k: v for k, v in body.items() if k != name}
        assert refusal(missing).code == "extension_schema_invalid"
    assert refusal({**body, "extra": 1}).code == "extension_schema_invalid"


@pytest.mark.parametrize("name", PROPERTIES)
def test_every_derived_mutation_is_refused_at_its_member(name: str) -> None:
    body = extension_body()
    found = list(mutations(DEFINITION["properties"][name]))
    assert found, name
    for value in found:
        refused = refusal({**body, name: value})
        assert refused.code in ("extension_schema_invalid", "value_shared"), (name, value)
        assert refused.pointer is not None and refused.pointer.startswith(f"/{name}"), (name, value)


@pytest.mark.parametrize("name", PROPERTIES)
def test_each_member_at_its_bounds_is_accepted(name: str) -> None:
    schema = DEFINITION["properties"][name]
    body = extension_body()
    if schema.get("type") == "string":
        assert accepted({**body, name: "x" * schema["maxLength"]})
        assert accepted({**body, name: "x"})
    elif "enum" in schema:
        for value in schema["enum"]:
            assert accepted({**body, name: value})
    elif schema.get("type") == "array":
        item = schema["items"]
        value = evidence_ref("bound") if item.get("$ref") == REF else "x" * item["maxLength"]
        assert accepted({**body, name: [copy.deepcopy(value) for _ in range(3)]})
        assert accepted({**body, name: []})
    elif "anyOf" in schema:
        assert accepted({**body, name: None})
        unversioned = {
            k: v for k, v in evidence_ref("bare").items() if k in ("schema_uri", "kind", "id")
        }
        assert accepted({**body, name: unversioned})


def test_the_signature_is_the_ontology_owners_closed_decoder() -> None:
    body = extension_body()
    signature = dict(body["proposed_signature"], extra=1)
    found = refusal({**body, "proposed_signature": signature})
    assert found.code == "extension_schema_invalid"
    assert found.pointer is not None and found.pointer.startswith("/proposed_signature")
