"""The shared current semantic eligibility check (SEM04E): one pure judgement, inside the
caller's transaction, of whether a C202 ``ActivationBinding`` and every record it pins hold now.

* ``check``: ``SemanticEligibility`` (``require_activatable``, ``require_current``, ``confirm``);
* ``records``, ``ports``: the refusal, what owners answer with, and the owners as ports;
* ``owners``: ``LandedOwners`` over the landed program, proposal, configuration and evaluation
  registries;
* ``controls``: the locked read of a scope's current control;
* ``assertions``: ``AssertionEligibility``, the canonical content handler of assertion effects.

It adds no operation, stored record, token or cached approval, and it decides nothing an owner
decides. The activation, promotion and replay stores, the authority and reviewer standing, the
current control generation and the native evidence have no landed owner: nothing is connected in
the shipped runtime (``UNCONNECTED``), so nothing is eligible there. Library only, Django-free
and checkout-only (it validates through ``engine.schemas``); no grant. See ADR-265, amended by
ADR-266 and ADR-267.
"""

from .assertions import (
    AssertionEligibility,
    AssertionEvidence,
    PredicateOwners,
    PredicateSignatures,
)
from .check import Act, Eligible, SemanticEligibility, current_transaction, require_scope
from .controls import ObservedControl, StoredControls
from .owners import LandedOwners
from .ports import (
    UNCONNECTED,
    ActivationStores,
    ChainOwners,
    ControlGenerations,
    Standing,
)
from .records import (
    ActiveHead,
    CompiledHeld,
    ControlState,
    DecidedSubject,
    EligibilityRefusal,
    EvaluationHeld,
    Held,
    JoinHeld,
    PolicyHeld,
    Replaced,
)

__all__ = [
    "UNCONNECTED",
    "Act",
    "ActivationStores",
    "ActiveHead",
    "AssertionEligibility",
    "AssertionEvidence",
    "ChainOwners",
    "CompiledHeld",
    "ControlGenerations",
    "ControlState",
    "DecidedSubject",
    "EligibilityRefusal",
    "Eligible",
    "EvaluationHeld",
    "Held",
    "JoinHeld",
    "LandedOwners",
    "ObservedControl",
    "PolicyHeld",
    "PredicateOwners",
    "PredicateSignatures",
    "Replaced",
    "SemanticEligibility",
    "Standing",
    "StoredControls",
    "current_transaction",
    "require_scope",
]
