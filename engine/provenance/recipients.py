"""Recipient repair duties: known versus unknown reach, real notice evaluations, honest extent.

A ``RecipientRepair`` tracks one correction or withdrawal duty toward a recipient (F6 §6). Its
transport facts are the delivery owner's actual delivery IDs; this record never asserts reading,
remote deletion or recall. ``repair_problems`` states the invariants: a known recipient has its
permitted reference and retention disposition; an unknown onward or unavailable-history scope
invents no recipient identity and is never fulfilled (it stays uncontrolled, unreachable or
awaiting); a queued, attempted or fulfilled notice carries a real ``notify_correction``
evaluation, else the duty is ``awaiting_policy``; fulfilment names its delivery IDs and defined
extent; an open or failed duty names its owner's next action.

``accept_repair`` additionally requires the embedded evaluation to be exactly a sealed evaluation
the caller holds from the sole evaluator (``engine.use_policy.evaluate_use``): a copied,
rewritten or invented evaluation is not a notice basis.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from engine.use_policy import Evaluation, thaw

from .records import RECIPIENT_REPAIR, RecordRejected, accepted

KNOWN_SCOPES: Final = ("known_direct", "known_downstream")
NOTICE_STATES: Final = frozenset({"queued", "attempted", "fulfilled_to_defined_extent"})
OWNER_STATES: Final = frozenset({"awaiting_policy", "awaiting_recipient", "failed", "unreachable"})


def repair_problems(record: Mapping[str, Any]) -> list[str]:
    """The F6 semantic invariants of one ``RecipientRepair`` (empty: none violated)."""
    problems = []
    known = record["recipient_scope"] in KNOWN_SCOPES
    state = record["obligation_state"]
    if known and (record["recipient_ref"] is None or record["retention_disposition_ref"] is None):
        problems.append("known_recipient_needs_permitted_ref_and_retention")
    if not known and record["recipient_ref"] is not None:
        problems.append("unknown_recipient_has_no_invented_identity")
    if not known and state == "fulfilled_to_defined_extent":
        problems.append("uncontrolled_recipient_is_never_fulfilled")
    notice = record["notice_evaluation"]
    if state in NOTICE_STATES and notice is None:
        problems.append("notice_needs_real_notify_correction_evaluation")
    if notice is not None and (
        notice["request_scope"]["act"] != "notify_correction" or notice["result"] != "permit"
    ):
        problems.append("notice_evaluation_is_not_a_permitted_notify_correction")
    if state == "fulfilled_to_defined_extent" and (
        not record["transport_delivery_ids"] or record["fulfilled_extent"] is None
    ):
        problems.append("fulfilled_needs_delivery_ids_and_defined_extent")
    if state in OWNER_STATES and record["pending_owner_next_action"] is None:
        problems.append(f"{state}_needs_pending_owner_next_action")
    if state == "uncontrolled" and not record["limitations"]:
        problems.append("uncontrolled_needs_specific_limits")
    return problems


def accept_repair(raw: object, notice: Evaluation | None) -> Mapping[str, Any]:
    """``raw`` as an accepted duty whose notice evaluation is exactly ``notice`` (sealed)."""
    record = accepted(RECIPIENT_REPAIR, raw, repair_problems)
    embedded = record["notice_evaluation"]
    if embedded is not None and (
        notice is None or not notice.sealed or thaw(notice.record) != thaw(embedded)
    ):
        raise RecordRejected("invariant", ["notice_evaluation_is_not_the_sealed_evaluation"])
    return record


__all__ = ["KNOWN_SCOPES", "accept_repair", "repair_problems"]
