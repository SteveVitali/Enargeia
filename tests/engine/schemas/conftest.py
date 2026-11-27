"""Schema fixtures: the pinned original bytes, the one registry and validator, the registry of
the DATA00J0 slice alone, the decoded planning companions and the review journey. Fixtures only;
the decoders and builders are in ``tests/engine/schemas/support.py``."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from typing import Any

import pytest

from engine.schemas import SchemaRegistry, SchemaValidator, schema_registry, schema_validator
from engine.synthetic import REALM, review_journey
from tests.engine.schemas.support import (
    CLOSURE_COMPANION,
    SHARED_FIXTURES_COMPANION,
    decode_closure_companion,
    decode_shared_fixtures_companion,
)
from tests.support.paths import REPO_ROOT
from tests.support.schemas import CLOSURE_DOCUMENTS, closure_registry


@pytest.fixture(scope="session")
def closure_companion() -> dict[str, Any]:
    """The DATA00J0 companion, decoded by its own rule."""
    return decode_closure_companion(CLOSURE_COMPANION)


@pytest.fixture(scope="session")
def shared_fixtures_companion_by_closure_decoder() -> dict[str, Any]:
    """The DATA00F0 companion, decoded by the DATA00J0 decoder."""
    return decode_closure_companion(SHARED_FIXTURES_COMPANION)


@pytest.fixture(scope="session")
def shared_fixtures_companion() -> dict[str, Any]:
    """The DATA00F0 companion decoded by its own decoder."""
    return decode_shared_fixtures_companion()[0]


@pytest.fixture(scope="session")
def composed_registry() -> SchemaRegistry:
    """The one registry (all 180 entries)."""
    return schema_registry()


@pytest.fixture(scope="session")
def closure_only_registry() -> SchemaRegistry:
    """A registry of the DATA00J0 slice alone (114 entries), separate from the one registry."""
    return closure_registry()


@pytest.fixture(scope="session")
def composed_validator() -> SchemaValidator:
    """The one validator, over the one registry."""
    return schema_validator()


@pytest.fixture(scope="session")
def journey_fixture() -> review_journey.PopulatedFixture:
    """The populated C202 review journey of the synthetic realm."""
    return review_journey.load_journey(realm=REALM)


@pytest.fixture(scope="session")
def closure_originals() -> dict[str, bytes]:
    """The committed bytes of the four DATA00J0 documents, by repository path."""
    return {d.path: (REPO_ROOT / d.path).read_bytes() for d in CLOSURE_DOCUMENTS}


@pytest.fixture
def lowered_int_digit_limit() -> Iterator[int]:
    """The interpreter's integer-string limit lowered to 1000 digits for one test, then restored
    (the limit is process-wide)."""
    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(1000)
    try:
        yield 1000
    finally:
        sys.set_int_max_str_digits(previous)
