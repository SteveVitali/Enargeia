"""FUND04 — exact intended-use authority and policy evaluation (REQ-POL-0001/0003/0004/0009).

The sole F1 UseEvaluation decision/evaluator and F6 all-input policy composition:

* ``schemas``: the exact F1/F2/F3/F6 record schemas (J1-catalog-pinned sources) and a closed
  validator;
* ``catalog``: exact enums plus FUND04's declared readings (act -> mandatory dimensions,
  U01-U06 guards, lifecycle authority, safe reason codes; ADR-009);
* ``records``: typed F1 views parsed after validation, with the F1 semantic invariants;
* ``registry``: the append-only versioned policy registry, delegation, holds, lifecycle and
  customer entitlements (in-process store; durable persistence is D-FUND04-2);
* ``rules`` / ``entitlement``: exact scope matching, mandatory dimensions and the
  upstream-bounded entitlement comparison;
* ``evaluate``: ``evaluate_use`` (real permit/deny/needs_review or the exact F3
  PolicyGateFailure), ``gate`` (F2 PolicyBinding recheck) and ``release_policy`` (FUND03
  ReleaseRequest adapter).

Library and test entrypoints only (AC-DISABLED): no route, writer, job, message or provider is
mounted, and with the shipped current-control witness ``engine.control.CONTROL_UNAVAILABLE``
every evaluation is a PolicyGateFailure. Fixture results are not source, runtime, human or
commercial evidence (DEFERRALS D-FUND04-*). Consumers (DISC01, DISC03, SEM04, RES04, DATA05,
OPS01, OPS03, ADMIN01) reuse this implementation and never add a second evaluator.
"""

from . import catalog, entitlement, evaluate, records, registry, rules, schemas
from .evaluate import (
    UNAVAILABLE_POLICY,
    Binding,
    ContributingInput,
    Evaluation,
    GateFailure,
    Projection,
    UseRequest,
    evaluate_use,
    gate,
    release_policy,
)
from .registry import (
    AuthorityError,
    CustomerEntitlement,
    Delegation,
    HistoryError,
    PolicyRegistry,
    PolicySnapshot,
    SourceHold,
)

__all__ = [
    "UNAVAILABLE_POLICY",
    "AuthorityError",
    "Binding",
    "ContributingInput",
    "CustomerEntitlement",
    "Delegation",
    "Evaluation",
    "GateFailure",
    "HistoryError",
    "PolicyRegistry",
    "PolicySnapshot",
    "Projection",
    "SourceHold",
    "UseRequest",
    "catalog",
    "entitlement",
    "evaluate",
    "evaluate_use",
    "gate",
    "records",
    "registry",
    "release_policy",
    "rules",
    "schemas",
]
