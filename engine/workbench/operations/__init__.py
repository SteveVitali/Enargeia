"""The ARCH-C15 recovery and ARCH-C16 barrier operations over the one current-control controller.

Modules by responsibility:

* ``control_state``: what the handlers read from and ask of the controller (``ControlState``);
* ``database``: ``DatabaseControlState``, that seam over PostgreSQL and ``engine.current_control``;
* ``rehearsals``: the closed ``RecoveryRehearsalDraft`` and the append-only rehearsal book;
* ``projection``: the E201 inspection, state, history and page documents;
* ``owner``: ``OperationsOwner`` (handlers installed on the shared command registry, the reads)
  and ``read_operations``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.operations``. The shipped runtime
connects no owner, so every operations route refuses with a typed 503 (ADR-112).
"""

from .control_state import (
    ControlEvent,
    ControlOutcome,
    ControlState,
    Floor,
    PlanBinding,
    RecoveryCheck,
    ScopeControl,
)
from .database import CONTROL_REQUEST_KIND, DatabaseControlState, LiveRequests
from .owner import COMMANDS, OPERATIONS_PURPOSE, READS, OperationsOwner, read_operations
from .rehearsals import (
    REHEARSAL_KIND,
    RecoveryPlan,
    Rehearsal,
    RehearsalBook,
    decode_recovery_plan,
    decode_rehearsal,
)

__all__ = [
    "COMMANDS",
    "CONTROL_REQUEST_KIND",
    "OPERATIONS_PURPOSE",
    "READS",
    "REHEARSAL_KIND",
    "ControlEvent",
    "ControlOutcome",
    "ControlState",
    "DatabaseControlState",
    "Floor",
    "LiveRequests",
    "OperationsOwner",
    "PlanBinding",
    "RecoveryCheck",
    "RecoveryPlan",
    "Rehearsal",
    "RehearsalBook",
    "ScopeControl",
    "decode_recovery_plan",
    "decode_rehearsal",
    "read_operations",
]
