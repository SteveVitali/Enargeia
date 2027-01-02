"""What must be held, and planned whole, when something accepted changes (09 §§7.2-7.3; ADR-295).

``contain`` joins an ``Impact`` with the row of the design's table that its cause is. The plan
holds every node that is reached and every one that may be; a scope nobody came to is held whole,
and a consumer domain nobody answered for keeps its release path closed. A plan never says that a
repair ran: ``RepairRun``, its transitions and its completion are RES04B's, and what an obligation
is owed to is named, not done.

``contain_scopes`` is the coarse form, for when the exact records can no longer be named (their
selectors were erased): the scopes are held whole and no selective proof exists.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.provenance import LAYERS

from .causes import Classified, Trigger, Unclassified
from .graph import DOMAINS
from .impact import Impact
from .records import Cut, Node, as_stored

COMPONENT_MAX: Final = 1000  # nodes of one planned batch
Cause = Classified | Unclassified
# The layers whose work follows from what accepted assertions say, and who has them here.
_SEMANTIC: Final = ("P03_canonical_resolution", "P04_case_event_publication")
REPAIR_OWNER: Final = "repair orchestration"


@dataclass(frozen=True, slots=True)
class ContainmentPlan:
    """``batches``: whole components, each within ``COMPONENT_MAX`` (of a changed identity: all that
    rests on it is one); ``oversize``: the components
    that alone exceed it, which need a staged generation or a new baseline, never their first
    ``COMPONENT_MAX`` nodes. ``effective``: whether anything must be held before planning."""

    cause: Cause
    base: Cut
    held: frozenset[Node] = field(repr=False)
    scopes: frozenset[str]
    scope_of: Mapping[Node, str] = field(repr=False)
    known: frozenset[Node] = field(repr=False)
    closed_domains: tuple[str, ...]
    batches: tuple[tuple[Node, ...], ...] = field(repr=False)
    oversize: tuple[tuple[Node, ...], ...] = field(repr=False)
    impact_complete: bool
    selective_proof: bool

    @property
    def trigger(self) -> Trigger | None:
        return self.cause.trigger if isinstance(self.cause, Classified) else None

    @property
    def barrier_first(self) -> bool:
        """Whether a current barrier must stand before anything is planned. A change that nobody
        could classify is held as one that needs it."""
        return self.trigger is None or self.trigger.containment == "barrier_first"

    @property
    def effective(self) -> bool:
        return self.trigger is None or self.trigger.containment != "not_required"

    def blocks(self, node: Node, domain: str | None = None) -> bool:
        """Whether ``node`` may not be released while the plan stands. ``domain``: the consumer
        domain that would release it. One the plan never heard of is not known to be free of the
        change."""
        named = as_stored(node)
        return self.effective and (
            named in self.held
            or named not in self.known
            or self.scope_of.get(named) in self.scopes
            or domain in self.closed_domains
        )


def contain(
    impact: Impact, cause: Cause, scope_of: Mapping[Node, str], known: Iterable[Node],
    *, component_max: int = COMPONENT_MAX,
) -> ContainmentPlan:  # fmt: skip
    """The plan of ``impact``. ``known``: the nodes the graph read; ``scope_of``: their scopes."""
    components = impact.components
    if isinstance(cause, Classified) and cause.trigger.name == "identity_change":
        components = _through_roots(impact)
    small = [c for c in components if len(c) <= component_max]
    return ContainmentPlan(
        cause=cause, base=dict(impact.cut), held=impact.held | frozenset(impact.roots),
        scopes=impact.scopes, scope_of=dict(scope_of), known=frozenset(known),
        closed_domains=impact.uncovered, batches=tuple(_packed(small, component_max)),
        oversize=tuple(c for c in components if len(c) > component_max),
        impact_complete=impact.complete, selective_proof=impact.complete,
    )  # fmt: skip


def contain_scopes(
    cause: Cause, base: Cut, scopes: Iterable[str], domains: Sequence[str]
) -> ContainmentPlan:
    return ContainmentPlan(
        cause=cause, base=dict(base), held=frozenset(), scopes=frozenset(scopes), scope_of={},
        known=frozenset(), closed_domains=tuple(domains), batches=(), oversize=(),
        impact_complete=False, selective_proof=False,
    )  # fmt: skip


def whole_scope(scope_id: str) -> ContainmentPlan:
    """What is held when one control scope is contained and nobody says for which records: the
    scope whole, on every consumer domain."""
    return contain_scopes(Unclassified("whole_scope_contained"), {}, [scope_id], DOMAINS)


def _through_roots(impact: Impact) -> tuple[tuple[Node, ...], ...]:
    """The components, those that rest on one changed identity joined to one: what stands under it
    moves together or not at all (09 §7.2), though nothing else connects it."""
    joined: list[tuple[set[Node], set[Node]]] = []  # the roots of a component and its nodes
    apart = []
    for component in impact.components:
        nodes = set(component)
        roots = {e.parent for n in nodes for e in impact.affected.get(n, ())} & set(impact.roots)
        if not roots:
            apart.append(component)
            continue
        rest = []
        for others, beside in joined:
            if roots & others:
                roots, nodes = roots | others, nodes | beside
            else:
                rest.append((others, beside))
        joined = [*rest, (roots, nodes)]
    return tuple(sorted([*apart, *(tuple(sorted(nodes)) for _, nodes in joined)]))


def _packed(components: Sequence[tuple[Node, ...]], most: int) -> list[tuple[Node, ...]]:
    batches: list[list[Node]] = []
    for one in components:
        if not batches or len(batches[-1]) + len(one) > most:
            batches.append([])
        batches[-1] += one
    return [tuple(batch) for batch in batches]


def obligations(
    *, scope_ref: Mapping[str, Any], targets: Sequence[Mapping[str, Any]] = (),
    evidence: Sequence[Mapping[str, Any]] = (), prefix: str,
) -> list[dict[str, Any]]:  # fmt: skip
    """The twelve D202 ``RepairObligation`` of a containment that nobody has worked on: one for
    each F6 layer, with the owner F6 gives it. Each is ``unavailable`` and says what it waits for.
    None is ``not_applicable``: that takes evidence too, and nobody has it."""
    return [
        {
            "layer": layer.layer_id[:3], "action_id": f"{prefix}:{layer.layer_id}",
            "target_refs": [dict(t) for t in targets] if layer.layer_id in _SEMANTIC else [],
            "scope_ref": dict(scope_ref), "basis_ref": None, "state": "unavailable",
            "evidence_refs": [dict(e) for e in evidence], "owner": layer.consumer,
            "next_action": f"{REPAIR_OWNER} is not connected: no work of this layer was started",
            "completed_at": None,
        }
        for layer in LAYERS
    ]  # fmt: skip


__all__ = [
    "COMPONENT_MAX",
    "ContainmentPlan",
    "contain",
    "contain_scopes",
    "obligations",
    "whole_scope",
]
