"""Applying a supported plan: handing one prepared change to the one acceptance act (ADR-312).

Nothing here writes an assertion, a head, a receipt or a group. ``PlanApplication.apply`` shows that
every member of the E201 ``ApplyPlanRequest`` holds, then asks the act to accept a change that
somebody else staged:

* ``plan_ref``: this package. Exactly the recorded plan, still standing for its question, told to
  this caller now, and supported again by every check made now;
* ``activation_binding_ref``: the activation of the plan's effect; the act asks whether it is
  eligible now, before and after it writes;
* ``expected_heads``: exactly those of the prepared change; the canonical transaction compares them
  with the stored heads under its locks;
* ``validation_ref``, ``review_refs``, ``evaluation_refs`` and ``impact_ref``: ``ApplyEvidence``. No
  landed owner answers for a relation plan (D-RES01D-3), and each is asked even when its list is
  empty: whether a review is required is not the caller's word.

The prepared change is ``ChangeStager``'s. Its content must hold this plan and its effect and
nothing else: who applies one plan accepts one plan. Whoever is not connected, raises or answers
anything but what was asked has said nothing, and the plan is not applied.

**One relation.** One plan of a question is applied at a time, and none once the relation is
accepted or while nobody knows whether it was (``questions``, ADR-314 §2).

**A lost answer.** After ``CommitOutcomeUnknown`` the same change is kept beside the plan. The next
``apply`` of any plan of the question first reads whether its group was accepted, and records it if
so, before it judges whether this caller may be told of anything. Otherwise the same plan may be
sent once more: every check is made again and exactly that change goes, with the heads it was
staged on, which the act accepts once (its effect identity). Another change is staged only once the
act, holding its locks, has looked that one up and not found it (``CommitRefusal.effect_absent``).
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from engine.canonical_commits import ChangeProposal, CommitOutcomeUnknown, CommitRefusal, read_group
from engine.canonical_content import ContentLimits
from engine.codec import encode
from engine.semantic_acceptance import (
    AcceptedChange,
    AssertionIdentity,
    change_content,
    read_accepted,
)
from engine.semantic_proposals import ProposalRefusal, RefusalKind
from engine.semantic_rules import plain

from .plans import Plan, RelationPlans
from .records import Connection, Doc
from .telling import Clock, PlanRelease

CATEGORY: Final = "relation_plans"
MEMBERS: Final = ("validation_ref", "review_refs", "evaluation_refs", "impact_ref")
SENT: Final = "sent to the acceptance act, outcome unknown"


@dataclass(frozen=True, slots=True)
class ApplyRequest:
    """The members of an E201 ``ApplyPlanRequest``, each reference as the contracts write it."""

    plan: Doc
    validation: Doc
    reviews: tuple[Doc, ...]
    evaluations: tuple[Doc, ...]
    impact: Doc
    expected_heads: tuple[Doc, ...]
    activation: Doc

    def evidence(self) -> Mapping[str, tuple[Doc, ...]]:
        said = ((self.validation,), self.reviews, self.evaluations, (self.impact,))
        return dict(zip(MEMBERS, said, strict=True))


class ApplyEvidence(Protocol):
    """The owners of what a plan needs beside itself."""

    def holds(
        self, member: str, refs: tuple[Doc, ...], plan: Doc, tenant_id: str, now: datetime
    ) -> bool | None:
        """Whether ``refs`` are all that ``member`` needs for exactly ``plan``, each current and,
        for an impact, complete. ``None``: nobody can say."""
        ...


@dataclass(frozen=True, slots=True)
class Prepared:
    """One staged change, and the identity its one assertion is to be accepted under."""

    proposal: ChangeProposal
    identities: Mapping[str, AssertionIdentity] = field(repr=False)


class ChangeStager(Protocol):
    def prepared(self, plan: Doc, request: ApplyRequest, tenant_id: str) -> Prepared | None:
        """The staged change that accepts ``plan`` and its effect; ``None``: there is none."""
        ...


class AcceptanceAct(Protocol):
    """``engine.semantic_acceptance.SemanticAcceptance``: the one act."""

    def commit(
        self, conn: Connection, proposal: ChangeProposal,
        identities: Mapping[str, AssertionIdentity], *, tenant_id: str,
    ) -> AcceptedChange: ...  # fmt: skip


@dataclass(frozen=True, slots=True)
class _Sent:
    """A change that was sent, and by whom."""

    prepared: Prepared
    actor: str


def _require(holds: bool, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
    if not holds:
        raise ProposalRefusal(kind, code, pointer)


def _asked(ask: Callable[[], Any]) -> Any:
    """The answer of an owner, or ``None``: one that raises has said nothing."""
    try:
        return ask()
    except Exception:
        return None


def _ended(conn: Connection) -> None:
    """End the connection's transaction. Where that cannot be said to it either, the connection is
    lost and its transaction with it: what went wrong before stays what went wrong."""
    with contextlib.suppress(Exception):
        conn.rollback()


class PlanApplication:
    """The act of one realm (module docstring)."""

    def __init__(
        self, plans: RelationPlans, release: PlanRelease, clock: Clock,
        act: AcceptanceAct | None = None, stager: ChangeStager | None = None,
        evidence: ApplyEvidence | None = None, limits: ContentLimits | None = None,
    ) -> None:  # fmt: skip
        self.plans, self.release, self.clock = plans, release, clock
        self.act, self.stager, self.evidence = act, stager, evidence
        self.limits = limits or ContentLimits()

    @property
    def connected(self) -> bool:
        """Whether everybody that an ``apply`` asks is there to be asked."""
        return None not in (self.act, self.stager, self.evidence)

    def blocked(self, realm: str, plan: Plan) -> str | None:
        """Why the plan cannot be applied now, as far as anybody can say without a request."""
        if plan.state.lifecycle == "supported" and plan.body()["effect"] is None:
            return "plan_without_effect"
        return self.plans.blocked(realm, plan) or (
            None if self.connected else "apply_not_connected"
        )

    def outcome_unknown(self, realm: str, plan: Plan) -> bool:
        """Whether a change that holds the plan was sent and nobody knows what became of it."""
        sent = self.plans.sent(realm, plan)
        return sent is not None and sent[0].plan_id == plan.plan_id

    def apply(
        self, conn: Connection, realm: str, request: ApplyRequest, *, tenant_id: str, actor: str
    ) -> tuple[Plan, Doc]:
        """The applied plan and the receipt of the group that accepted it. ``conn`` is idle and
        carries the caller's tenant; whatever happens, its transaction is ended."""
        plan = self.plans.recorded(realm, request.plan, tenant_id=tenant_id)
        if plan is None:
            raise ProposalRefusal("absent", "plan_absent")
        busy = self.plans.begin(plan)
        try:
            return self._apply(conn, realm, request, plan, actor, busy)
        finally:
            if busy is None:
                self.plans.end(realm, plan)
            _ended(conn)

    def _apply(
        self, conn: Connection, realm: str, request: ApplyRequest, plan: Plan, actor: str,
        busy: str | None,
    ) -> tuple[Plan, Doc]:  # fmt: skip
        """First what was sent before, then whether this caller may be told, then the rest."""
        tenant_id = plan.state.tenant_id
        receipt, read = (None, True) if busy else self._settled(conn, realm, plan)
        told, now = self.release.released(conn, realm, tenant_id, [plan], self.clock)
        _ended(conn)
        verdict = told[plan.plan_id]
        _require(verdict is not False, "absent", "plan_absent")
        _require(verdict is True, "unavailable", "plan_unknown")
        if busy is not None:
            raise ProposalRefusal("conflict", busy)
        _require(read, "unavailable", "earlier_outcome_unread")
        if receipt is not None:
            return self._read(realm, plan), receipt
        body = self.plans.require_current(realm, plan, now, lambda uses, nodes:
            self.release.may_use(conn, tenant_id, uses, nodes, self.clock))  # fmt: skip
        _ended(conn)
        before = self.plans.sent(realm, plan)
        sent = None if before is None else before[1]
        prepared = self._prepared(conn, body, request, tenant_id, now, sent and sent.prepared)
        act = self.act
        if act is None:
            raise ProposalRefusal("unavailable", "acceptance_not_connected")
        self.plans.sending(plan, sent or _Sent(prepared, actor))
        try:
            accepted = act.commit(conn, prepared.proposal, prepared.identities, tenant_id=tenant_id)
        except CommitOutcomeUnknown:
            self.plans.note(realm, plan, SENT, actor, now)
            raise
        except Exception as error:
            # Nothing was written this time. An earlier sending is settled only by a refusal that
            # came after the act had looked it up.
            looked = isinstance(error, CommitRefusal) and error.effect_absent is True
            if sent is None or looked:
                self.plans.not_accepted(realm, plan)
            raise
        by = sent.actor if sent is not None and accepted.acceptance.replayed else actor
        receipt = accepted.acceptance.receipt_ref.to_json()
        self.plans.mark_applied(realm, plan, receipt, by, now)
        return self._read(realm, plan), receipt

    def _read(self, realm: str, plan: Plan) -> Plan:
        found = self.plans.plan(realm, plan.plan_id, tenant_id=plan.state.tenant_id)
        assert found is not None  # a plan is never removed
        return found

    def _settled(self, conn: Connection, realm: str, plan: Plan) -> tuple[Doc | None, bool]:
        """Record the earlier sending of the question if it was accepted after all: the receipt,
        where that was of ``plan`` itself, and whether the stored groups could be read."""
        open_ = self.plans.sent(realm, plan)
        if open_ is None:
            return None, True
        earlier, sent = open_
        try:
            receipt = self._accepted(conn, sent.prepared, plan.state.tenant_id)
            if receipt is not None:
                self.plans.mark_applied(realm, earlier, receipt, sent.actor, self.clock(conn))
        except Exception:
            return None, False
        finally:
            _ended(conn)
        return (receipt if earlier.plan_id == plan.plan_id else None), True

    def _accepted(self, conn: Connection, sent: Prepared, tenant_id: str) -> Doc | None:
        """The receipt of the change that was sent before, if it was accepted."""
        group = str(sent.proposal.effect()["group_id"])
        whole = read_accepted(conn, tenant_id, group, self.limits)
        view = None if whole is None else read_group(conn, tenant_id, group)
        return None if view is None else view.receipt_ref.to_json()

    def _prepared(
        self, conn: Connection, body: Doc, request: ApplyRequest, tenant_id: str, now: datetime,
        sent: Prepared | None,
    ) -> Prepared:  # fmt: skip
        """The change to send, shown to be the one that the request and the plan are about."""
        effect = body["effect"]
        if effect is None:
            raise ProposalRefusal("invalid", "plan_without_effect", "/plan_ref")
        exact = _named(request.activation) == _named(effect["activation_ref"])
        _require(exact, "invalid", "activation_not_of_the_plan", "/activation_binding_ref")
        for member, refs in request.evidence().items():
            self._require_evidence(member, refs, body, tenant_id, now)
        found = sent or self._staged(body, request, tenant_id)
        proposal = found.proposal
        heads = proposal.effect()["expected_heads"]
        code = "expected_heads_differ" if sent is None else "expected_heads_not_as_first_sent"
        same_heads = _set(heads) == _set(request.expected_heads)
        _require(same_heads, "stale", code, "/expected_heads")
        content = change_content(conn, proposal, self.limits)
        _ended(conn)
        held = [plain(item.body) for item in content.items.get(CATEGORY, ())]
        whole = (
            content.others == (CATEGORY,)
            and held == [plain(body)]
            and {k: plain(v.body) for k, v in content.assertions.items()}
            == {effect["effect_id"]: plain(effect)}
        )
        _require(whole, "unavailable", "change_is_another")
        return found

    def _staged(self, body: Doc, request: ApplyRequest, tenant_id: str) -> Prepared:
        stager = self.stager
        found = None if stager is None else _asked(
            lambda: _exact(stager.prepared(plain(body), request, tenant_id))
        )  # fmt: skip
        if found is None:
            raise ProposalRefusal("unavailable", "change_not_staged")
        prepared: Prepared = found
        return prepared

    def _require_evidence(
        self, member: str, refs: tuple[Doc, ...], body: Doc, tenant_id: str, now: datetime
    ) -> None:
        owner = self.evidence
        said = None if owner is None else _asked(
            lambda: owner.holds(member, refs, plain(body), tenant_id, now)
        )  # fmt: skip
        _require(type(said) is bool, "unavailable", f"{member}_unknown", f"/{member}")
        _require(said is True, "stale", f"{member}_does_not_hold", f"/{member}")


def _exact(found: Any) -> Prepared | None:
    """A private copy of what a stager answered, if it is a staged change."""
    if type(found) is not Prepared or type(found.proposal) is not ChangeProposal:
        return None
    names = dict(found.identities)
    exact = all(type(k) is str and type(v) is AssertionIdentity for k, v in names.items())
    return Prepared(found.proposal, names) if exact else None


def _named(ref: Doc) -> tuple[Any, ...]:
    return tuple(ref.get(member) for member in ("kind", "id", "version", "digest"))


def _set(heads: Any) -> set[bytes]:
    return {encode(plain(head)) for head in heads}


__all__ = [
    "CATEGORY",
    "MEMBERS",
    "AcceptanceAct",
    "ApplyEvidence",
    "ApplyRequest",
    "ChangeStager",
    "PlanApplication",
    "Prepared",
]
