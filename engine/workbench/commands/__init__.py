"""The shared HTTP command protocol: admission, idempotency, outcome recovery and closed dispatch.

One path for every mutating engine operation and its two read-only companions (E201 §3), used
identically by the browser workbench and engineering API clients:

* ``wire``: the closed request shapes (``CommandTarget``, ``LookupInput``, ``CommandContext``) read
  from original bytes by the sole codec, and ``CommandRefusal``, the one error (a closed Problem);
* ``fingerprint``: the ``http-command/1`` request fingerprint and the operation schema digest;
* ``admission``: the short-lived opaque admission ETag (``If-Match``) and its book;
* ``ledger``: the idempotency namespace ledger (identity before effect; closed lookup);
* ``status``: the durable ``Operation`` receipt and its presentation state;
* ``dispatcher``: the closed operation and authoring-kind registry and trusted phase selection;
* ``provider``: the owners' current-state interface and the process-local command state;
* ``service`` and ``submission``: the shared handlers.

Django-free: the view adapter is ``engine.workbench.views.commands``. Until the current-control,
budget-root and job/effect owners connect a provider, every command refuses with a typed 503;
no handler other than the five owned here is installed, and none writes a database table.
"""

from .admission import ADMISSION_LIFETIME, Admission, AdmissionBinding, AdmissionBook
from .dispatcher import (
    AuthoredKinds,
    AuthoredReader,
    CommandHandler,
    CommandRegistry,
    Invocation,
    KindOwner,
    OwnerResult,
    ReadInvocation,
    StoredKinds,
    StoredSubject,
    proof_phases,
)
from .fingerprint import command_fingerprint, command_preimage, schema_digest
from .ledger import CommandLedger, Entry, Namespace, Tombstone
from .provider import (
    Absence,
    BudgetRootState,
    CommandProvider,
    CommandState,
    ResultVisibility,
    TargetHead,
)
from .service import CommandService, LookupOutcome
from .status import G4_PRESENTATION, OPERATION_STATES, Operation, Progress, presentation_state
from .submission import require_budget_root, require_owner_result, submit
from .wire import (
    CommandContext,
    CommandRefusal,
    CommandTarget,
    ControlInput,
    FieldError,
    FieldReader,
    Guard,
    LookupInput,
    PathParameter,
    Ref,
    ReviewInput,
    Scope,
    decode_apply_input,
    decode_context,
    decode_control_input,
    decode_graph_input,
    decode_lookup,
    decode_review_input,
    decode_target,
    read_body,
)

__all__ = [
    "ADMISSION_LIFETIME",
    "G4_PRESENTATION",
    "OPERATION_STATES",
    "Absence",
    "Admission",
    "AdmissionBinding",
    "AdmissionBook",
    "AuthoredKinds",
    "AuthoredReader",
    "BudgetRootState",
    "CommandContext",
    "CommandHandler",
    "CommandLedger",
    "CommandProvider",
    "CommandRefusal",
    "CommandRegistry",
    "CommandService",
    "CommandState",
    "CommandTarget",
    "ControlInput",
    "Entry",
    "FieldError",
    "FieldReader",
    "Guard",
    "Invocation",
    "KindOwner",
    "LookupInput",
    "LookupOutcome",
    "Namespace",
    "Operation",
    "OwnerResult",
    "PathParameter",
    "Progress",
    "ReadInvocation",
    "Ref",
    "ResultVisibility",
    "ReviewInput",
    "Scope",
    "StoredKinds",
    "StoredSubject",
    "TargetHead",
    "Tombstone",
    "command_fingerprint",
    "command_preimage",
    "decode_apply_input",
    "decode_context",
    "decode_control_input",
    "decode_graph_input",
    "decode_lookup",
    "decode_review_input",
    "decode_target",
    "presentation_state",
    "proof_phases",
    "read_body",
    "require_budget_root",
    "require_owner_result",
    "schema_digest",
    "submit",
]
