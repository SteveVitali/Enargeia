"""The D201 ``CanonicalChangeProposal`` version 2: decoded, fingerprint-verified and checked for its
exact participant set before any lock or lookup.

A proposal has three parts (D201 §4.5): the immutable ``effect`` (group, original root, effect
key, owning and read scopes, input vector, expected heads, native batches, activation and
content/allocation/impact/lineage/validator references, requested operation), its stable
``fingerprint`` (``canonical-change/2`` over exactly the effect, computed by the one codec) and
the refreshed ``attempt`` (one participant per owning scope with its job, fence, cancellation
scope/generation and current-use bindings, and the read-scope bindings).

``decode_proposal`` refuses, in this order and before anything else happens:

1. a body that is not schema-valid against the registered D201 ``CanonicalChangeProposal``
   (the one schema validator, pinned D201 digest): ``proposal_shape``;
2. an effect whose set-valued members are not in their canonical order (unique scopes in
   ascending ``scope_id`` order; verification never repairs an existing payload):
   ``noncanonical_order``;
3. a fingerprint that is not the effect's ``canonical-change/2`` digest:
   ``fingerprint_mismatch`` (fingerprint verification precedes every lookup);
4. a participant set that is not exactly one participant per owning scope with distinct jobs
   (a duplicate A and a missing B are refused here, schema alone does not prove it):
   ``participant_set``; participants not in ascending ``scope_id`` order:
   ``participant_order``;
5. expected heads that repeat an object, name a scope the change neither owns nor reads, or
   pair a null version with a non-zero revision (or a version with revision 0):
   ``expected_heads``; an input vector whose scopes are not exactly the owning and read scopes
   (a cut the change neither owns nor reads would be consumed without that scope's lock,
   current control, barrier and read policy, ADR-164 §1): ``input_vector_scope``; identifiers
   the derived member identities cannot hold: ``identifier_too_long``.

A string (or member name) holding a NUL is refused right after the schema (``nul_character``,
with its pointers): no stored text can hold one.

Schema conformance does not establish current authorization, correct ownership, digest validity
of the referenced bodies or complete partitions (D201 x-semantic-rules/30): the transaction checks
those itself, and it re-decodes every proposal it is handed (``redecode``), so a value built or
changed any other way (``dataclasses.replace``) is never accepted as decoded.

Derived identities are unambiguous: each component (the group and scope IDs) is escaped
(``%`` as ``%25``, ``-`` as ``%2D``, ``:`` as ``%3A``) before it is joined, so two different
``(group, scope)`` pairs never derive the same identity (an ID without those characters is
unchanged: ``outbox-G2-A``, ``G2:A`` as the D201 fixtures).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final, NamedTuple

from engine.codec import (
    D201_CONTRACTS_SHA256,
    D201_SCHEMA_ID,
    CodecError,
    SubjectError,
    VersionRef,
    encode,
    escape,
    owner_digest,
)
from engine.schemas import InstanceError, schema_validator

from .refusals import CommitRefusal

PROPOSAL_DEFINITION: Final = "/$defs/CanonicalChangeProposal"
FINGERPRINT_PROFILE: Final = "canonical-change/2"
# The effect's referenced artifacts, by the role the transaction resolves them in.
REFERENCE_ROLES: Final = (
    "proposed_content_manifest",
    "allocation_manifest_ref",
    "impact_manifest",
    "lineage_manifest",
    "validator_version",
)
_MAX_ID_OCTETS: Final = 512  # engine_p2.id


@dataclass(frozen=True, slots=True)
class Participant:
    """One owning scope's participant attempt: its actual job, fence and cancellation."""

    scope_id: str
    job_id: str
    fence: int
    cancellation_scope_id: str
    cancellation_generation: int
    bindings: tuple[Mapping[str, Any], ...] = field(repr=False)

    @property
    def acts(self) -> frozenset[str]:
        return frozenset(str(b["gate_act"]) for b in self.bindings)


@dataclass(frozen=True, slots=True)
class ExpectedHead:
    """One expected canonical head; ``version`` ``None`` with ``revision`` 0 expects no head."""

    scope_id: str
    kind: str
    object_id: str
    version: str | None
    revision: int

    @property
    def key(self) -> tuple[str, str, str]:
        return self.scope_id, self.kind, self.object_id


