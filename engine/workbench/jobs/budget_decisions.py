"""Budget decisions (``arch_c12_5``, ``c201_ui16_6``): an appointed budget authority restates the
approved limits of one original root ledger, recorded as its next ``J1.BudgetDecision``.

The command decodes an E201 ``BudgetRevisionRequest``, resolves the exact ledger it names (404
missing or hidden; 409 another head or another root), compares the decision revision (412) and
refuses anything but an exact restatement: no G4 transition revises approved limits and
``authority_to_increase`` is false (422). Recording then needs all of:

* the caller is appointed budget owner for its own tenant, the root's (an ``Appointment`` passed
  in by the mount: a human appointment), and is an active member of that tenant (403 each);
* ``DecisionEvidence`` is connected (the source-gate owner's seam): it answers the exact current
  source gate of the root, and whether the request's review references are exactly the current
  independent reviews the decision requires (503 without it or without an answer, 422 otherwise);
* the approved cash is a known amount in a supported currency (422 ``cash_unset``);
* every counted dimension and the cash cap is restated exactly once (422 ``limits_incomplete``).

The act holds the root under current control (``lock_root``), compares the head and revision
again, asks for the source gate and the reviews (so their answers are current while the root cannot
change), checks that the records the document cites are current, and appends the decision
(``record_decision``), which the adoption gate must then accept. Each question may keep the held
rows for ``EVIDENCE_SECONDS`` at most: after that the server ends the idle transaction (its locks
go, nothing is written) and the answer, whenever it comes, is refused (503). No limit, spend or
reservation changes. The shipped runtime connects neither an owner nor the evidence, so it always
refuses (ADR-125 §3).

Readings where the contract is silent, each the most restrictive: ``expected_revision`` is the
latest recorded revision in decimal, ``none`` before any; the source gate is the server's answer
about the root, never a reference the request names; ``next`` is zero (a restatement reserves
nothing); a count's ``unit`` is not contracted, cash's is ``minor_currency``.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.execution import (
    BUDGET_DIMENSIONS,
    CASH_DIMENSION,
    CASH_UNIT,
    DECISION_CURRENCIES,
    Adoption,
    Appointment,
    ExecutionRefusal,
    LedgerView,
    Limits,
    budget_adoption,
    is_member,
    lock_root,
    read_ledger,
    record_decision,
)

from ..commands import CommandRefusal, FieldReader, Invocation, OwnerResult, Progress, Ref
from ..registration import GrantScope
from .projection import J1, ledger_ref
from .store import JobStore, database_now, refused, require_current_records

Connection = Any
NO_REVISION: Final = "none"
# How long one evidence question may keep the act's locks.
EVIDENCE_SECONDS: Final = 2
_EVIDENCE_TIMEOUT: Final = (
    f"SET LOCAL idle_in_transaction_session_timeout = '{EVIDENCE_SECONDS}s'".encode()
)


class DecisionEvidence(Protocol):
    """The source-gate owner's answers about one root; ``None`` or any exception is unknown."""

    def source_gate(self, grant: GrantScope, root: LedgerView) -> str | None:
        """The exact reference of the root's current source gate."""
        ...

    def reviews(self, grant: GrantScope, root: LedgerView, refs: tuple[Ref, ...]) -> bool | None:
        """Whether ``refs`` are exactly the current independent reviews a decision needs."""
        ...


@dataclass(frozen=True, slots=True)
class BudgetDecisionRequest:
    """An E201 ``BudgetRevisionRequest`` (closed decoding)."""

    root_ref: Ref
    expected_revision: str
    limits: tuple[tuple[str, object, str, object], ...]
    expires_at: str
    review_refs: tuple[Ref, ...]


def decode_budget_request(plain: object, pointer: str = "/input") -> BudgetDecisionRequest:
    """The E201 ``BudgetRevisionRequest`` at ``pointer`` (400 with every field error otherwise)."""
    reader = FieldReader()
    names = ("root_ref", "expected_revision", "limits", "expires_at", "review_refs",
             "preserve_spent_and_reserved")  # fmt: skip
    got = reader.members(plain, pointer, names)
    root = reader.ref(got.get("root_ref"), f"{pointer}/root_ref")
    revision = reader.text(got.get("expected_revision"), f"{pointer}/expected_revision")
    rows: list[tuple[str, object, str, object]] = []
    for index, item in enumerate(reader.items(got.get("limits"), f"{pointer}/limits")):
        at = f"{pointer}/limits/{index}"
        row = reader.members(item, at, ("dimension", "new_limit", "unit", "currency"))
        limit = row.get("new_limit")
        if type(limit) not in (int, float) or limit < 0:  # type: ignore[operator]
            reader.fail(f"{at}/new_limit", "type")
        currency = row.get("currency")
        if currency is not None:
            reader.text(currency, f"{at}/currency")
        rows.append(
            (
                reader.text(row.get("dimension"), f"{at}/dimension"),
                limit,
                reader.text(row.get("unit"), f"{at}/unit"),
                currency,
            )
        )
    expires = reader.text(got.get("expires_at"), f"{pointer}/expires_at")
    reviews = reader.refs(got.get("review_refs"), f"{pointer}/review_refs")
    if "preserve_spent_and_reserved" in got and got["preserve_spent_and_reserved"] is not True:
        reader.fail(f"{pointer}/preserve_spent_and_reserved", "const")
    reader.done("budget_revision_shape")
    return BudgetDecisionRequest(root, revision, tuple(rows), expires, reviews)


