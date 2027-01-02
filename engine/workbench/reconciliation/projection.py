"""The E201 shapes of one reconciled question: ``ReconciliationInspection``, its state and history.

E201 has no member for what the assertions say together: not for the state, the values, the groups
of dependent sources or the policy (D-RES01C-1). The state is given as the lifecycle of the
resource, and ``unresolved_reasons`` has every reason of the judgement, each as its code and what
it means. The three members of other owners are always empty here: pair assessments and proposed
memberships are identity resolution's, and repairs the repair owner's.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import VersionRef
from engine.reconciliation import ATTACHMENT, READ_MAX, REASONS, Event, Reconciled
from engine.schemas import C201, C202, D201, D202

from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import E201, digest_of, wire_time

LIST: Final = "res_c08_1"
INSPECT: Final = "res_c08_2"
HISTORY: Final = "res_c08_3"
OF_ASSERTION: Final = "res_c08_4"
KIND: Final = "ReconciliationInspection"
WITHHELD: Final = "evidence_unavailable"
# What every answer says whatever it holds, so that saying it tells nothing.
ALWAYS: Final = (
    "only_what_this_reader_may_be_told",
    f"first_{READ_MAX}_support_attachments",
)
WRITER_DISPLAY: Final = "the canonical transaction"
_ACCEPTS: Final = "e201_canonical_commit"
_ID_MAX: Final = 256
_SCOPES_MAX: Final = 256  # D201 KnowledgeVector


def document(found: Reconciled) -> dict[str, Any]:
    subject = found.question.subject
    if not 1 <= len(found.cut) <= _SCOPES_MAX:
        raise unservable("base_vector_not_servable")
    return {
        "subject_ref": _ref(C202.uri, subject["kind"], subject["id"]),
        "base_vector": [{"scope_id": s, "sequence": n} for s, n in sorted(found.cut.items())],
        "support_attachment_refs": [_exact(D202.uri, ref) for ref in found.attachments],
        "assertion_refs": [_exact(D201.uri, ref) for ref in found.assertions],
        "decisions": [],
        "proposed_membership_refs": [],
        "repair_refs": [],
        "unresolved_reasons": [f"{r}: {REASONS[r]}" for r in found.judgement.reasons],
    }


def state(
    found: Reconciled, shown: Mapping[str, Any], grant: GrantScope, now: datetime
) -> dict[str, Any]:
    """Its ETag is a digest of the state and the document: what else is told follows from them, or
    says who asked and when."""
    name = found.question.question_id
    return {
        "ref": _ref(E201, KIND, name),
        "etag": f'"{digest_of([found.judgement.state, shown])}"',
        "lifecycle": found.judgement.state,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available" if found.whole else "partial",
        "omissions": [*ALWAYS, *withheld(found)],
        "actions": [],  # nobody decides here: an assertion changes only by another one
        "links": [
            {"rel": "reconciliation", "operation_id": INSPECT, "resource_id": name},
            {"rel": "history", "operation_id": HISTORY, "resource_id": name},
        ],
    }


def withheld(found: Reconciled) -> tuple[str, ...]:
    """The one word for all that could change the answer and is not in it."""
    return () if found.whole else (WITHHELD,)


def history(found: Reconciled) -> list[dict[str, Any]]:
    """One E201 ``HistoryEntry`` per told commit about the question. The accepted rows keep no
    actor: the canonical transaction wrote them."""
    return [_entry(sequence, event) for sequence, event in enumerate(found.events)]


def _entry(sequence: int, event: Event) -> dict[str, Any]:
    return {
        "sequence": sequence,
        "at": wire_time(event.at),
        "actor_display": WRITER_DISPLAY,
        "action": event.action,
        "before_ref": None if event.before is None else _record(event.before),
        "after_ref": None if event.after is None else _record(event.after),
        "operation_id": _ACCEPTS,
        "evidence_refs": [_ref(C201.uri, "NativeObservationV2", o) for o in event.evidence],
        "outstanding_obligation_refs": [],
    }


def _record(ref: VersionRef) -> dict[str, str]:
    return _exact(D202.uri if ref.kind == ATTACHMENT else D201.uri, ref)


def _exact(schema_uri: str, ref: VersionRef) -> dict[str, str]:
    return _ref(schema_uri, ref.kind, ref.id, ref.version, ref.digest)


def _ref(schema_uri: str, kind: str, name: str, *exact: str) -> dict[str, str]:
    """A stored ID holds more than an E201 one: a longer one is never cut to fit."""
    if any(len(text) > _ID_MAX for text in (name, *exact)):
        raise unservable("identifier_too_long")
    return Ref(schema_uri, kind, name, *exact).wire()


def unservable(reason: str) -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, reason)