@dataclass(frozen=True, slots=True)
class ChangeProposal:
    """A decoded, fingerprint-verified proposal (see the module docstring)."""

    _body: Mapping[str, Any] = field(repr=False)
    fingerprint: str
    group_id: str
    root_budget_id: str
    effect_key: str
    owning_scopes: tuple[str, ...]
    read_scopes: tuple[str, ...]
    input_vector: tuple[tuple[str, int], ...]
    expected_heads: tuple[ExpectedHead, ...]
    references: Mapping[str, VersionRef]
    requested_operation: str
    attempt_id: str
    participants: tuple[Participant, ...]
    read_bindings: tuple[Mapping[str, Any], ...] = field(repr=False)

    def body(self) -> dict[str, Any]:
        """A deep copy of the whole proposal as submitted."""
        return copy.deepcopy(dict(self._body))

    def effect(self) -> dict[str, Any]:
        return copy.deepcopy(dict(self._body["effect"]))

    def attempt(self) -> dict[str, Any]:
        return copy.deepcopy(dict(self._body["attempt"]))

    @property
    def read_only_scopes(self) -> tuple[str, ...]:
        owning = set(self.owning_scopes)
        return tuple(s for s in self.read_scopes if s not in owning)

    @property
    def readable_scopes(self) -> tuple[str, ...]:
        """The owning and read scopes, ascending: exactly the input vector's scopes, and the only
        scopes whose artifacts the change may resolve."""
        return tuple(sorted(set(self.owning_scopes) | set(self.read_scopes)))

    def participant_effect_key(self, scope_id: str) -> str:
        """The member's own effect key (``<group>:<scope>``, as the D201 receipt fixture; each
        component escaped, module docstring)."""
        return derived_identifiers(self.group_id, scope_id).participant_effect_key

    def change_set_id(self, scope_id: str) -> str:
        """The member's change set (``<group>-<scope>``, the D201 trace's identities)."""
        return derived_identifiers(self.group_id, scope_id).change_set_id

    def outbox_id(self, scope_id: str) -> str:
        """The member's publish outbox (``outbox-<group>-<scope>``)."""
        return derived_identifiers(self.group_id, scope_id).outbox_id

    def commit_id(self, scope_id: str) -> str:
        """The member's commit point identity (``canonical-commit:<group>:<scope>``)."""
        return derived_identifiers(self.group_id, scope_id).commit_id


def _component(value: str) -> str:
    """One identity component with the separators escaped (``%`` first, so it is injective)."""
    return value.replace("%", "%25").replace("-", "%2D").replace(":", "%3A")


class MemberIdentities(NamedTuple):
    """The identities one member derives; the one spelling of each (decoding bounds them, the
    transaction writes them)."""

    participant_effect_key: str
    change_set_id: str
    outbox_id: str
    commit_id: str


def derived_identifiers(group_id: str, scope_id: str) -> MemberIdentities:
    """Every identity a member of ``group_id`` in ``scope_id`` derives."""
    group, scope = _component(group_id), _component(scope_id)
    return MemberIdentities(
        participant_effect_key=f"{group}:{scope}",
        change_set_id=f"{group}-{scope}",
        outbox_id=f"outbox-{group}-{scope}",
        commit_id=f"canonical-commit:{group}:{scope}",
    )


def _nul_pointers(value: Any, pointer: str = "") -> list[str]:
    """The JSON pointers of every string or member name holding a NUL."""
    if isinstance(value, str):
        return [pointer] if "\x00" in value else []
    if isinstance(value, dict):
        found: list[str] = []
        for key, item in value.items():
            at = f"{pointer}/{escape(str(key))}"
            if "\x00" in str(key):
                found.append(at)
            found += _nul_pointers(item, at)
        return found
    if isinstance(value, list):
        return [p for i, item in enumerate(value) for p in _nul_pointers(item, f"{pointer}/{i}")]
    return []


def allocation_key(category: str, identity: Any) -> str:
    """The exact allocation key: the UTF-8 string of the codec's canonical ``[category, identity]``
    (D201 §4.5; not a hash)."""
    return encode([category, identity]).decode("utf-8")


def _octets(value: str) -> int:
    return len(value.encode("utf-8"))


