"""The immutable plan of a repair and the records that only this package may store (ADR-301).

A planner states a ``RepairPlan`` (RES04C builds the whole of one). ``checked_plan`` judges what it
says of the run, and ``store_plan`` keeps it with its containment record. The kinds ``RepairPlan``,
``RepairContainment`` and ``RepairTransition`` are reserved to this package's producer seal, so no
other module can put a plan under a run.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import plain_copy, producer_seal, store_artifact
from engine.causal_lineage import TRIGGERS, root_problem
from engine.codec import CodecError, VersionRef, encode, owner_digest
from engine.schemas import D201, D202
from engine.use_policy import thaw

from .containment import CONTAINMENT_KIND, NODES_MAX, OCTETS_MAX, Installed, installed
from .obligations import Key, leaves_room, planned_actions
from .records import (
    ACTIONS_MAX,
    EVIDENCE_MAX,
    STEP_OCTETS,
    TOLD_MAX,
    Actor,
    Connection,
    Doc,
    conforming,
    identifier,
    reference,
    refuse,
    require,
    told_octets,
)

PLAN_KIND: Final = "RepairPlan"
TRANSITION_KIND: Final = "RepairTransition"
PRODUCER: Final = "repair runs"
ACTION_ROOM: Final = 2048  # what work adds to one action: who has it, what comes next, evidence
RUN_ROOM: Final = 1 << 16  # the run and its last transition, as they usually are
OUTBOX_ROOM: Final = 1 << 17  # a run with every outbox that one receipt can have
_SCHEMAS: Final = {PLAN_KIND: D202, TRANSITION_KIND: D202, CONTAINMENT_KIND: D201}


@dataclass(frozen=True, slots=True)
class NewPlan:
    """A sealed plan and the sealed containment record that it names."""

    plan: Doc = field(repr=False)
    containment: Doc = field(repr=False)


@dataclass(frozen=True, slots=True)
class Plan:
    """A plan that was judged, with what it installs and declares."""

    body: Doc = field(repr=False)
    ref: VersionRef
    held: Installed = field(repr=False)
    record: Doc = field(repr=False)  # the containment record itself
    actions: Mapping[Key, Doc] = field(repr=False)

    @property
    def required(self) -> int:
        return int(self.body["required_effect_count"])

    @property
    def base(self) -> Mapping[str, int]:
        """As the plan names it: the record of a whole scope may have none (``checked_plan``)."""
        return {c["scope_id"]: c["sequence"] for c in self.body["base_snapshot"]}

    def reads_as_late_as(self, before: Plan) -> bool:
        """Whether its base has every scope of the base of ``before``, and none at an older
        commit."""
        return all(self.base.get(scope, -1) >= last for scope, last in before.base.items())


def seal(body: Mapping[str, Any], kind: str, name: str, version: str = "1") -> dict[str, Any]:
    """``body`` as the logical artifact ``name`` at ``version``, with its digest."""
    for part, text in (("artifact_id", name), ("version", version)):
        identifier(part, text)
    record: dict[str, Any] = thaw(body)
    record["artifact"] = {"kind": kind, "id": name, "version": version, "digest": "0" * 64}
    record["artifact"]["digest"] = digest_of(record)
    return record


def digest_of(record: Doc) -> str:
    try:
        return owner_digest("logical-artifact/1", dict(record)).hex
    except CodecError:
        raise refuse("repair_record_malformed", "invalid", "not plain JSON") from None


def _octets(record: Doc) -> int:
    try:
        return len(encode(dict(record)))
    except CodecError:
        raise refuse("repair_record_malformed", "invalid", "not plain JSON") from None


def sealed_ref(record: Any, kind: str) -> VersionRef:
    """The reference of a sealed record of ``kind`` that one row can hold."""
    require(isinstance(record, Mapping), "repair_record_malformed", "invalid", kind)
    ref = reference(record.get("artifact"), "repair_record_malformed")
    sound = ref.kind == kind and digest_of(record) == ref.digest
    require(sound, "repair_record_digest", "invalid", f"not a sealed {kind}")
    require(_octets(record) <= OCTETS_MAX, "repair_record_too_large", "invalid", kind)
    identifier("artifact_id", ref.id)
    identifier("version", ref.version)
    return ref


def _listed(value: Any, most: int, what: str) -> list[Any]:
    """``value``, a list within the bound. The schema judges what is no list at all."""
    sized = isinstance(value, list | tuple)
    require(not sized or len(value) <= most, "plan_too_large", "invalid", what)
    return list(value) if sized else []


def _bounded(new: NewPlan) -> None:
    """The number of everything that a plan and its containment list, before either is copied."""
    plan = new.plan if isinstance(new.plan, Mapping) else {}
    record = new.containment if isinstance(new.containment, Mapping) else {}
    _listed(plan.get("base_snapshot"), NODES_MAX, "base_snapshot")
    named = 0
    for action in _listed(plan.get("obligations"), ACTIONS_MAX, "obligations"):
        for member in ("target_refs", "evidence_refs"):
            stated = action.get(member) if isinstance(action, Mapping) else None
            named += len(_listed(stated, EVIDENCE_MAX, member))
    # An exact reference has a digest of 64 octets, so more than this never fit one record.
    require(named <= OCTETS_MAX // 64, "plan_too_large", "invalid", "references")
    for member in ("base", "roots", "held", "clear", "scopes"):
        _listed(record.get(member), NODES_MAX, member)


def checked_plan(new: NewPlan) -> Plan:
    """The plan, or the refusal of one that contradicts its own containment or leaves a layer
    without a declared action."""
    if type(new) is not NewPlan:
        raise refuse("plan_malformed", "invalid", "not a NewPlan")
    _bounded(new)
    record = plain_copy(new.containment, "containment_malformed")
    copy = plain_copy(new.plan, "plan_malformed")
    for body, kind in ((copy, PLAN_KIND), (record, CONTAINMENT_KIND)):
        fits = _octets(body) <= OCTETS_MAX
        require(fits, "repair_record_too_large", "invalid", kind)
    plan = conforming(copy, PLAN_KIND, "plan_malformed")
    ref, held_ref = sealed_ref(plan, PLAN_KIND), sealed_ref(record, CONTAINMENT_KIND)
    held = installed(record)
    for root in held.roots:  # the graph refuses every question about one that it cannot name
        if (problem := root_problem(root)) is not None:
            raise refuse(problem, "invalid", "/roots")
    require(reference(plan["affected_scope_ref"]) == held_ref, "plan_containment_differs",
            "invalid", "/affected_scope_ref")  # fmt: skip
    if held.trigger is not None:
        cause = TRIGGERS[held.trigger].cause
        require(cause is not None, "nothing_to_repair", "invalid", held.trigger)
        require(plan["cause"] == cause, "plan_cause_differs", "invalid", "/cause")
    base = {c["scope_id"]: c["sequence"] for c in plan["base_snapshot"]}
    require(base == held.base or (held.whole and not held.base), "plan_base_differs", "invalid",
            "/base_snapshot")  # fmt: skip
    require(held.impact_complete or not plan["impact_complete"], "impact_overstated", "invalid",
            "/impact_complete")  # fmt: skip
    actions = planned_actions(plan)
    whole = {layer for (layer, _), a in actions.items() if a["scope_ref"] == held_ref.to_json()}
    bare = sorted({layer for layer, _ in actions} - whole)
    require(not bare, "layer_scope_uncovered", "invalid", ", ".join(bare))
    return Plan(plan, ref, held, record, actions)


def require_tellable(plan: Plan) -> None:
    """One answer can hold the plan with its run and its actions, and each open action leaves room
    for what settles it. Counted: the plan, each of its actions once more with room for what
    becomes of it, and the run. And without the actions, which are read in pages too, the plan
    always fits beside the longest step. It is asked for people only (ADR-360)."""
    full = sorted(k for k, a in plan.actions.items() if not leaves_room(a))
    require(not full, "action_evidence_full", "invalid", str(full[:3]))
    body = told_octets(plan.body)
    actions = sum(told_octets(dict(a)) + ACTION_ROOM for a in plan.actions.values())
    fits = body + actions + RUN_ROOM <= TOLD_MAX and body + STEP_OCTETS + OUTBOX_ROOM <= TOLD_MAX
    require(fits, "plan_cannot_be_told", "invalid", "/obligations")


Store = Callable[[Connection, Actor, str, Doc, datetime], VersionRef]


def _writer() -> Store:
    """The one insert path of the reserved kinds, holding the producer's seal in its closure."""
    own = producer_seal(PRODUCER)

    def store(
        conn: Connection, actor: Actor, scope_id: str, record: Doc, now: datetime
    ) -> VersionRef:
        """Store ``record``, or find exactly it stored before in this scope."""
        kind = str(record["artifact"]["kind"])
        ref = sealed_ref(record, kind)
        found = conn.execute(
            b"SELECT digest FROM engine_p2.artifact_version WHERE scope_id = %s AND kind = %s"
            b" AND artifact_id = %s AND version = %s",
            (scope_id, kind, ref.id, ref.version),
        ).fetchone()
        if found is not None:
            require(found[0] == ref.digest, "repair_record_conflict", "conflict", kind)
            return ref
        return store_artifact(
            conn, scope_id, record, producer=own, producer_ref=actor.producer.to_json(),
            retention_ref=actor.retention_ref, recorded_at=now, schema=_SCHEMAS[kind],
        )  # fmt: skip

    return store


store_record: Final = _writer()

__all__ = [
    "PLAN_KIND",
    "PRODUCER",
    "TRANSITION_KIND",
    "NewPlan",
    "Plan",
    "checked_plan",
    "digest_of",
    "require_tellable",
    "seal",
    "sealed_ref",
    "store_record",
]
