"""The loaded review journey, shared by the review-journey, contract-case and corpus tests."""

from __future__ import annotations

import pytest

from engine.synthetic import REALM, review_journey


@pytest.fixture(scope="session")
def journey_fixture() -> review_journey.PopulatedFixture:
    return review_journey.load_journey(realm=REALM)
