"""A nested schema root is identified exactly: only the declared F2 ``/design_schema`` root is
accepted, a relabelled or undeclared nested root document is refused, and a file ``$ref`` into
the nested-root document is refused in both readings while its URI still resolves.

See ADR-022 and E1-07-001, E1-07-003.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from engine.schemas import (
    C201,
    C202,
    F2,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    register,
)
from engine.schemas.documents import NESTED_ROOT_URIS
from tests.engine.schemas.support import (
    closure_selectors,
)
from tests.support.paths import REPO_ROOT

# Exact nested-root identity (E1-07-001).


@pytest.mark.parametrize("uri", ["urn:enargeia:schema:F6:1.0.0", "urn:attacker:anything:1.0.0"])
def test_a_relabelled_nested_root_document_is_refused_by_identity(uri: str) -> None:
    """A nested-root document under another URI is refused by identity, at registration and at
    extension."""
    relabelled = dataclasses.replace(F2, uri=uri)
    with pytest.raises(SchemaRegistrationError) as info:
        register("X", [Selection(relabelled, s) for s in closure_selectors(F2)])
    assert info.value.code == "document-identity"
    assert any("is not the declared urn:enargeia:schema:F2:1.0.0" in p for p in info.value.problems)
    base = register("C201-ONLY", [Selection(C201, s) for s in closure_selectors(C201)])
    with pytest.raises(SchemaRegistrationError) as info:
        base.extend("X", [Selection(relabelled, s) for s in closure_selectors(F2)])
    assert info.value.code == "document-identity"


def test_an_undeclared_nested_root_document_is_refused() -> None:
    f6 = dataclasses.replace(
        F2, path="docs/design/F6_artifacts/P01_contract.json", uri="urn:enargeia:schema:F6:1.0.0"
    )
    with pytest.raises(SchemaRegistrationError) as info:
        register("X", [Selection(f6, "/design_schema/$defs/VersionRef")])
    assert info.value.code == "document-identity"
    assert any("undeclared nested schema root" in p for p in info.value.problems)


def test_the_declared_nested_root_table_is_exactly_f2() -> None:
    assert dict(NESTED_ROOT_URIS) == {(F2.path, "/design_schema"): "urn:enargeia:schema:F2:1.0.0"}
    assert len(register("F2-ONLY", [Selection(F2, s) for s in closure_selectors(F2)])) == 6


# No file $ref into a nested-root document (E1-07-003).


F2_FILE_REF = "../F2_artifacts/P01_contract.json"


@pytest.mark.parametrize(
    "fragment", ["/design_schema/$defs/VersionRef", "/$defs/VersionRef", "", "/design_schema"]
)
def test_a_file_ref_into_the_nested_root_document_is_refused_in_both_readings(
    closure_only_registry: SchemaRegistry, fragment: str
) -> None:
    descriptor = closure_only_registry.lookup_file(C202.path, "/$defs/ArtifactDescriptor")
    with pytest.raises(SchemaLookupError, match=r"nested-root document .* ambiguous"):
        closure_only_registry.resolve_ref(descriptor, f"{F2_FILE_REF}#{fragment}")


def test_f2_is_still_reached_by_its_uri_and_same_document_refs_keep_resolving(
    closure_only_registry: SchemaRegistry,
) -> None:
    descriptor = closure_only_registry.lookup_file(C202.path, "/$defs/ArtifactDescriptor")
    resolved = closure_only_registry.resolve_ref(descriptor, f"{F2.uri}#/$defs/VersionRef")
    assert resolved.entry.uri == f"{F2.uri}#/$defs/VersionRef" and resolved.pointer == ""
    f2_entry = closure_only_registry.lookup_uri(f"{F2.uri}#/$defs/PolicyBinding")
    for at, ref in f2_entry.refs():
        if ref.startswith("#"):
            assert closure_only_registry.resolve_ref(f2_entry, ref).entry.document == F2, at
    c201_ref = closure_only_registry.resolve_ref(descriptor, "C201-contracts.json#/$defs/Digest")
    assert c201_ref.entry.document == C201


def test_no_registered_body_uses_a_file_ref_into_a_nested_root_document() -> None:
    from engine.schemas import schema_registry

    union = schema_registry()  # the closed 180-entry union builds under the repaired closure
    nested_paths = {path for path, _root in NESTED_ROOT_URIS}
    for entry in union:
        for at, ref in entry.refs():
            file_part = ref.partition("#")[0]
            if file_part and ":" not in file_part.split("/", 1)[0]:
                joined = Path(entry.path).parent.joinpath(file_part).resolve()
                target = joined.relative_to(REPO_ROOT.resolve()).as_posix()
                assert target not in nested_paths, (entry.uri, at, ref)
    assert union.closure_problems() == []
