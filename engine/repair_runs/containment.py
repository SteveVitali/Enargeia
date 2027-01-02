"""The installed containment plan of a run: what may not be released while the repair is open
(canonical §13; 09 §7.3; D202 scenario R18; ADR-302).

``containment_record`` turns RES04A's ``ContainmentPlan`` into the record that a ``RepairPlan``
names as its ``affected_scope_ref``. It lists what is ``clear``: read by the graph, not reached and
in no scope that is held whole. Everything else is held, also what was accepted since and what
nobody ever heard of. A plan with more to list than one record holds is recorded coarse: then
nothing is clear, and no selective proof is left. That holds more, never less.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.causal_lineage import TRIGGERS, ContainmentPlan, Node, as_stored
from engine.codec import encode
from engine.use_policy import format_time

from .records import Doc, refuse, require

CONTAINMENT_KIND: Final = "RepairContainment"
NODES_MAX: Final = 10_000  # held and clear nodes of one record
OCTETS_MAX: Final = 900_000  # of a body: the column takes 1 MiB of PostgreSQL's own spacing
_MEMBERS: Final = frozenset({
    "contract_type", "artifact", "trigger", "containment", "base", "roots", "held", "clear",
    "scopes", "closed_domains", "impact_complete", "selective_proof", "detected_at",
    "asserted_effective_at",
})  # fmt: skip
_WORDS: Final = frozenset(t.containment for t in TRIGGERS.values())
UNCLASSIFIED: Final = "barrier_first"


@dataclass(frozen=True, slots=True)
class Installed:
    """A stored containment record, decoded."""

    trigger: str | None
    containment: str
    base: Mapping[str, int]
    roots: tuple[Node, ...]
    clear: frozenset[Node] = field(repr=False)
    held: frozenset[Node] = field(repr=False)
    scopes: frozenset[str]
    closed_domains: frozenset[str]
    impact_complete: bool
    selective_proof: bool

    @property
    def effective(self) -> bool:
        return self.containment != "not_required"

    @property
    def whole(self) -> bool:
        """Whether nothing at all is told to be free of the change. Such a plan rests on no
        impact: it does not matter what the graph did not reach."""
        return self.effective and not self.clear

    def blocks(self, node: Node, domain: str | None = None) -> bool:
        """As ``ContainmentPlan.blocks``, from the record alone."""
        return self.effective and (
            as_stored(node) not in self.clear or domain in self.closed_domains
        )

    def names(self, node: Node, scope_id: str) -> bool:
        """Whether the record itself says that ``node`` is held: it is the change or one that the
        graph reached from it, or its scope is held whole, or all is. Asked of what no graph reads:
        ``blocks`` holds all of that while any repair is open (ADR-310 §2)."""
        named = as_stored(node)
        return self.effective and (
            self.whole or named in self.held or named in self.roots or scope_id in self.scopes
        )


def containment_record(
    plan: ContainmentPlan, roots: Iterable[Node], *, detected_at: datetime,
    asserted_effective_at: datetime | None = None,
) -> dict[str, Any]:  # fmt: skip
    """The body of the record. ``detected_at``: when the change was noticed; the containment and
    the repair have clocks of their own, in the run's transitions."""
    named = tuple(dict.fromkeys(as_stored(n) for n in roots))
    clear = [n for n in plan.known if not plan.blocks(n)] if plan.effective else []
    trigger = plan.trigger
    body: dict[str, Any] = {
        "contract_type": CONTAINMENT_KIND,
        "trigger": None if trigger is None else trigger.name,
        "containment": UNCLASSIFIED if trigger is None else trigger.containment,
        "base": [{"scope_id": s, "sequence": n} for s, n in sorted(plan.base.items())],
        "roots": sorted(map(list, named)),
        "held": sorted(map(list, plan.held)),
        "clear": sorted(map(list, clear)),
        "scopes": sorted(plan.scopes),
        "closed_domains": sorted(plan.closed_domains),
        "impact_complete": plan.impact_complete,
        "selective_proof": plan.selective_proof,
        "detected_at": format_time(detected_at),
        "asserted_effective_at": None if asserted_effective_at is None
        else format_time(asserted_effective_at),
    }  # fmt: skip
    if len(plan.held) + len(clear) > NODES_MAX or len(encode(body)) > OCTETS_MAX:
        body |= {"held": [], "clear": [], "selective_proof": False, "impact_complete": False}
    require(len(encode(body)) <= OCTETS_MAX, "containment_too_large", "invalid",
            "the roots and scopes alone do not fit one record")  # fmt: skip
    return body


def _nodes(value: Any) -> frozenset[Node]:
    exact = isinstance(value, list) and all(
        isinstance(n, list) and len(n) == 3 and all(type(t) is str for t in n) for n in value
    )
    if not exact or len(value) > NODES_MAX:
        raise ValueError("nodes")
    return frozenset((n[0], n[1], n[2]) for n in value)


def _texts(value: Any) -> frozenset[str]:
    if not isinstance(value, list) or not all(type(t) is str and t for t in value):
        raise ValueError("texts")
    return frozenset(value)


def installed(body: Doc) -> Installed:
    """The record, or a refusal: one that does not say everything holds nothing back by itself,
    so nobody may take it for a containment."""
    try:
        if set(body) != _MEMBERS or body["contract_type"] != CONTAINMENT_KIND:
            raise ValueError("members")
        trigger, word = body["trigger"], body["containment"]
        stated = UNCLASSIFIED if trigger is None else TRIGGERS[trigger].containment
        flags = body["impact_complete"], body["selective_proof"]
        base = {str(c["scope_id"]): c["sequence"] for c in body["base"]}
        found = Installed(
            trigger, word, base, tuple(sorted(_nodes(body["roots"]))), _nodes(body["clear"]),
            _nodes(body["held"]), _texts(body["scopes"]), _texts(body["closed_domains"]), *flags,
        )  # fmt: skip
        sound = (
            word in _WORDS and word == stated and all(type(f) is bool for f in flags)
            and len(base) == len(body["base"])
            and all(type(n) is int and n >= 0 for n in base.values())
            and not found.clear & (found.held | frozenset(found.roots))
        )  # fmt: skip
    except (KeyError, TypeError, ValueError, AttributeError):
        sound = False
    if not sound:
        raise refuse("containment_malformed", "invalid", "not a complete containment record")
    return found


__all__ = [
    "CONTAINMENT_KIND",
    "NODES_MAX",
    "OCTETS_MAX",
    "Installed",
    "containment_record",
    "installed",
]
