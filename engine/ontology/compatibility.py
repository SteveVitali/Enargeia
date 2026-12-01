"""Compatibility between module versions, typed consumer incompatibility and version-pinned
count frames (charter §4.1).

``classify(base, candidate)`` compares two versions of one module signature by signature:

* ``initial``: there is no base;
* ``compatible``: only additions (new types, new predicates, new horizon families);
* ``breaking``: a removed type or predicate, or any changed meaning of an existing one: its
  definition, grain (identity policy), parent types, endpoint types, literal type, cardinality,
  temporal policy or evidence requirement, a removed family, or a changed dependency set.

A breaking change is never silent: it needs an exact ``BreakingMigration`` declaration
(``declaration_problem``), checked against the version it supersedes.

``check_consumer`` answers a consumer that declares the exact module version and predicates it
was built against: compatible (possibly through a compatible later version, the ``bridge``) or a
typed ``Incompatibility`` (unknown or inactive module, suspended, retired, breaking change since,
unsupported predicate). ``resolve_frame`` and ``frame_count`` pin a count to exact module versions,
predicates and one grain, so registering or activating another module never changes an earlier
frame's count, and a grain change cannot be counted under the old frame.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Final

from .signatures import (
    ContractRef,
    ModuleVersion,
    PredicateSignature,
    Problem,
    TypeSignature,
    version_ref,
)
from .vocabulary import BREAKING_MIGRATION, COMPATIBLE_ADDITION, INITIAL_VERSION

INITIAL: Final = "initial"
COMPATIBLE: Final = "compatible"
BREAKING: Final = "breaking"


@dataclass(frozen=True, slots=True)
class Change:
    """One signature difference: what changed and whether it breaks consumers."""

    subject: str
    change: str
    breaking: bool


@dataclass(frozen=True, slots=True)
class Compatibility:
    classification: str
    changes: tuple[Change, ...]


def _type_meaning(t: TypeSignature) -> tuple[object, ...]:
    return (t.definition, t.identity_policy_ref, frozenset(t.parent_type_refs))


def _predicate_meaning(p: PredicateSignature) -> tuple[object, ...]:
    return (
        p.definition,
        p.subject_type_ref,
        p.object_type_ref,
        p.literal_type,
        p.cardinality,
        p.temporal_policy_ref,
        p.evidence_requirement_ref,
    )


def classify(base: ModuleVersion | None, candidate: ModuleVersion) -> Compatibility:
    """The compatibility of ``candidate`` with the version it would supersede (``base``)."""
    if base is None:
        return Compatibility(INITIAL, ())
    changes: list[Change] = []
    old_types = {t.type_id: t for t in base.type_signatures}
    new_types = {t.type_id: t for t in candidate.type_signatures}
    for type_id in sorted(old_types.keys() | new_types.keys()):
        old, new = old_types.get(type_id), new_types.get(type_id)
        if new is None:
            changes.append(Change(f"type {type_id}", "removed", True))
        elif old is None:
            changes.append(Change(f"type {type_id}", "added", False))
        elif old.identity_policy_ref != new.identity_policy_ref:
            changes.append(Change(f"type {type_id}", "grain_changed", True))
        elif _type_meaning(old) != _type_meaning(new):
            changes.append(Change(f"type {type_id}", "meaning_changed", True))
    old_predicates = {p.predicate_id: p for p in base.predicate_signatures}
    new_predicates = {p.predicate_id: p for p in candidate.predicate_signatures}
    for predicate_id in sorted(old_predicates.keys() | new_predicates.keys()):
        was, now = old_predicates.get(predicate_id), new_predicates.get(predicate_id)
        if now is None:
            changes.append(Change(f"predicate {predicate_id}", "removed", True))
        elif was is None:
            changes.append(Change(f"predicate {predicate_id}", "added", False))
        elif _predicate_meaning(was) != _predicate_meaning(now):
            changes.append(Change(f"predicate {predicate_id}", "signature_changed", True))
    for horizon in sorted(set(base.horizon_ids) - set(candidate.horizon_ids)):
        changes.append(Change(f"family {horizon}", "removed", True))
    for horizon in sorted(set(candidate.horizon_ids) - set(base.horizon_ids)):
        changes.append(Change(f"family {horizon}", "added", False))
    if set(base.dependency_refs) != set(candidate.dependency_refs):
        changes.append(Change("dependencies", "changed", True))
    kind = BREAKING if any(c.breaking for c in changes) else COMPATIBLE
    return Compatibility(kind, tuple(changes))


def declaration_problem(compatibility: Compatibility, candidate: ModuleVersion) -> Problem | None:
    """The refusal when ``candidate``'s compatibility declaration does not cover its actual
    classification against the version it supersedes (``None``: covered)."""
    declared = candidate.compatibility_plan_ref.kind
    pointer = "/compatibility_plan_ref"
    if compatibility.classification == INITIAL:
        return None if declared == INITIAL_VERSION else Problem(pointer, "initial_declaration")
    if declared == INITIAL_VERSION:
        return Problem(pointer, "initial_declaration_on_revision")
    if compatibility.classification == BREAKING and declared != BREAKING_MIGRATION:
        return Problem(pointer, "undeclared_breaking_change")
    if declared not in (COMPATIBLE_ADDITION, BREAKING_MIGRATION):
        return Problem(pointer, "compatibility_plan_kind")
    return None


# --- consumers --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ConsumerRequirement:
    """What a consumer was built against: one exact module version and the predicates it uses."""

    module_id: str
    version: str
    digest: str
    predicate_ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class Incompatibility:
    """A typed refusal of a consumer: never a silent upgrade or cast."""

    code: str
    module_id: str
    detail: str


@dataclass(frozen=True, slots=True)
class ConsumerFit:
    """A compatible consumer, served by ``active`` (its own version or a compatible bridge)."""

    active: ContractRef
    bridged: bool


def check_consumer(
    requirement: ConsumerRequirement,
    states: Mapping[str, str],
    versions: Mapping[tuple[str, str], tuple[str, ModuleVersion]],
    active: Mapping[str, tuple[str, ModuleVersion]],
) -> ConsumerFit | Incompatibility:
    """Whether the module registry can serve ``requirement``. ``states`` maps module ids to their
    lifecycle, ``versions`` (module, version) to (digest, version), ``active`` module ids to their
    active (digest, version)."""
    module_id = requirement.module_id
    state = states.get(module_id)
    built = versions.get((module_id, requirement.version))
    if state is None or built is None or built[0] != requirement.digest:
        return Incompatibility("module_unknown", module_id, "no such registered version")
    if state == "retired":
        return Incompatibility("module_retired", module_id, "the module is retired")
    current = active.get(module_id)
    if current is None:
        code = "module_suspended" if state == "suspended" else "module_not_active"
        return Incompatibility(code, module_id, f"no active version ({state})")
    digest, serving = current
    missing = sorted(
        requirement.predicate_ids - {p.predicate_id for p in built[1].predicate_signatures}
    )
    if missing:
        return Incompatibility("predicate_unsupported", module_id, ", ".join(missing))
    if serving.version != requirement.version:
        compatibility = classify(built[1], serving)
        touched = [
            c
            for c in compatibility.changes
            if c.breaking
            and (
                not c.subject.startswith("predicate ")
                or c.subject.removeprefix("predicate ") in requirement.predicate_ids
            )
        ]
        if touched:
            return Incompatibility(
                "breaking_change", module_id, "; ".join(f"{c.subject} {c.change}" for c in touched)
            )
    return ConsumerFit(version_ref(serving, digest), serving.version != requirement.version)


# --- count frames -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Frame:
    """A count frame: exact module versions, the predicates counted and the counted grain."""

    module_refs: frozenset[ContractRef]
    predicate_ids: frozenset[str]
    grain: ContractRef


@dataclass(frozen=True, slots=True)
class CountedAssertion:
    """What a count needs of one assertion: its exact module version, predicate and the grain
    of its subject."""

    module_ref: ContractRef
    predicate_id: str
    subject_id: str
    grain: ContractRef


def resolve_frame(frame: Frame, registered: Iterable[ContractRef]) -> frozenset[ContractRef]:
    """The frame's exact module versions that are registered (an unregistered one never counts,
    and no other version ever joins the frame)."""
    known = set(registered)
    return frozenset(ref for ref in frame.module_refs if ref in known)


def frame_count(frame: Frame, assertions: Iterable[CountedAssertion]) -> Mapping[str, int]:
    """Distinct subjects per counted grain in ``frame``: only assertions of the frame's exact
    versions and predicates whose subject grain is the frame's grain (the grain is part of the
    answer, never a default ``COUNT(*)``)."""
    subjects: Counter[str] = Counter()
    seen: set[str] = set()
    for a in assertions:
        if (
            a.module_ref in frame.module_refs
            and a.predicate_id in frame.predicate_ids
            and a.grain == frame.grain
            and a.subject_id not in seen
        ):
            seen.add(a.subject_id)
            subjects[frame.grain.id] += 1
    return dict(subjects)
