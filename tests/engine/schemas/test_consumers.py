"""Agreement with the landed owners that already name these schemas (no second copy diverges),
and the J0 seam the next consumers use."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from engine import schemas
from engine.codec import refs as fund02_refs
from engine.schemas import C202, F2, SchemaRegistry
from engine.synthetic import REALM, review_journey
from engine.use_policy import record_schemas, thaw
from tests.support.imports import reaching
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
    fixture = review_journey.load_journey(realm=REALM)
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
        for forbidden in ("psycopg", "urllib", "http.client", "socket", "requests"):
            assert forbidden not in text, (path.name, forbidden)


# The synthetic-fixture realm, named by the review journey's own package (a module object), so a
# rename cannot turn this guard into one that matches nothing.
SYNTHETIC = review_journey.__name__.rpartition(".")[0]


def _schemas_modules() -> list[tuple[str, bool, str]]:
    """(dotted name, is a package, text) of every module of ``engine/schemas``, recursively."""
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        relative = path.relative_to(PACKAGE).with_suffix("").parts
        is_package = relative[-1] == "__init__"
        parts = relative[:-1] if is_package else relative
        found.append((".".join((schemas.__name__, *parts)), is_package, path.read_text()))
    return found


def test_no_schemas_module_imports_the_synthetic_fixture_realm() -> None:
    """The registry and validator never import a fixture: no module of the package (walked
    recursively) has an import that can load ``engine.synthetic`` or anything inside it."""
    modules = _schemas_modules()
    assert {f"{schemas.__name__}.registry", f"{schemas.__name__}.validator"} <= {
        name for name, _, _ in modules
    }
    for name, is_package, text in modules:
        assert reaching(text, SYNTHETIC, module=name, is_package=is_package) == [], name


@pytest.mark.parametrize(
    "seeded",
    [
        pytest.param(f"from {review_journey.__name__} import load_journey\n", id="journey"),
        pytest.param("from engine.synthetic import REALM\n", id="package-root"),
        pytest.param("from ..synthetic import contract_cases\n", id="relative"),
        pytest.param(f'__import__("{review_journey.__name__}.records")\n', id="dynamic-submodule"),
    ],
)
def test_a_seeded_synthetic_import_in_a_schemas_submodule_is_reported(seeded: str) -> None:
    """Removal-sensitive control: a seeded import of the realm in a schemas module is found."""
    assert reaching(seeded, SYNTHETIC, module=f"{schemas.__name__}.registry")


def test_the_realm_target_is_a_real_package() -> None:
    """A vacuous target (a name no package has) fails here."""
    assert importlib.import_module(SYNTHETIC).__name__ == "engine.synthetic"
    assert review_journey.__name__.startswith(f"{SYNTHETIC}.")


def test_qualification_withholds_runtime_claims() -> None:
    for withheld in ("runtime eligibility", "source truth", "current authorization"):
        assert withheld in schemas.REGISTRATION_QUALIFICATION


@pytest.mark.parametrize("name", schemas.__all__)
def test_public_names_exist(name: str) -> None:
    assert hasattr(schemas, name)
