"""The pinned C202 contract cases as test inputs, shared by the schema and the synthetic tests.

``case_assignment`` is the pinned ``CASE_ASSIGNMENTS`` original of a case selector and
``case_row`` a deep copy of that case's committed row in the loaded journey's fixture view, so a
test can change it without touching the journey. Conventions rule 23.
"""

from __future__ import annotations

import copy
from typing import Any

from engine.codec import resolve_pointer
from engine.synthetic import review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, FixtureSchemaAssignment


def case_assignment(case: str) -> FixtureSchemaAssignment:
    """The pinned assignment of a C202 case."""
    return next(a for a in CASE_ASSIGNMENTS if a.case_selector == case)


def case_row(journey_fixture: review_journey.PopulatedFixture, case: str) -> dict[str, Any]:
    """A deep copy of the committed row of ``case`` (the journey's fixture view)."""
    row = copy.deepcopy(resolve_pointer(journey_fixture.parsed.fixture_view, case))
    assert isinstance(row, dict)
    return row