def revision_of(adoption: Adoption) -> str:
    """The ``expected_revision`` a decision on the ledger names now."""
    return NO_REVISION if adoption.revision is None else str(adoption.revision)


def decision_ref(ledger_id: str, adoption: Adoption) -> Ref | None:
    """The latest decision by its native key and revision (``None``: none is readable)."""
    if adoption.revision is None or adoption.body_sha256 is None:
        return None
    return Ref(J1, "J1.BudgetDecision", ledger_id, str(adoption.revision), adoption.body_sha256)


def blocked(
    grant: GrantScope,
    view: LedgerView,
    adoption: Adoption,
    owners: Collection[Appointment],
    evidence: DecisionEvidence | None,
    now: datetime,
    *,
    member: bool,
) -> str | None:
    """Why no decision can be recorded on the ledger by the caller now (``None``: it can be);
    ``member``: the caller is an active member of its tenant (``is_member``)."""
    if Appointment(grant.tenant_id, grant.principal_id) not in owners:
        return "budget_owner_unappointed"
    if not member:
        return "budget_owner_not_member"
    if evidence is None:
        return "source_gate_unavailable"
    if not _cash_known(view.ledger.limits):
        return "cash_unset"
    if view.ledger.state(now) == "exhausted":
        return "budget_exhausted"
    if view.ledger.overspent:  # no decision restating these limits holds (G6, ADR-128 §2)
        return "budget_overspent"
    if adoption.revision is not None and adoption.body_sha256 is None:
        return "decision_unreadable"
    return None


def decide(
    store: JobStore,
    invocation: Invocation,
    owners: Collection[Appointment],
    evidence: DecisionEvidence | None,
) -> OwnerResult:
    """Record one budget decision, or refuse before any effect (module docstring)."""
    request = decode_budget_request(invocation.input)
    grant = invocation.scope
    ledger_id = request.root_ref.id

    def read(conn: Connection) -> tuple[LedgerView | None, Adoption, bool]:
        view = read_ledger(conn, ledger_id, store.visible(grant), grant.tenant_id)
        member = is_member(conn, invocation.principal_id, grant.tenant_id)
        return view, budget_adoption(conn, ledger_id, owners), member

    view, adoption, member = store.snapshot(grant.tenant_id, read)
    if view is None:
        raise CommandRefusal("absent", 404, "budget_root_absent")
    _require_head(request, view, adoption)
    if invocation.context.guard.budget_root_id != ledger_id:
        raise CommandRefusal("conflict", 409, "budget_root_differs")
    limits = view.ledger.limits
    expires = _restated(request, limits, invocation.now)
    # The root is the caller's own tenant's (``read_ledger`` above): an appointment for any
    # other tenant decides nothing here, and nor does an appointed principal who is not a member.
    if Appointment(grant.tenant_id, invocation.principal_id) not in owners:
        raise CommandRefusal("forbidden", 403, "budget_owner_unappointed")
    if not member:
        raise CommandRefusal("forbidden", 403, "budget_owner_not_member")
    if evidence is None:
        raise CommandRefusal("dependency_unavailable", 503, "source_gate_unavailable")
    if not _cash_known(limits):
        raise CommandRefusal("invalid_semantics", 422, "cash_unset")
    named = sorted(row[0] for row in request.limits)
    if named != sorted((*BUDGET_DIMENSIONS, CASH_DIMENSION)):
        raise CommandRefusal("invalid_semantics", 422, "limits_incomplete")
    root = view

    def act(conn: Connection) -> OwnerResult:
        context = store.context(conn, root.scope_id, grant.tenant_id)
        held = lock_root(conn, ledger_id, owners, context)
        current = read_ledger(conn, ledger_id, store.visible(grant), grant.tenant_id)
        if current is None:
            raise CommandRefusal("absent", 404, "budget_root_absent")
        _require_head(request, current, held.adoption)
        if held.adoption.revision is not None and held.adoption.body_sha256 is None:
            raise CommandRefusal("current_authority_unknown", 503, "decision_unreadable")
        if expires <= database_now(conn):
            raise CommandRefusal("invalid_semantics", 422, "decision_expired")
        gate = _source_gate(conn, evidence, grant, current)
        _require_reviews(conn, evidence, grant, current, request.review_refs)
        cited = (held.records.policy_binding_id, held.records.retention_disposition_id)
        require_current_records(conn, cited, "decision_policy_superseded")
        recorded = record_decision(
            conn,
            held,
            authority_ref=invocation.principal_id,
            source_gate_ref=gate,
            expires_at=expires,
            authorities=owners,
        )
        ref = decision_ref(ledger_id, recorded)
        return OwnerResult(
            target_ref=ledger_ref(root),
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "budget decision", None),
            result_refs=(*((ref,) if ref else ()), *request.review_refs),
            audit_ref=Ref(J1, "J1.BudgetDecision", str(recorded.decision_document_id)),
        )

    try:
        return store.act(grant.tenant_id, act)
    except ExecutionRefusal as refusal:
        raise refused(refusal) from None


