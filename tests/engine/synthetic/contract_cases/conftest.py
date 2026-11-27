"""Contract-case fixtures: the one schema validator and the report over the loaded journey."""

from __future__ import annotations

import pytest

from engine.schemas import SchemaValidator, schema_validator
from engine.synthetic import contract_cases, review_journey


@pytest.fixture(scope="session")
def composed_validator() -> SchemaValidator:
    return schema_validator()


@pytest.fixture(scope="session")
def case_report(journey_fixture: review_journey.PopulatedFixture) -> contract_cases.CaseReport:
    return contract_cases.check_contract_cases(journey_fixture)
