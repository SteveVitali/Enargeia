"""The C202 example cases checked against their registered schemas.

``check_contract_cases(journey)`` runs the 83 original C202 cases (66 journey artifacts, 7
``/x_review_correction_instances``, 10 ``/schema_instance_checks``) from the loaded review journey
(``engine.synthetic.review_journey.load_journey``, passed in by the caller) through
``engine.schemas.schema_validator()``, against their own expected outcomes; each case row is also
checked against its pinned digest (``CASE_ASSIGNMENTS``) and its pinned member order
(``CASE_MEMBER_ORDER``). See ``conformance`` for every check and the invariant it keeps.

Static schema conformance only: no runtime eligibility, source truth, human truth or current
authorization.
"""

from __future__ import annotations

from .assignments import CASE_ASSIGNMENTS, GROUPS, FixtureSchemaAssignment
from .conformance import (
    CaseOutcome,
    CaseProblem,
    CaseRefusal,
    CaseReport,
    PopulatedFixtureLike,
    check_contract_cases,
    evaluate_case,
    require_fixture,
)
from .member_order import CASE_MEMBER_ORDER

__all__ = [
    "CASE_ASSIGNMENTS",
    "CASE_MEMBER_ORDER",
    "GROUPS",
    "CaseOutcome",
    "CaseProblem",
    "CaseRefusal",
    "CaseReport",
    "FixtureSchemaAssignment",
    "PopulatedFixtureLike",
    "check_contract_cases",
    "evaluate_case",
    "require_fixture",
]
