"""The D203 native starting state: the execution journey's native members, selected exactly and
checked, for the journey's execution oracle adapter.

* ``build_native_starting_state()``: the twelve owned members of the SHA-256-pinned
  ``D203-execution-journey.json`` (``OWNED_SELECTORS``: the shared evidence class and codec, the
  source document and registry, native observations, the accepted batch, native handles and
  subject bindings, the parent packet, the consumer receipt, the policy authority and the
  locators), each checked against its registered schema through exactly ``schema_validator()``,
  through its existing native-admission owner (``engine.native_handles`` for handles and bindings,
  ``engine.semantic_intake`` for the packet) and by the journey's own digest, reference, join,
  clock and policy relations; ``NativeStartingState.passed`` holds only for the sealed build,
  which carries the intake owner's pinned refusals of the journey's packet (``SOURCE_CONFLICTS``:
  a source/packet conflict for the operator; the receipt's ``accepted`` is not vouched for);
* ``selection_problems``: the same checks over a caller's selection (what a changed body, ref,
  grain, clock or join is held to);
* ``NativeStartingState.oracle_problems``: the exact original member as the oracle.

The other journey members belong to the semantic fixture factory and the execution oracle adapter
(``OTHER_PRODUCER_SELECTORS``); nothing here reads, copies or replaces them, and the adapter runs
the original cases through the original handlers. Static fixture conformance only: no source
acquisition, registration, acceptance, admission, current authorization or truth (ADR-209). A
checkout-only capability (the journey is read through ``engine.checkout``).
"""

from __future__ import annotations

from engine.synthetic.execution_journey import (
    D203_JOURNEY_PATH,
    D203_JOURNEY_SHA256,
    MAX_MEMBER_DEPTH,
    MAX_MEMBER_VALUES,
    MAX_WORKLOAD_BYTES,
    SHARED_SELECTORS,
    SchemaOutcome,
    read_checkout_file,
)

from .assignments import (
    OTHER_PRODUCER_OBSERVATIONS,
    SCHEMA_ASSIGNMENTS,
    SOURCE_CONFLICTS,
    UNASSIGNED,
    UNRESOLVED_IN_SOURCE,
    SchemaAssignment,
)
from .checks import CHECKS
from .factory import (
    STARTING_STATE_QUALIFICATION,
    NativeStartingState,
    build_native_starting_state,
    selection_problems,
)
from .problems import StartingStateProblem
from .source import OTHER_PRODUCER_SELECTORS, OWNED_SELECTORS, StartingStateSourceError

__all__ = [
    "CHECKS",
    "D203_JOURNEY_PATH",
    "D203_JOURNEY_SHA256",
    "MAX_MEMBER_DEPTH",
    "MAX_MEMBER_VALUES",
    "MAX_WORKLOAD_BYTES",
    "OTHER_PRODUCER_OBSERVATIONS",
    "OTHER_PRODUCER_SELECTORS",
    "OWNED_SELECTORS",
    "SCHEMA_ASSIGNMENTS",
    "SHARED_SELECTORS",
    "SOURCE_CONFLICTS",
    "STARTING_STATE_QUALIFICATION",
    "UNASSIGNED",
    "UNRESOLVED_IN_SOURCE",
    "NativeStartingState",
    "SchemaAssignment",
    "SchemaOutcome",
    "StartingStateProblem",
    "StartingStateSourceError",
    "build_native_starting_state",
    "read_checkout_file",
    "selection_problems",
]
