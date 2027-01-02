"""Why something accepted is no longer what it was, from the evidence of the change (09 §7.2;
REQ-EVENT-0002; ADR-295).

``cause_of`` says which row of the design's table a change is. It decides by what the evidence
states, never by which record came last. Evidence that does not say enough, says a word nobody
listed, or shows two causes of which neither explains the other is ``Unclassified`` and is held as
if it were the worst: nobody guesses that a source said something, and no milder cause stands in
for a graver one beside it. Two pairs explain each other: a withdrawn record is also missing from
its frame, and what contradicts something accepted does so at the first look too.

A change of our own reading (mapping, codebook, operator, model, ontology, identity) is never a
source event, whatever bytes changed. A first look at a source is its baseline and no event
either. A tenant's own record is a private cause and is never told outside that tenant.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from types import MappingProxyType
from typing import Final, Literal, get_args

Origin = Literal["source", "system_interpretation", "identity", "policy", "body", "none"]
Containment = Literal["barrier_first", "dispute", "hold_affected", "not_required"]


@dataclass(frozen=True, slots=True)
class Trigger:
    """One row of 09 §7.2. ``cause``: the D202 ``RepairPlan`` cause, or ``None`` where the design
    has nothing to repair. ``origin``: whose event it is, if anybody's. ``containment``: what must
    hold before any planning. ``closes``: whether it may close an accepted assertion at all."""

    name: str
    cause: str | None
    origin: Origin
    containment: Containment
    closes: bool
    effect: str


_ROWS: Final = (
    Trigger("baseline", None, "none", "not_required", False,
            "the first look at a source: what it holds is known from now, and nothing happened"),
    Trigger("repeated_observation", None, "none", "not_required", False,
            "an observation is added; no semantic and no business event"),
    Trigger("new_observation", "new_observation", "source", "not_required", False,
            "new supported information proposes new assertions"),
    Trigger("historical_addition", "historical_addition", "source", "not_required", False,
            "the source's date is kept, knowledge begins now; affected time queries recompute"),
    Trigger("source_correction", "source_correction", "source", "hold_affected", True,
            "only the affected assertions close; their descendants recompute, before and after"),
    Trigger("source_retraction", "source_retraction", "source", "hold_affected", True,
            "only the affected assertions close; a withdrawal is not a missing record"),
    Trigger("limited_absence", None, "none", "not_required", False,
            "coverage changes; nothing disappeared, closed, was revoked or repaid"),
    Trigger("view_absence", "new_observation", "source", "not_required", False,
            "a complete frame shows only that the record is not in the named view"),
    Trigger("mapping_change", "mapping_change", "system_interpretation", "hold_affected", True,
            "replayed under the new exact version, as a repair of our reading"),
    Trigger("ontology_migration", "ontology_migration", "system_interpretation", "hold_affected",
            True, "replayed under the new exact version, as a repair of our reading"),
    Trigger("identity_change", "identity_change", "identity", "hold_affected", True,
            "membership, values, relations, aggregates and handles change together or not at all"),
    Trigger("policy_withdrawal", "policy_withdrawal", "policy", "barrier_first", False,
            "the barrier stands first; what was accepted stays what it was, and is not served"),
    Trigger("body_loss", "body_loss", "body", "barrier_first", False,
            "admitted residual metadata stays; no body is rebuilt from a later copy"),
    Trigger("permission_restoration", "permission_restoration", "policy", "not_required", False,
            "a new evaluation of the current head; nothing superseded or erased comes back"),
    Trigger("conflict", "conflict", "source", "dispute", False,
            "the affected conclusion is disputed; the last to arrive does not win"),
)  # fmt: skip
TRIGGERS: Final[Mapping[str, Trigger]] = MappingProxyType({t.name: t for t in _ROWS})

Frame = Literal["complete", "partial", "failed", "view_limited"]
Declared = Literal["correction", "retraction"]
ControlChange = Literal["restricted", "restored", "body_lost"]


@dataclass(frozen=True, slots=True)
class Evidence:
    """What is known of one change. ``None`` in any member: nobody states it.

    ``observed``: a source was read. ``first_look``: nothing of this source frame was accepted
    before. ``same_signature``: it says of the same occurrence what was accepted before.
    ``declared``: the publisher itself says it corrects or withdraws. ``conflicts``: it contradicts
    an accepted assertion that nobody withdrew. ``precedes_known``: it is of an earlier time than
    what was already accepted. ``absent_in``: the record is missing from a frame of this status.
    ``reinterpreted``: the exact kind of our own artifact that changed. ``control``: what changed of
    the permission or the body. ``tenant_id``: whose private record it is."""

    observed: bool = False
    first_look: bool | None = None
    same_signature: bool | None = None
    declared: Declared | None = None
    conflicts: bool | None = None
    precedes_known: bool | None = None
    absent_in: Frame | None = None
    reinterpreted: str | None = None
    control: ControlChange | None = None
    tenant_id: str | None = None


@dataclass(frozen=True, slots=True)
class Classified:
    """``private_to``: the one tenant that may be told of it."""

    trigger: Trigger
    private_to: str | None = None


@dataclass(frozen=True, slots=True)
class Unclassified:
    """The evidence is of no one change: held as the worst until somebody says what it is.
    ``private_to``: the one tenant that may be told of it, all the same."""

    reason: str
    private_to: str | None = None


_CONTROL: Final = {
    "restricted": "policy_withdrawal", "restored": "permission_restoration",
    "body_lost": "body_loss",
}  # fmt: skip
_DECLARED: Final = {"correction": "source_correction", "retraction": "source_retraction"}
# Our own artifacts whose change is another reading, by the kind of their references.
_READINGS: Final[Mapping[str, str]] = MappingProxyType({
    **dict.fromkeys(("SemanticMappingProfile", "MappingProposal", "ApprovedJoinContract",
                     "SemanticRule", "EmissionRule", "TransformRule", "OperatorRegistryVersion",
                     "NativePreservationProfile", "SemanticProgram", "ModelProgramVersion",
                     "ActivationBinding", "F3.CodeMapping"), "mapping_change"),
    **dict.fromkeys(("OntologyVersion", "predicate_revision", "type_revision", "concept_revision",
                     "unit_definition"), "ontology_migration"),
    **dict.fromkeys(("MembershipPlan", "ResolutionPolicy", "entity_anchor"), "identity_change"),
})  # fmt: skip


# What each member of ``Evidence`` may say. A word that nobody listed is no evidence of anything.
_WORDS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType({
    "declared": get_args(Declared), "absent_in": get_args(Frame),
    "control": get_args(ControlChange), "reinterpreted": tuple(_READINGS),
})  # fmt: skip
_COMPARED: Final = ("first_look", "same_signature", "conflicts", "precedes_known")
_OF_A_SOURCE: Final = (*_COMPARED, "declared", "absent_in")


def cause_of(evidence: Evidence) -> Classified | Unclassified:
    """The one row of the table that ``evidence`` shows."""
    problem = _unlisted(evidence)
    found = _row(evidence) if problem is None else problem
    if type(found) is Trigger:
        return Classified(found, evidence.tenant_id)
    return Unclassified(str(found), evidence.tenant_id)


def _unlisted(evidence: Evidence) -> str | None:
    """The member that says something nobody listed."""
    for member in fields(Evidence):
        value, words = getattr(evidence, member.name), _WORDS.get(member.name)
        if member.name == "tenant_id":
            continue
        exact = type(value) is str and value in words if words else type(value) is bool
        if not exact and (value is not None or member.name == "observed"):
            return f"{member.name}_unknown"
    return None


def _row(evidence: Evidence) -> Trigger | str:
    # what only a source can show counts as an observation, whether or not one is stated
    source = evidence.observed or any(getattr(evidence, m) for m in _OF_A_SOURCE)
    stated = [source, evidence.reinterpreted is not None, evidence.control is not None]
    if sum(stated) != 1:
        return "several_causes_stated" if any(stated) else "no_cause_stated"
    if evidence.control is not None:
        return TRIGGERS[_CONTROL[evidence.control]]
    if evidence.reinterpreted is not None:
        return TRIGGERS[_READINGS[evidence.reinterpreted]]
    if not evidence.observed:
        return "observation_not_stated"
    found = _observed(evidence)
    return TRIGGERS.get(found, found)


def _observed(seen: Evidence) -> str:
    """The row, or why there is none."""
    shown = {name for name, holds in (
        ("absence", seen.absent_in is not None), ("declared", seen.declared is not None),
        ("first_look", seen.first_look), ("conflict", seen.conflicts),
        ("repeated", seen.same_signature), ("earlier", seen.precedes_known),
    ) if holds}  # fmt: skip
    if seen.declared is not None and shown <= {"declared", "absence"}:
        return _DECLARED[seen.declared]  # the publisher says why it is gone
    if shown == {"absence"}:
        return "view_absence" if seen.absent_in == "complete" else "limited_absence"
    if shown == {"conflict"} | (shown & {"first_look"}):
        return "conflict"
    if len(shown) > 1:
        return "several_causes_stated"
    if seen.conflicts is None or seen.first_look is None:
        return "observation_not_compared"  # it may contradict what was accepted
    if shown == {"first_look"}:
        return "baseline"
    if seen.same_signature is None:
        return "observation_not_compared"
    if shown == {"repeated"}:
        return "repeated_observation"
    if seen.precedes_known is None:
        return "observation_not_compared"
    return "historical_addition" if shown else "new_observation"


__all__ = ["TRIGGERS", "Classified", "Evidence", "Trigger", "Unclassified", "cause_of"]
