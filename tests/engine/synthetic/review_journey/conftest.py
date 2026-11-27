"""Review-journey fixtures: the pinned adopted C202 source, fresh journey copies, the original
recipe as a differential oracle, and the decoded planning packet (the loaded journey is the
shared ``journey_fixture``; the packet decoders are in ``support``).

The recipe text is executed from the SHA-256-pinned source bytes (test-only oracle, never
library code): the library must agree with it on the positive fixture and on every mutation it
rejects. Nothing here edits, normalizes or re-hashes the adopted fixture.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import pytest

from engine.synthetic import review_journey
from engine.synthetic.review_journey import source
from tests.engine.synthetic.support import JOURNEY_PACKET, decode_packet_objects, decode_packet_rows


@pytest.fixture(scope="session")
def journey_source_bytes() -> bytes:
    return source.read_source(review_journey.C202_SOURCE)


@pytest.fixture(scope="session")
def journey_document(journey_source_bytes: bytes) -> Any:
    return json.loads(journey_source_bytes)


@pytest.fixture
def journey_copy(journey_document: Any) -> Any:
    """A fresh, mutable deep copy of /x_review_journey for one test."""
    return copy.deepcopy(journey_document["x_review_journey"])


@pytest.fixture(scope="session")
def journey_recipe(journey_document: Any) -> Callable[[Any], dict[str, Any]]:
    """The adopted recipe's ``validate_journey`` exactly as written in the pinned source."""
    namespace: dict[str, Any] = {}
    exec(journey_document["x_journey_consistency_recipe"]["function_source"], namespace)
    return namespace["validate_journey"]  # type: ignore[no-any-return]


@pytest.fixture(scope="session")
def journey_packet_root() -> Any:
    """contract.factored.json decoded by its declared field-table/$pack rule."""
    data = json.loads((JOURNEY_PACKET / "contract.factored.json").read_bytes())
    document = data["document"]
    roots = decode_packet_rows(document["roots"], data["record_layouts"], document["nodes"])
    assert len(roots) == 1
    return roots[0]


@pytest.fixture(scope="session")
def journey_interface_audit() -> Any:
    """interface-contracts.json decoded by its declared $packet_value/$packet_object rule."""
    data = json.loads((JOURNEY_PACKET / "interface-contracts.json").read_bytes())
    return decode_packet_objects(data["roots"][0], data["dictionary"])
