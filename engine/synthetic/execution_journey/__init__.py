"""The pinned D203 execution journey, as its fixture factories share it.

Three producers take disjoint members of one committed document
(``docs/design/engine-phase2/D203-execution-journey.json``): ``engine.synthetic.
native_starting_state`` the native members, ``engine.synthetic.semantic_artifacts`` the semantic
bodies and imports, and the execution oracle adapter the rest. What does not depend on the
members lives here once:

* ``source``: the pinned bytes, hashed before any parse, and their two parsed views;
* ``problems``: the problem record, how named checks run (a body one cannot read is a problem),
  the pinned source conflicts split from the problems, and the strict UTC instant;
* ``workload_files``: the committed files a body's workload binding names, by their SHA-256;
* ``slices``: the exact selection of a producer's members, their bounds, their validation through
  the one schema validator, and ``JourneySlice``, the sealed build whose ``passed`` is derived.

It selects no member, pins no body and judges no relation: each factory does. Checkout-only
(ADR-275).
"""

from __future__ import annotations

from .problems import (
    UNEVALUABLE,
    Checker,
    JourneyProblem,
    guarded,
    run_checks,
    split_conflicts,
    utc_instant,
)
from .slices import (
    MAX_MEMBER_DEPTH,
    MAX_MEMBER_VALUES,
    JourneySlice,
    SchemaOutcome,
    inventory_problems,
    seal_slice,
    select_members,
    validate_body,
)
from .source import (
    D203_JOURNEY_PATH,
    D203_JOURNEY_SHA256,
    SHARED_SELECTORS,
    JourneySourceError,
    JourneyViews,
    load_journey_views,
    read_journey_bytes,
)
from .workload_files import (
    MAX_WORKLOAD_BYTES,
    Reader,
    checkout_reader,
    read_checkout_file,
    workload_file_problems,
)

__all__ = [
    "D203_JOURNEY_PATH",
    "D203_JOURNEY_SHA256",
    "MAX_MEMBER_DEPTH",
    "MAX_MEMBER_VALUES",
    "MAX_WORKLOAD_BYTES",
    "SHARED_SELECTORS",
    "UNEVALUABLE",
    "Checker",
    "JourneyProblem",
    "JourneySlice",
    "JourneySourceError",
    "JourneyViews",
    "Reader",
    "SchemaOutcome",
    "checkout_reader",
    "guarded",
    "inventory_problems",
    "load_journey_views",
    "read_checkout_file",
    "read_journey_bytes",
    "run_checks",
    "seal_slice",
    "select_members",
    "split_conflicts",
    "utc_instant",
    "validate_body",
    "workload_file_problems",
]