def _require_head(request: BudgetDecisionRequest, view: LedgerView, adoption: Adoption) -> None:
    if request.root_ref != ledger_ref(view):
        raise CommandRefusal("conflict", 409, "budget_head_differs")
    if request.expected_revision != revision_of(adoption):
        raise CommandRefusal("stale_version", 412, "budget_revision_differs")


def _restated(request: BudgetDecisionRequest, limits: Limits, now: datetime) -> datetime:
    """The decision's expiry, once every limit it names restates the approved one exactly."""
    for dimension, limit, unit, currency in request.limits:
        if dimension in BUDGET_DIMENSIONS:
            same = limit == limits.counts[dimension] and currency is None
        elif dimension == CASH_DIMENSION:
            same = (limit, currency) == (limits.cash_minor_units, limits.cash_currency)
            if unit != CASH_UNIT:
                raise CommandRefusal("invalid_semantics", 422, "cash_unit_differs")
        else:
            raise CommandRefusal("invalid_semantics", 422, "unknown_dimension")
        if not same or type(limit) is not int:
            # No G4 transition revises approved limits; authority_to_increase is false.
            raise CommandRefusal("invalid_semantics", 422, "limit_change_unsupported")
    try:
        expires = datetime.fromisoformat(request.expires_at)
    except ValueError:
        raise CommandRefusal("invalid_request", 400, "expires_at_format") from None
    if expires.tzinfo is None:
        raise CommandRefusal("invalid_request", 400, "expires_at_format")
    if expires <= now:
        raise CommandRefusal("invalid_semantics", 422, "decision_expired")
    if expires > limits.expires_at:
        raise CommandRefusal("invalid_semantics", 422, "limit_change_unsupported")
    return expires


def _cash_known(limits: Limits) -> bool:
    return limits.cash_minor_units is not None and limits.cash_currency in DECISION_CURRENCIES


def _ask[T](conn: Connection, question: Callable[[], T]) -> T | None:
    """The evidence owner's answer, bounded: ``None`` (unknown) when it is lost, fails in any
    way, or comes after the server may already have ended the transaction that held the root.
    A fault of the seam is therefore a typed refusal before anything is written (the act rolls
    back), never an unknown outcome of the command."""
    conn.execute(_EVIDENCE_TIMEOUT)  # also starts this question's own idle interval
    asked = time.monotonic()
    try:
        answer = question()
    except Exception:
        return None
    return answer if time.monotonic() - asked < EVIDENCE_SECONDS else None


def _source_gate(
    conn: Connection, evidence: DecisionEvidence, grant: GrantScope, root: LedgerView
) -> str:
    gate = _ask(conn, lambda: evidence.source_gate(grant, root))
    if type(gate) is not str or not 1 <= len(gate) <= 256:
        raise CommandRefusal("dependency_unavailable", 503, "source_gate_unavailable")
    return gate


def _require_reviews(
    conn: Connection,
    evidence: DecisionEvidence,
    grant: GrantScope,
    root: LedgerView,
    refs: tuple[Ref, ...],
) -> None:
    held = _ask(conn, lambda: evidence.reviews(grant, root, refs))
    if type(held) is not bool:
        raise CommandRefusal("dependency_unavailable", 503, "decision_reviews_unanswered")
    if not held:
        raise CommandRefusal("invalid_semantics", 422, "decision_reviews_unresolved")
