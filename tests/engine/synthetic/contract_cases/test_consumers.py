"""The contract-case interface for the corpus and later consumers: a library over the single
registry, no second loader/codec/registry, no database or network, and no import of the review
journey (the caller passes the loaded journey in)."""

from __future__ import annotations

from pathlib import Path

import pytest

from engine.schemas import VALIDATION_QUALIFICATION, schema_registry, schema_validator
from engine.synthetic import contract_cases, review_journey
from tests.support.imports import reaching

PACKAGE = Path(contract_cases.__file__).parent
JOURNEY = review_journey.__name__


def _package_modules() -> list[tuple[str, bool, str]]:
    """(dotted name, is a package, text) of every module of the package, recursively."""
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        relative = path.relative_to(PACKAGE).with_suffix("").parts
        is_package = relative[-1] == "__init__"
        parts = relative[:-1] if is_package else relative
        found.append((".".join((contract_cases.__name__, *parts)), is_package, path.read_text()))
    return found


def test_the_package_never_imports_the_review_journey() -> None:
    """No second loader: the loaded journey is passed in, never imported (any import form that
    can load ``review_journey.__name__``, in every module of the package)."""
    modules = _package_modules()
    assert {name for name, _, _ in modules} >= {
        contract_cases.__name__,
        f"{contract_cases.__name__}.conformance",
    }
    for name, is_package, text in modules:
        assert reaching(text, JOURNEY, module=name, is_package=is_package) == [], name


@pytest.mark.parametrize(
    "seeded",
    [
        pytest.param(f"from {JOURNEY} import load_journey\n", id="from-module"),
        pytest.param("from .. import review_journey\n", id="relative-package"),
        pytest.param(f"import {JOURNEY}.source as s\n", id="submodule"),
    ],
)
def test_a_seeded_journey_import_in_the_package_is_reported(seeded: str) -> None:
    """Removal-sensitive control for the guard above; its target is the package's own name."""
    assert reaching(seeded, JOURNEY, module=f"{contract_cases.__name__}.conformance")
    assert JOURNEY.rpartition(".")[0] == contract_cases.__name__.rpartition(".")[0]


def test_the_package_reads_no_fixture_database_or_network() -> None:
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        for forbidden in (
            "psycopg",
            "urllib",
            "http.client",
            "socket",
            "requests",
            "open(",
            "read_bytes",
            "json.loads",
            "cjson.parse",
        ):
            assert forbidden not in text, (path.name, forbidden)


def test_one_registry_and_one_validator_are_shared() -> None:
    assert schema_registry() is schema_registry()
    assert schema_validator() is schema_validator()
    assert schema_validator().registry is schema_registry()


def test_qualification_withholds_runtime_claims() -> None:
    for withheld in ("runtime eligibility", "source truth", "current authorization"):
        assert withheld in VALIDATION_QUALIFICATION


@pytest.mark.parametrize("name", contract_cases.__all__)
def test_public_names_exist(name: str) -> None:
    assert hasattr(contract_cases, name)
