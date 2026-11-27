"""Agreement with the landed owners that already name these schemas (no second copy diverges),
and the J0 seam the next consumers use."""

from __future__ import annotations

from pathlib import Path

import pytest

from engine import schemas
from engine.codec import refs as fund02_refs
from engine.schemas import C202, F2, SchemaRegistry
from engine.semantics import sem00f
from engine.use_policy import record_schemas, thaw
from tests.support.schemas import CLOSURE

PACKAGE = Path(schemas.__file__).parent


def test_fund04_vendored_f2_definitions_equal_the_registered_bodies(
    closure_only_registry: SchemaRegistry,
) -> None:
    # The frozen view as plain JSON, the form ``problems_against`` compares (ADR-087).
    vendored = thaw(record_schemas.SCHEMAS[record_schemas.F2_URI]["$defs"])
    j0_f2 = [e for e in closure_only_registry if e.document == F2]
    assert {e.fragment.rsplit("/", 1)[1] for e in j0_f2} == set(vendored)
    for entry in j0_f2:
        assert entry.problems_against(vendored[entry.fragment.rsplit("/", 1)[1]]) == []


def test_fund02_typed_ref_schema_uris_that_j0_registers_resolve(
    closure_only_registry: SchemaRegistry,
) -> None:
    uris = {
        cls.SCHEMA_URI
        for cls in vars(fund02_refs).values()
        if isinstance(cls, type) and isinstance(getattr(cls, "SCHEMA_URI", None), str)
    }
    registered = {u for u in uris if u in {e.uri for e in closure_only_registry}}
    assert registered  # e.g. C201 Ref/Digest, C202 ArtifactRef, D201 VersionRef
    for uri in registered:
        assert closure_only_registry.lookup_uri(uri).uri == uri


def test_sem00f_schema_assignments_split_between_j0_and_data00f0(
    closure_only_registry: SchemaRegistry,
) -> None:
    fixture = sem00f.load_fixture(realm=sem00f.REALM)
    targets = {a.schema_source for a in fixture.registry.schema_assignments()}
    unresolved = set()
    for target in targets:
        path, _, selector = target.partition("#")
        assert path == C202.path
        try:
            assert closure_only_registry.lookup_file(path, selector).provenance == CLOSURE
        except schemas.SchemaLookupError:
            unresolved.add(selector)
    # The two artifact schemas J0 does not register are among DATA00F0's own C202 five.
    assert unresolved == {"/$defs/BudgetProfile", "/$defs/OperatorRegistryVersion"}
    assert len(targets) - len(unresolved) == 17


def test_the_registry_is_a_library_that_touches_no_database_or_network() -> None:
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        for forbidden in ("psycopg", "urllib", "http.client", "socket", "requests", "sem00f "):
            assert forbidden not in text, (path.name, forbidden)


def test_qualification_withholds_runtime_claims() -> None:
    for withheld in ("runtime eligibility", "source truth", "current authorization"):
        assert withheld in schemas.REGISTRATION_QUALIFICATION


@pytest.mark.parametrize("name", schemas.__all__)
def test_public_names_exist(name: str) -> None:
    assert hasattr(schemas, name)