def decode_proposal(plain: object) -> ChangeProposal:
    """The decoded proposal, or ``CommitRefusal`` (module docstring, in that order)."""
    try:
        result = schema_validator().validate(
            plain, D201_SCHEMA_ID, PROPOSAL_DEFINITION, version="1", digest=D201_CONTRACTS_SHA256
        )
    except InstanceError:
        raise CommitRefusal("proposal_shape", "invalid", "not a plain JSON value") from None
    if not result.valid:
        pointers = tuple(sorted(result.instance_paths()))
        raise CommitRefusal("proposal_shape", "invalid", "schema-invalid", pointers=pointers)
    if type(plain) is not dict:  # unreachable for a schema-valid proposal; never trusted
        raise CommitRefusal("proposal_shape", "invalid", "not an object")
    nul = _nul_pointers(plain)
    if nul:
        raise CommitRefusal("nul_character", "invalid", "text holds a NUL", pointers=tuple(nul))
    body = copy.deepcopy(plain)
    try:
        computed = owner_digest(FINGERPRINT_PROFILE, body).hex
    except (CodecError, SubjectError) as error:
        raise CommitRefusal("noncanonical_order", "invalid", str(error)) from None
    if computed != body["fingerprint"]:
        raise CommitRefusal("fingerprint_mismatch", "invalid", "not the effect's digest")
    effect, attempt = body["effect"], body["attempt"]
    owning = tuple(effect["owning_scope_ids"])
    reading = tuple(effect["read_scope_ids"])
    participants = tuple(
        Participant(
            p["scope_id"],
            p["job_id"],
            p["fence"],
            p["cancellation_scope_id"],
            p["cancellation_generation"],
            tuple(p["current_policy_bindings"]),
        )
        for p in attempt["participants"]
    )
    scopes = [p.scope_id for p in participants]
    if (
        len(set(scopes)) != len(scopes)
        or set(scopes) != set(owning)
        or len({p.job_id for p in participants}) != len(participants)
    ):
        raise CommitRefusal(
            "participant_set", "invalid", "exactly one participant job per owning scope"
        )
    if scopes != sorted(scopes):
        raise CommitRefusal("participant_order", "invalid", "participants sort by scope_id")
    heads = tuple(
        ExpectedHead(h["scope_id"], h["kind"], h["object_id"], h["version"], h["revision"])
        for h in effect["expected_heads"]
    )
    known = set(owning) | set(reading)
    if (
        len({h.key for h in heads}) != len(heads)
        or any(h.scope_id not in known for h in heads)
        or any((h.version is None) != (h.revision == 0) for h in heads)
    ):
        raise CommitRefusal("expected_heads", "invalid", "repeated, foreign or malformed head")
    vector = tuple((c["scope_id"], c["sequence"]) for c in effect["input_vector"])
    if {scope for scope, _ in vector} != known:
        raise CommitRefusal(
            "input_vector_scope", "invalid", "cuts of exactly the owning and read scopes",
            pointers=("/effect/input_vector",),
        )  # fmt: skip
    group = effect["group_id"]
    longest = max(_octets(i) for s in owning for i in derived_identifiers(group, s))
    if longest > _MAX_ID_OCTETS or _octets(f"receipt:{group}") > _MAX_ID_OCTETS:
        raise CommitRefusal("identifier_too_long", "invalid", "group id too long for members")
    references = {role: VersionRef.from_json(effect[role]) for role in REFERENCE_ROLES}
    return ChangeProposal(
        _body=body,
        fingerprint=computed,
        group_id=group,
        root_budget_id=effect["root_budget_id"],
        effect_key=effect["effect_key"],
        owning_scopes=owning,
        read_scopes=reading,
        input_vector=vector,
        expected_heads=heads,
        references=MappingProxyType(references),
        requested_operation=effect["requested_operation"],
        attempt_id=attempt["attempt_id"],
        participants=participants,
        read_bindings=tuple(attempt["read_policy_bindings"]),
    )


def redecode(proposal: object) -> ChangeProposal:
    """A fresh decoding of ``proposal``'s own body, refused unless ``proposal`` is exactly that
    decoding (a value built or changed without ``decode_proposal`` is ``proposal_shape``). The
    caller's object is never used again, so nothing that holds it changes what is checked."""
    if type(proposal) is not ChangeProposal:
        raise CommitRefusal("proposal_shape", "invalid", "decode the proposal first")
    fresh = decode_proposal(proposal.body())
    if fresh != proposal:
        raise CommitRefusal("proposal_shape", "invalid", "not the decoding of its own body")
    return fresh
