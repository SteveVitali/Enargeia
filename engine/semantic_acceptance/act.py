"""``SemanticAcceptance.commit``: the one act that accepts semantic proposals (package docstring;
ADR-285)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from functools import partial
from types import MappingProxyType
from typing import Any, Final

from engine.canonical_commits import (
    Acceptance,
    ChangeProposal,
    CommitRefusal,
    CurrentGates,
    SubtypeValidators,
    commit_change,
    decode_proposal,
)
from engine.canonical_content import ContentValidator, install_validator
from engine.semantic_eligibility import Act, AssertionEligibility, EligibilityRefusal, Eligible

from .accepted_content import CATEGORY, ChangeContent, change_content, change_lineage
from .accepted_rows import Provenance, write_assertion
from .activation_row import require_stored_activation
from .claims import require_claims
from .content_rows import ContentRows
from .dependencies import (
    Dependency,
    body_dependencies,
    edges_by_child,
    require_sound,
    stated_dependencies,
    write_dependencies,
)
from .envelopes import read_accepted, stated_retention
from .records import (
    ASSERTION,
    AcceptedAssertion,
    AcceptedChange,
    AssertionIdentity,
    Connection,
    refuse,
    require,
    storable_id,
)

# Added to a refusal by the check, which comes before the kernel looks the effect up.
NOT_LOOKED_UP: Final = "whether the effect was accepted before was not looked up"


class SemanticAcceptance:
    """The act over one content validator, whose assertion handler is the one eligibility check,
    and the current gates. ``rows``: the owners of the rows of other content categories. Nothing
    constructs it in the shipped runtime."""

    __slots__ = ("_gates", "_handler", "_limits", "_rows", "_validators")

    def __init__(
        self, validator: ContentValidator, gates: CurrentGates, rows: Sequence[ContentRows] = ()
    ) -> None:
        handler = validator.handlers.require(CATEGORY)
        if type(handler) is not AssertionEligibility:
            raise TypeError("the assertion handler is exactly an AssertionEligibility")
        self._validators = install_validator(SubtypeValidators(), validator)
        self._handler, self._limits, self._gates = handler, validator.limits, gates
        self._rows = {owner.category: owner for owner in rows}
        if CATEGORY in self._rows or len(self._rows) != len(rows):
            raise ValueError("each other content category has one owner of its rows")

    def commit(
        self, conn: Connection, proposal: ChangeProposal,
        identities: Mapping[str, AssertionIdentity], *, tenant_id: str,
    ) -> AcceptedChange:  # fmt: skip
        """Accept the change on the idle ``conn`` in a transaction of its own, or answer what the
        same request accepted before. ``identities`` names the identity of each proposed effect.

        Every path first asks, in the same transaction, whether each activation is eligible now
        (D-SEM04E-3). A ``CommitRefusal`` wrote nothing and withholds any receipt. It does not say
        that an earlier sending of the request accepted nothing: the check refuses before the
        effect is looked up, and its refusal says so. After a ``CommitOutcomeUnknown`` the same
        request settles it only if it is answered. If it is refused, ``read_accepted`` with the
        change's group settles it, but only a group settles it at once: that read takes no lock,
        so ``None`` proves nothing while the server may still be at the first COMMIT."""
        if type(proposal) is not ChangeProposal:
            raise refuse("proposal_shape", "invalid", "decode the proposal first")
        proposal = decode_proposal(proposal.body())
        named = self._identities(identities)
        activations = proposal.effect()["activation_refs"]
        require(bool(activations), "activation_missing", "invalid", "/effect/activation_refs")
        held: list[Eligible] = []

        def judge(conn: Connection) -> None:
            held.clear()  # an answer is good for its own transaction only
            try:
                held.extend(self._eligible(conn, proposal, activations, tenant_id))
            except CommitRefusal as refusal:
                detail = f"{refusal.detail}; {NOT_LOOKED_UP}"
                raise refuse(refusal.code, refusal.disposition, detail) from None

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
        for ref in {_name(r): r for r in refs}.values():  # each distinct one once
            eligible = _judged(partial(handler.eligibility.require_current, conn, ref, act))
            require_stored_activation(conn, eligible.binding, proposal.readable_scopes, tenant_id)
            found.append(eligible)
        return found

    def _record(
        self, conn: Connection, proposal: ChangeProposal, named: Mapping[str, AssertionIdentity],
        accepted: Acceptance, tenant_id: str,
    ) -> tuple[AcceptedAssertion, ...]:  # fmt: skip
        """Write the accepted rows (nothing on a replay), then read the whole group back: complete,
        and under exactly the stated identities."""
        cuts, content = dict(accepted.members), change_content(conn, proposal, self._limits)
        unowned = [c for c in content.others if c not in self._rows]
        require(not unowned, "content_rows_unowned", "unavailable", ", ".join(unowned))
        if not accepted.replayed:
            rests = {c: self._activations(conn, c, content, tenant_id) for c in content.others}
            _require_writable(content, proposal, named, rests)
            references = proposal.references
            provenance = Provenance(
                references["validator_version"].digest, _retention_id(proposal),
                references["lineage_manifest"].id,
            )  # fmt: skip
            stated = _dependencies(conn, proposal, content, named, tenant_id)
            for effect_id, one in content.assertions.items():
                cut = one.scope_id, cuts[one.scope_id]
                write_assertion(conn, named[effect_id], one.body, cut, provenance)
            write_dependencies(conn, stated)
            for category in content.others:
                for item in content.items[category]:
                    cut = item.scope_id, cuts[item.scope_id]
                    self._rows[category].write(conn, item.body, cut, proposal)
        found = read_accepted(conn, tenant_id, accepted.group_id, self._limits) or ()
        require({a.effect_id: a.identity for a in found} == named, "accepted_identities_differ",
                "conflict", accepted.group_id)  # fmt: skip
        for category in content.others:
            rows = self._rows[category]
            rows.require_written(conn, content.items[category], cuts, tenant_id)
        return found

    def _activations(
        self, conn: Connection, category: str, content: ChangeContent, tenant_id: str
    ) -> Sequence[Mapping[str, Any]]:
        """What the owner of the rows says each item rests on: one reference for each."""
        items = [item.body for item in content.items[category]]
        found = self._rows[category].activations(conn, items, tenant_id)
        exact = isinstance(found, (list, tuple)) and len(found) == len(items)
        stated = exact and all(isinstance(ref, Mapping) for ref in found)
        require(stated, "content_activations_malformed", "unavailable", category)
        return found


def _require_writable(
    content: ChangeContent, proposal: ChangeProposal, named: Mapping[str, AssertionIdentity],
    rests: Mapping[str, Sequence[Mapping[str, Any]]] = MappingProxyType({}),
) -> None:  # fmt: skip
    """Refuse a change that its content does not bear out. ``rests``: the activations the content
    of each other category rests on."""
    bodies = {effect_id: one.body for effect_id, one in content.assertions.items()}
    require(set(bodies) == set(named), "identity_set_differs", "invalid",
            "one identity for each proposed effect")  # fmt: skip
    cited = {_name(b["activation_ref"]) for b in bodies.values()}
    cited |= {_name(ref) for refs in rests.values() for ref in refs}
    stated = {_name(r) for r in proposal.effect()["activation_refs"]}
    require(cited == stated, "activation_set_differs", "invalid", "/effect/activation_refs")
    for effect_id, body in bodies.items():  # nobody closes what one would replace
        require(not body["replaces"], "closure_unowned", "unavailable", effect_id)


def _dependencies(
    conn: Connection, proposal: ChangeProposal, content: ChangeContent,
    named: Mapping[str, AssertionIdentity], tenant_id: str,
) -> dict[AssertionIdentity, tuple[Dependency, ...]]:  # fmt: skip
    """What each assertion of the change rests on: its body's references and what the change's
    lineage manifest states of it. The manifest is judged whatever content the change has."""
    lineage = change_lineage(conn, proposal)
    own = {effect_id: (ASSERTION, i.assertion_id, i.version) for effect_id, i in named.items()}
    beside = [(own[effect_id], parent) for effect_id, one in content.assertions.items()
              for parent, *_ in body_dependencies(one.body)]  # fmt: skip
    require_sound(lineage, beside)
    edges = edges_by_child(lineage["edges"])
    stated = {
        named[effect_id]: stated_dependencies(
            named[effect_id], one.body, edges.get(own[effect_id], ()), one.scope_id
        )
        for effect_id, one in content.assertions.items()
    }
    require_claims(conn, tenant_id, lineage["edges"], stated, dict(proposal.input_vector),
                   proposal.readable_scopes)  # fmt: skip
    return stated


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
