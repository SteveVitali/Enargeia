"""DATA00F0 — the C202 case harness (moving to ``engine.synthetic``).

``run_c202_adapter(fixture)``: the 83 original C202 cases (66 journey artifacts, 7
``/x_review_correction_instances``, 10 ``/schema_instance_checks``) from SEM00F's loaded fixture
through ``engine.schemas.schema_validator()``, against their own expected outcomes; each case row
is also checked against its pinned digest and its pinned member order (``C202_MEMBER_ORDER``).

The schema registry and validator this harness uses are ``engine.schemas``; consumers import
them from there. Static schema conformance only: no runtime eligibility, source truth, human
truth or current authorization.
"""

from __future__ import annotations

from . import adapter, assignments, member_order
from .adapter import (
    AdapterRefusal,
    AdapterReport,
    CaseOutcome,
    PopulatedFixtureLike,
    Problem,
    evaluate_case,
    require_fixture,
    run_c202_adapter,
)
from .assignments import C202_ASSIGNMENTS, GROUPS, FixtureSchemaAssignment
from .member_order import C202_MEMBER_ORDER

__all__ = [
    "C202_ASSIGNMENTS",
    "C202_MEMBER_ORDER",
    "GROUPS",
    "AdapterRefusal",
    "AdapterReport",
    "CaseOutcome",
    "FixtureSchemaAssignment",
    "PopulatedFixtureLike",
    "Problem",
    "adapter",
    "assignments",
    "evaluate_case",
    "member_order",
    "require_fixture",
    "run_c202_adapter",
]
