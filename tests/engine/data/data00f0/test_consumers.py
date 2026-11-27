"""The DATA00F0 interface for DATA00F1/SEM02A: a library over the single registry, no second
loader/codec/registry, no database, network or SEM00F import."""

from __future__ import annotations

from pathlib import Path

import pytest

from engine.data import data00f0
from engine.schemas import VALIDATION_QUALIFICATION, schema_registry, schema_validator

PACKAGE = Path(data00f0.__file__).parent


def test_the_package_reads_no_fixture_database_or_network() -> None:
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        for forbidden in (
            "semantics.sem00f",
            "import sem00f",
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


@pytest.mark.parametrize("name", data00f0.__all__)
def test_public_names_exist(name: str) -> None:
    assert hasattr(data00f0, name)
