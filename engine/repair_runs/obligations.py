"""The declared actions of a repair over the twelve layers, and what each of their states takes
(09 §7.3 step 8; D202 ``RepairObligation``; ADR-303).

A state is said by whoever works on the layer. An unsettled one is only a statement and is kept as
one. A settled one closes a duty, so the owner of the layer must say the same of the same action
now (``LayerOwner``); nobody else's word closes it, and this module supplies none.

An external copy (P01's source and P08's recipients, as F6 has them) is nobody's to erase. It may
end ``uncontrolled``; P08 is ``completed`` only by an actual notice or repair.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any, Final

from engine.codec import escape
from engine.provenance import CONTROLLED_LAYERS, LAYER_IDS

from .records import (
    ACTION_OCTETS,
    ACTIONS_MAX,
    EVIDENCE_MAX,
    Doc,
    conforming,
    identifier,
    refuse,
    require,
    told_octets,
)

LAYERS: Final = tuple(layer[:3] for layer in LAYER_IDS)
CONTROLLED: Final = frozenset(layer[:3] for layer in CONTROLLED_LAYERS)
RECIPIENTS: Final = "P08"
SETTLED: Final = frozenset({"completed", "restricted_retained", "uncontrolled", "not_applicable"})
# What a plan may say of an action before anybody worked on it.
PLANNED: Final = frozenset({"pending", "requires_decision", "unavailable", "not_applicable"})
Key = tuple[str, str]  # layer, action_id
# Evidence is never dropped, so an open action keeps room for what will settle it: this many
# references, and as many octets as they may take (ADR-358).
SETTLING_ROOM: Final = 16
SETTLING_OCTETS: Final = 1 << 15
LACKS_MAX: Final = 20  # places that one refusal names

# What each state needs beside the shape: its evidence, its next action, its basis, its end.
_EVIDENCE: Final = SETTLED | {"failed"}
_NEXT: Final = frozenset({"pending", "running", "failed", "requires_decision", "unavailable"})
_BASIS: Final = frozenset({"restricted_retained"})
_WHY: Final[Mapping[str, str]] = MappingProxyType({
    "evidence": "action_without_evidence", "next": "action_without_next_action",
    "basis": "retention_without_basis", "end": "action_end_misstated",
    "control": "controlled_copy_called_uncontrolled",
})  # fmt: skip


def key_of(action: Doc) -> Key:
    return str(action["layer"]), str(action["action_id"])


def problem(action: Doc) -> str | None:
    """What the state of a well-formed action lacks."""
    state = action["state"]
    if state in _EVIDENCE and not action["evidence_refs"]:
        return _WHY["evidence"]
    if state in _NEXT and action["next_action"] is None:
        return _WHY["next"]
    if state in _BASIS and action["basis_ref"] is None:
        return _WHY["basis"]
    if (state == "completed") != (action["completed_at"] is not None):
        return _WHY["end"]
    if state == "uncontrolled" and action["layer"] in CONTROLLED:
        return _WHY["control"]
    return None


def require_action(body: Any) -> dict[str, Any]:
    """``body``, one sound D202 ``RepairObligation`` within the bounds."""
    for member in ("target_refs", "evidence_refs"):
        listed = body.get(member) if isinstance(body, Mapping) else None
        require(isinstance(listed, list) and len(listed) <= EVIDENCE_MAX, "action_too_large",
                "invalid", member)  # fmt: skip
    action = conforming(body, "RepairObligation", "action_malformed")
    identifier("action_id", action["action_id"])
    lacking = problem(action)
    if lacking is not None:
        raise refuse(lacking, "invalid", f"{action['layer']} {action['action_id']}")
    return action


def planned_actions(plan: Doc) -> dict[Key, dict[str, Any]]:
    """The actions that a plan declares: every layer at least once, none twice, and none said to
    have been worked on."""
    listed = plan["obligations"]
    require(len(listed) <= ACTIONS_MAX, "plan_too_large", "invalid", "obligations")
    actions = {key_of(a): require_action(a) for a in listed}
    require(len(actions) == len(listed), "action_repeated", "invalid", "obligations")
    require(plan["required_effect_count"] == len(actions), "effect_count_differs", "invalid",
            "/required_effect_count")  # fmt: skip
    missing = sorted(set(LAYERS) - {layer for layer, _ in actions})
    require(not missing, "layer_without_action", "invalid", ", ".join(missing))
    claimed = sorted(k for k, a in actions.items() if a["state"] not in PLANNED)
    require(not claimed, "plan_claims_work", "invalid", str(claimed[:3]))
    return actions


def changed(held: Doc, body: Any) -> dict[str, Any]:
    """The action ``held`` as ``body`` now states it: the same duty, with every reference that was
    evidence before. What is added leaves room. One that had none already, as it was stored or
    planned so, takes what the record takes: the bound would else end all work on it."""
    action = require_action(body)
    require(key_of(action) == key_of(held), "action_absent", "absent")
    same = all(action[m] == held[m] for m in ("target_refs", "scope_ref"))
    require(same, "action_is_another", "conflict", "its targets and scope are the plan's")
    require(_within(held["evidence_refs"], action["evidence_refs"]), "action_evidence_dropped",
            "conflict", action["action_id"])  # fmt: skip
    more = action["evidence_refs"] != held["evidence_refs"]
    require(not more or leaves_room(action) or not leaves_room(held), "action_evidence_full",
            "invalid", f"{action['layer']} {action['action_id']}")  # fmt: skip
    return action


def leaves_room(action: Doc) -> bool:
    """Whether the action can be told, and one that is open leaves room for what settles it."""
    open_still = action["state"] not in SETTLED
    most = EVIDENCE_MAX - (SETTLING_ROOM if open_still else 0)
    octets = ACTION_OCTETS - (SETTLING_OCTETS if open_still else 0)
    return len(action["evidence_refs"]) <= most and told_octets(dict(action)) <= octets


def carried(held: Mapping[Key, Doc], planned: Mapping[Key, Doc]) -> dict[Key, dict[str, Any]]:
    """The actions of a run under a new plan. Each owed before is owed still; one that has more
    targets or another scope now is open again, with the evidence it had."""
    lost = sorted(k for k in held if k not in planned)
    require(not lost, "action_dropped_by_plan", "conflict", str(lost[:3]))
    found = {}
    for key, new in planned.items():
        old = held.get(key)
        if old is None:
            found[key] = dict(new)
            continue
        require(_within(old["target_refs"], new["target_refs"]), "action_dropped_by_plan",
                "conflict", str(key))  # fmt: skip
        same = all(old[m] == new[m] for m in ("target_refs", "scope_ref"))
        if same:
            found[key] = dict(old)
        else:
            evidence = [*old["evidence_refs"]]
            evidence += [e for e in new["evidence_refs"] if e not in evidence]
            again = {"state": "pending", "evidence_refs": evidence, "completed_at": None,
                     "next_action": new["next_action"] or "take up the action again under the "
                     "new plan"}  # fmt: skip
            found[key] = require_action(dict(new) | again)
    return found


def taken_over(owed: Mapping[Key, Doc], took: Mapping[Key, Doc]) -> tuple[str, ...]:
    """What a run lacks that is to take over from one with the actions ``owed``: the places in it,
    as JSON pointers, the first ``LACKS_MAX`` of them. Nothing: it has it all. Every action that
    the old run declared is declared again, whatever became of it, over at least its targets. One
    that was still owed is owed again with the evidence it had (a failure stays known), so it may
    not be called ``not_applicable``: only a planner would have said so."""
    lacks: list[str] = []
    for key, old in owed.items():
        new, at = took.get(key), "/obligations/" + "/".join(map(escape, key))
        if new is None:
            lacks.append(at)
            continue
        lacks += _missing(old, new, "target_refs", at)
        if old["state"] in SETTLED:
            continue
        if new["state"] == "not_applicable":
            lacks.append(f"{at}/state")
        lacks += _missing(old, new, "evidence_refs", at)
    return tuple(lacks[:LACKS_MAX])


def _missing(old: Doc, new: Doc, member: str, at: str) -> list[str]:
    """The place of each reference of ``old`` that ``new`` has not, by its kind and ID."""
    lost = [one for one in old[member] if not _within([one], new[member])]
    return [f"{at}/{member}/{escape(one['kind'])}/{escape(one['id'])}" for one in lost]


def as_declared(planned: Mapping[Key, Doc], stored: Mapping[Key, Doc]) -> bool:
    """Whether the stored actions of a run are those of its current plan, with its targets and
    scope. A new plan carries every action of the one before, so there is none beside them."""
    return planned.keys() == stored.keys() and all(
        stored[key][m] == action[m]
        for key, action in planned.items() for m in ("target_refs", "scope_ref")
    )  # fmt: skip


def _within(some: Sequence[Doc], listed: Sequence[Doc]) -> bool:
    held = {tuple(sorted(one.items())) for one in listed}
    return all(tuple(sorted(one.items())) in held for one in some)


__all__ = [
    "CONTROLLED",
    "LAYERS",
    "PLANNED",
    "RECIPIENTS",
    "SETTLED",
    "SETTLING_ROOM",
    "Key",
    "as_declared",
    "carried",
    "changed",
    "key_of",
    "leaves_room",
    "planned_actions",
    "problem",
    "require_action",
    "taken_over",
]
