"""Values returned by the registry's public accessors are copies or frozen: changing them never
alters the registry. Only the private ``_body`` reaches the stored body.

See ADR-022 and E1-07-009.
"""

from __future__ import annotations

import dataclasses
import json

import pytest

from engine import schemas
from engine.codec import canonical_json as cjson
from engine.schemas import (
    C201,
    F2,
    SchemaRegistry,
    Selection,
    register,
)
from tests.engine.schemas.support import (
    closure_selectors,
)
from tests.support.schemas import CLOSURE_DOCUMENTS


def test_values_returned_by_public_accessors_do_not_alter_the_registry(
    closure_only_registry: SchemaRegistry,
) -> None:
    uri = f"{C201.uri}#/$defs/Digest"
    entry = closure_only_registry.lookup_uri(uri)
    before = json.dumps(cjson.encode(entry.body()).decode())
    body = entry.body()
    assert isinstance(body, dict)
    body["type"] = "array"
    body.clear()
    for returned in (
        closure_only_registry.lookup_uri(uri),
        closure_only_registry.lookup_uri(C201.uri, "/$defs/Digest"),
        closure_only_registry.lookup_file(C201.path, "/$defs/Digest"),
        closure_only_registry.require(uri, version=C201.version, digest=C201.sha256),
    ):
        assert returned is entry
        with pytest.raises(dataclasses.FrozenInstanceError):
            returned._body = {}  # type: ignore[misc]
        copy = returned.body()
        assert isinstance(copy, dict)
        copy["additionalProperties"] = True
    # ADR-024: a schema position (the bare ``properties`` map is no longer a $ref target).
    target = closure_only_registry.resolve_ref(entry, "#/$defs/Digest/properties/hex").target()
    assert isinstance(target, dict)
    target.pop("pattern")
    with pytest.raises(TypeError):
        closure_only_registry._by_uri[uri] = entry  # type: ignore[index]
    with pytest.raises(AttributeError):
        closure_only_registry._entries = ()  # type: ignore[misc]
    assert json.dumps(cjson.encode(closure_only_registry.lookup_uri(uri).body()).decode()) == before
    assert (
        "pattern"
        in closure_only_registry.resolve_ref(entry, "#/$defs/Digest/properties/hex").target()
    )  # type: ignore[operator]


def test_the_private_body_is_reachable_only_outside_the_public_api() -> None:
    """Mutating the private ``_body`` does alter a registry, so the guarantee is "cannot be
    altered through its public API". Run on a private registry, never the shared one. See
    ADR-022."""
    private = register("PRIVATE", [Selection(F2, s) for s in closure_selectors(F2)])
    entry = private.lookup_uri(f"{F2.uri}#/$defs/VersionRef")
    raw = entry._body
    assert isinstance(raw, dict)
    raw["x-probe"] = True
    assert entry.body()["x-probe"] is True  # type: ignore[index, call-overload]
    shared = schemas.schema_registry().lookup_uri(f"{F2.uri}#/$defs/VersionRef")
    assert "x-probe" not in shared.body()  # type: ignore[operator]
    assert {d.path for d in CLOSURE_DOCUMENTS} >= {F2.path}
