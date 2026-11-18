"""DATA00F0 — complete schemas for the shared immutable data fixtures, and the C202 adapter.

* ``f0_registry()``: DATA00J0's single in-process registry extended once with DATA00F0's own 66
  selections (D202 37, D201 23, C202 5, C201 1) under their unchanged original URI, version and
  digest: 180 entries with a closed ``$ref`` union. The 110 selections shared with DATA00J0 are
  consumed, never registered again (ADR-017/018, ADR-019).
* ``f0_validator()``: the composed registered-schema validator (JSON Schema 2020-12 standards
  engine, offline, ECMA-262 ``pattern``) over that registry. ``validate(instance, uri, *,
  version=, digest=)`` returns a structural ``ValidationResult`` whose issues carry the failing
  keyword's registered entry and absolute location; ``json_instance(value)`` converts an exact
  FUND02 value (FUND02 parser output) to the plain JSON instance it takes.
* ``run_c202_adapter(fixture)``: the 83 original C202 cases (66 journey artifacts, 7
  ``/x_review_correction_instances``, 10 ``/schema_instance_checks``) from SEM00F's loaded
  fixture through the validator, against their own expected outcomes; each case row is also
  checked against its pinned digest and its pinned member order (``C202_MEMBER_ORDER``).

Consumers (DATA00F1, SEM02A) use this package, not ``engine.data.data00j0`` directly. Static
schema conformance only: no runtime eligibility, source truth, human truth or current
authorization; a durable operator registry stays SEM02A's.
"""

from __future__ import annotations

from . import adapter, assignments, member_order, registry, selections, sources, validator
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
from .registry import (
    QUALIFICATION,
    REGISTRAR,
    composition_problems,
    f0_registry,
    inventory_problems,
)
from .selections import F0_INVENTORY, F0_SELECTIONS, KEY_ORDER_RELAXED, SHARED_SELECTIONS
from .sources import D202, F0_DOCUMENTS
from .validator import (
    InstanceError,
    SchemaValidator,
    SchemaValidatorError,
    ValidationIssue,
    ValidationResult,
    f0_validator,
    json_instance,
)

__all__ = [
    "C202_ASSIGNMENTS",
    "C202_MEMBER_ORDER",
    "D202",
    "F0_DOCUMENTS",
    "F0_INVENTORY",
    "F0_SELECTIONS",
    "GROUPS",
    "KEY_ORDER_RELAXED",
    "QUALIFICATION",
    "REGISTRAR",
    "SHARED_SELECTIONS",
    "AdapterRefusal",
    "AdapterReport",
    "CaseOutcome",
    "FixtureSchemaAssignment",
    "InstanceError",
    "PopulatedFixtureLike",
    "Problem",
    "SchemaValidator",
    "SchemaValidatorError",
    "ValidationIssue",
    "ValidationResult",
    "adapter",
    "assignments",
    "composition_problems",
    "evaluate_case",
    "f0_registry",
    "f0_validator",
    "inventory_problems",
    "json_instance",
    "member_order",
    "registry",
    "require_fixture",
    "run_c202_adapter",
    "selections",
    "sources",
    "validator",
]
