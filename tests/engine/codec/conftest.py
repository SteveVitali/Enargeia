"""The codec's fixtures: the pinned accepted D201/C201/C202 design sources it is checked against.

Every oracle here is read from the exact accepted source file (SHA-256 pinned), never copied or
edited in the tests. ``d201_fixtures`` is parsed with engine-cjson/1 itself (exact numbers);
``d201_fixtures_stdlib`` is the stdlib ``json`` view the declared fixture codec hashes.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.codec import conformance, load_pinned_json
from engine.codec.canonical_json import Json
from tests.engine.codec.support import C201_CONTRACTS_SHA256, C202_CONTRACTS_SHA256, pinned_bytes
from tests.support.paths import ENGINE_PHASE2_DESIGN, REPO_ROOT


@pytest.fixture(scope="session")
def d201_contracts() -> Json:
    data = (REPO_ROOT / conformance.D201_CONTRACTS_PATH).read_bytes()
    return load_pinned_json(data, conformance.D201_CONTRACTS_SHA256, "D201-contracts")


@pytest.fixture(scope="session")
def d201_contracts_stdlib() -> Any:
    path = REPO_ROOT / conformance.D201_CONTRACTS_PATH
    return json.loads(pinned_bytes(path, conformance.D201_CONTRACTS_SHA256))


@pytest.fixture(scope="session")
def d201_fixtures() -> Json:
    data = (REPO_ROOT / conformance.D201_FIXTURES_PATH).read_bytes()
    return load_pinned_json(data, conformance.D201_FIXTURES_SHA256, "D201-fixtures")


@pytest.fixture(scope="session")
def d201_fixtures_stdlib() -> Any:
    path = REPO_ROOT / conformance.D201_FIXTURES_PATH
    return json.loads(pinned_bytes(path, conformance.D201_FIXTURES_SHA256))


@pytest.fixture(scope="session")
def c201_contracts() -> Any:
    return json.loads(
        pinned_bytes(ENGINE_PHASE2_DESIGN / "C201-contracts.json", C201_CONTRACTS_SHA256)
    )


@pytest.fixture(scope="session")
def c202_contracts() -> Any:
    return json.loads(
        pinned_bytes(ENGINE_PHASE2_DESIGN / "C202-contracts.json", C202_CONTRACTS_SHA256)
    )


@pytest.fixture(scope="session")
def examples(d201_fixtures: Any) -> dict[str, Any]:
    """``schema_examples`` instances by id (engine-cjson parsed)."""
    return {case["id"]: case["instance"] for case in d201_fixtures["schema_examples"]}


@pytest.fixture(scope="session")
def vectors(d201_fixtures: Any) -> dict[str, Any]:
    """``digest_vectors`` by id (engine-cjson parsed)."""
    return {case["id"]: case for case in d201_fixtures["digest_vectors"]}
