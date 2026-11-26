"""FUND02 fixtures: the pinned accepted D201/C201/C202 design sources the codec is checked against.

Every oracle here is read from the exact accepted source file (SHA-256 pinned), never copied or
edited in the tests. ``d201_fixtures`` is parsed with engine-cjson/1 itself (exact numbers);
``d201_fixtures_stdlib`` is the stdlib ``json`` view the declared fixture codec hashes.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from engine.foundation.fund02 import conformance
from engine.foundation.fund02.cjson import Json
from tests.support.paths import ENGINE_PHASE2_DESIGN, REPO_ROOT

DESIGN = ENGINE_PHASE2_DESIGN
C201_CONTRACTS_SHA256 = "c5579c0f53999666e7b9c273d8069a3a77f95d54ce975646817a22e93c1cca57"
C202_CONTRACTS_SHA256 = "b6b6855f8fa77ab0a749b6a83e480680a294fe337c96be763352dbbc6aa89786"


def _pinned_bytes(path: Path, sha256: str) -> bytes:
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path} changed"
    return data


@pytest.fixture(scope="session")
def d201_contracts() -> Json:
    data = (REPO_ROOT / conformance.D201_CONTRACTS_PATH).read_bytes()
    return conformance.load_source(data, conformance.D201_CONTRACTS_SHA256, "D201-contracts")


@pytest.fixture(scope="session")
def d201_contracts_stdlib() -> Any:
    path = REPO_ROOT / conformance.D201_CONTRACTS_PATH
    return json.loads(_pinned_bytes(path, conformance.D201_CONTRACTS_SHA256))


@pytest.fixture(scope="session")
def d201_fixtures() -> Json:
    data = (REPO_ROOT / conformance.D201_FIXTURES_PATH).read_bytes()
    return conformance.load_source(data, conformance.D201_FIXTURES_SHA256, "D201-fixtures")


@pytest.fixture(scope="session")
def d201_fixtures_stdlib() -> Any:
    path = REPO_ROOT / conformance.D201_FIXTURES_PATH
    return json.loads(_pinned_bytes(path, conformance.D201_FIXTURES_SHA256))


@pytest.fixture(scope="session")
def c201_contracts() -> Any:
    return json.loads(_pinned_bytes(DESIGN / "C201-contracts.json", C201_CONTRACTS_SHA256))


@pytest.fixture(scope="session")
def c202_contracts() -> Any:
    return json.loads(_pinned_bytes(DESIGN / "C202-contracts.json", C202_CONTRACTS_SHA256))


@pytest.fixture(scope="session")
def examples(d201_fixtures: Any) -> dict[str, Any]:
    """``schema_examples`` instances by id (engine-cjson parsed)."""
    return {case["id"]: case["instance"] for case in d201_fixtures["schema_examples"]}


@pytest.fixture(scope="session")
def vectors(d201_fixtures: Any) -> dict[str, Any]:
    """``digest_vectors`` by id (engine-cjson parsed)."""
    return {case["id"]: case for case in d201_fixtures["digest_vectors"]}
