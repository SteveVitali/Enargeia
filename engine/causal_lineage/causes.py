"""Why something accepted is no longer what it was, from the evidence of the change (09 §7.2;
REQ-EVENT-0002; ADR-295).

``cause_of`` says which row of the design's table a change is. It decides by what the evidence
states, never by which record came last. What the evidence does not state is ``Unclassified`` and
is held as if it were the worst: nobody guesses that a source said something.

A change of our own reading (mapping, codebook, operator, model, ontology, identity) is never a
source event, whatever bytes changed. A first look at a source is its baseline and no event
either. A tenant's own record is a private cause and is never told outside that tenant.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal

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
    """The evidence is of no one change: held as the worst until somebody says what it is."""

    reason: str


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


def cause_of(evidence: Evidence) -> Classified | Unclassified:
    """The one row of the table that ``evidence`` shows."""
    stated = [evidence.observed, evidence.reinterpreted is not None, evidence.control is not None]
    if sum(stated) != 1:
        return Unclassified("no_cause_stated" if not any(stated) else "several_causes_stated")
    if evidence.control is not None:
        found, unknown = _CONTROL.get(evidence.control), "control_change_unknown"
    elif evidence.reinterpreted is not None:
        found, unknown = _READINGS.get(evidence.reinterpreted), "artifact_kind_unknown"
    else:
        found, unknown = _observed(evidence), "observation_not_compared"
    if found is None:
        return Unclassified(unknown)
    return Classified(TRIGGERS[found], evidence.tenant_id)


def _observed(seen: Evidence) -> str | None:
    if seen.absent_in is not None:
        return "view_absence" if seen.absent_in == "complete" else "limited_absence"
    if seen.declared is not None:
        return _DECLARED[seen.declared]
    if seen.first_look is not False:
        return None if seen.first_look is None else "baseline"
    if seen.same_signature is None or seen.conflicts is None:
        return None
    if seen.same_signature:
        return "repeated_observation"
    if seen.conflicts:
        return "conflict"
    if seen.precedes_known is None:
        return None
    return "historical_addition" if seen.precedes_known else "new_observation"


__all__ = ["TRIGGERS", "Classified", "Evidence", "Trigger", "Unclassified", "cause_of"]
