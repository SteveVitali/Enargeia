"""``SemanticAcceptance.commit``: the one act that accepts semantic proposals (package docstring;
ADR-285)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from functools import partial
from typing import Any, Final

from engine.canonical_commits import (
    Acceptance,
    ChangeProposal,
    CommitRefusal,
    CurrentGates,
    SubtypeValidators,
    commit_change,
    decode_proposal,
    read_allocation,
    resolve,
)
from engine.canonical_content import (
    ContentUnion,
    ContentValidator,
    assemble,
    install_validator,
    resolver,
)
from engine.semantic_eligibility import Act, AssertionEligibility, EligibilityRefusal, Eligible
from engine.semantic_rules import plain

from .accepted_rows import Provenance, semantic_digest, write_assertion
from .activation_row import require_stored_activation
from .envelopes import read_accepted, stated_retention
from .records import (
    AcceptedAssertion,
    AcceptedChange,
    AssertionIdentity,
    Connection,
    refuse,
    require,
    storable_id,
)

CATEGORY: Final = "assertion_effects"


class SemanticAcceptance:
    """The act over one content validator, whose assertion handler is the one eligibility check,
    and the current gates. Nothing constructs it in the shipped runtime."""

    __slots__ = ("_gates", "_handler", "_limits", "_validators")

    def __init__(self, validator: ContentValidator, gates: CurrentGates) -> None:
        handler = validator.handlers.require(CATEGORY)
        if not isinstance(handler, AssertionEligibility):
            raise TypeError("the assertion handler is exactly an AssertionEligibility")
        self._validators = install_validator(SubtypeValidators(), validator)
        self._handler, self._limits, self._gates = handler, validator.limits, gates

    def commit(
        self, conn: Connection, proposal: ChangeProposal,
        identities: Mapping[str, AssertionIdentity], *, tenant_id: str,
    ) -> AcceptedChange:  # fmt: skip
        """Accept the change on the idle ``conn`` in a transaction of its own, or answer what the
        same request accepted before. ``identities`` names the identity of each proposed effect.

        Every path first asks, in the same transaction, whether each activation is eligible now
        (D-SEM04E-3). A ``CommitRefusal`` accepted nothing. ``CommitOutcomeUnknown`` may have: the
        same request settles it."""
        if type(proposal) is not ChangeProposal:
            raise refuse("proposal_shape", "invalid", "decode the proposal first")
        proposal = decode_proposal(proposal.body())
        named = self._identities(identities)
        activations = proposal.effect()["activation_refs"]
        require(bool(activations), "activation_missing", "invalid", "/effect/activation_refs")
        held: list[Eligible] = []

        def judge(conn: Connection) -> None:
            held.clear()  # an answer is good for its own transaction only
            held.extend(self._eligible(conn, proposal, activations, tenant_id))

        def record(conn: Connection, accepted: Acceptance) -> AcceptedChange:
            found = self._record(conn, proposal, named, accepted, tenant_id)
            now = _now(conn)
            for eligible in held:
                _judged(partial(self._handler.eligibility.confirm, conn, eligible, now))
            return AcceptedChange(accepted, found)

        return commit_change(
            conn, proposal, tenant_id=tenant_id, validators=self._validators, gates=self._gates,
            retention_ref=_retention_id(proposal), first=judge, then=record,
        )  # fmt: skip

    def _identities(
        self, identities: Mapping[str, AssertionIdentity]
    ) -> dict[str, AssertionIdentity]:
        require(isinstance(identities, Mapping) and len(identities) <= self._limits.max_items,
                "identities_malformed", "invalid", "identities")  # fmt: skip
        named = dict(identities)
        for effect_id, identity in named.items():
            stated = type(identity) is AssertionIdentity and all(
                storable_id(v) for v in (effect_id, identity.assertion_id, identity.version)
            )
            require(stated, "identities_malformed", "invalid", "not a storable identity")
        distinct = {i.assertion_id for i in named.values()}
        require(len(distinct) == len(named), "identity_repeated", "invalid", "identities")
        return named

    def _eligible(
        self, conn: Connection, proposal: ChangeProposal, refs: Sequence[Mapping[str, Any]],
        tenant_id: str,
    ) -> list[Eligible]:  # fmt: skip
        handler = self._handler
        act = Act(handler.realm, tenant_id, proposal.owning_scopes, handler.effect, _now(conn),
                  proposal.read_only_scopes)  # fmt: skip
        found = []
        for ref in refs:
            eligible = _judged(partial(handler.eligibility.require_current, conn, ref, act))
            require_stored_activation(conn, eligible.binding, proposal.readable_scopes, tenant_id)
            found.append(eligible)
        return found

    def _record(
        self, conn: Connection, proposal: ChangeProposal, named: Mapping[str, AssertionIdentity],
        accepted: Acceptance, tenant_id: str,
    ) -> tuple[AcceptedAssertion, ...]:  # fmt: skip
        """Write the accepted rows (nothing on a replay), then read them back and compare them
        with the exact content."""
        union, owners = self._content(conn, proposal)
        bodies = _bodies(union, proposal, named)
        cuts = dict(accepted.members)
        if not accepted.replayed:
            references = proposal.references
            provenance = Provenance(
                references["validator_version"].digest, _retention_id(proposal),
                accepted.receipt_ref.id, references["lineage_manifest"].id,
            )  # fmt: skip
            for effect_id, (key, body) in bodies.items():
                scope = owners[key]
                write_assertion(conn, named[effect_id], body, (scope, cuts[scope]), provenance)
        found = read_accepted(conn, tenant_id, accepted.group_id) or ()
        expected = {
            (e, named[e], owners[key], cuts[owners[key]], semantic_digest(named[e], body))
            for e, (key, body) in bodies.items()
        }
        stored = {
            (a.effect_id, a.identity, a.scope_id, a.sequence, a.envelope()["semantic_digest"])
            for a in found
        }
        require(stored == expected and len(found) == len(expected), "accepted_rows_differ",
                "conflict", accepted.group_id)  # fmt: skip
        return found

    def _content(
        self, conn: Connection, proposal: ChangeProposal
    ) -> tuple[ContentUnion, dict[str, str]]:
        """The exact stored content of the change and the scope that owns each item."""
        readable = proposal.readable_scopes
        manifest = resolve(conn, proposal.references["proposed_content_manifest"], scopes=readable)
        allocation = resolve(conn, proposal.references["allocation_manifest_ref"], scopes=readable)
        if manifest is None or manifest.body is None or allocation is None:
            raise refuse("content_unavailable", "unavailable", "not retained inline")
        union = assemble(manifest.body, resolver(conn, readable), self._limits)
        limits = self._limits
        rows = read_allocation(conn, allocation, readable, max_partitions=limits.max_partitions,
                               max_rows=limits.max_items)  # fmt: skip
        return union, dict(rows)


def _bodies(
    union: ContentUnion, proposal: ChangeProposal, named: Mapping[str, AssertionIdentity]
) -> dict[str, tuple[str, dict[str, Any]]]:
    """Each proposed assertion by its effect ID, with its allocation key."""
    others = sorted({i.category for i in union.items} - {CATEGORY})
    require(not others, "content_rows_unowned", "unavailable", ", ".join(others))
    bodies = {i.body["effect_id"]: (i.key, plain(i.body)) for i in union.items}
    require(set(bodies) == set(named), "identity_set_differs", "invalid",
            "one identity for each proposed effect")  # fmt: skip
    cited = {_name(b["activation_ref"]) for _, b in bodies.values()}
    stated = {_name(r) for r in proposal.effect()["activation_refs"]}
    require(cited == stated, "activation_set_differs", "invalid", "/effect/activation_refs")
    for effect_id, (_, body) in bodies.items():  # nobody closes what one would replace
        require(not body["replaces"], "closure_unowned", "unavailable", effect_id)
    return bodies


def _retention_id(proposal: ChangeProposal) -> str:
    """The one retention policy every owning scope of the change stores under."""
    body = proposal.body()
    stated = {stated_retention(body, scope)[0] for scope in proposal.owning_scopes}
    require(len(stated) == 1, "retention_not_one", "invalid", "owning scopes differ")
    return stated.pop()


def _name(ref: Mapping[str, Any]) -> tuple[tuple[str, Any], ...]:
    return tuple(sorted(ref.items()))


def _judged[T](ask: Callable[[], T]) -> T:
    """The eligibility check's refusal is the change's: the same code and disposition."""
    try:
        return ask()
    except EligibilityRefusal as refusal:
        detail = f"activation {refusal.pointer}"
        raise CommitRefusal(refusal.code, refusal.kind, detail) from None


def _now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    if row is None:
        raise refuse("clock_unavailable", "unavailable")
    now: datetime = row[0]
    return now
