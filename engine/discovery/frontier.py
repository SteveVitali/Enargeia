"""One iteration's discovery frontier: entries, the deterministic rank, fence-guarded leases and the
atomic observation + disposition + children commit (C201 §6; D201 atomicity A).

* **Entries** follow the C201 queue (``vocabulary.TRANSITIONS``); every move is checked, and a
  closed entry never moves again. An entry records its exact locator, seed, parent path (and every
  further parent that linked to it: a second path adds provenance, never a second entry), depth,
  coverage cell, discovery reason, rank tier and explanation, route, dedup fingerprint, attempts
  and stop reason.
* **Caps before enqueue**: a child beyond the campaign's depth, outside its allowed routes, of a
  discovery-disabled campaign, past its new-origin or candidate cap is still recorded, as an
  unexpanded entry with its reason (``terminal`` or ``budget_exhausted``), never dropped.
* **Rank** (``select``): due metadata rechecks first, then known enumeration (the seeds), then new
  candidates; tier 3 takes its explicit exploration share whenever its fraction of the steps
  taken would fall below it, so refresh never starves discovery; inside a tier the cell and then
  the origin with the fewest steps so far go first (weighted fair across cells and origins), the
  entry sequence breaking ties. Every input and the result are written into the explanation.
* **Fences**: a step leases its entry under the kernel claim's ``(holder job, fence)``. A newer
  fence first returns every entry a stale holder left leased or fetching to ``retry_wait`` (the
  fetch is repeated: at-least-once, never a claimed exactly-once fetch); a commit under any other
  holder or fence than the entry's lease is refused ``stale_fence`` and changes nothing.
* **Commit** (``stage`` then ``apply``): the observation id, the entry's disposition and every
  child insertion are computed on the side and applied in one assignment under the registry's
  lock, so a crash before ``apply`` leaves no part of them and a crash after leaves all of them.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final
from urllib.parse import urlsplit, urlunsplit

from .records import DiscoveryRefusal
from .sources import Link
from .vocabulary import (
    EXPLORATION_TIER,
    FRONTIER_STATES,
    INSERT_STATES,
    OPEN_STATES,
    RANK_TIERS,
    SCHEMA_VERSION,
    TRANSITIONS,
)

UNEXPANDED_REASONS: Final = frozenset(
    {
        "depth_limit",
        "route_not_allowed",
        "discovery_disabled",
        "origin_cap",
        "candidate_cap",
        "children_budget",
        # ADR-143 §1: not covered by a current seed's review, or the seed is no longer the
        # campaign's; carried, so a revision that adds a covering seed reads it later.
        "review_not_covering",
        "seed_removed",
    }
)


def normalized(locator: str) -> str:
    """The locator a duplicate is recognized by: scheme and host lower-cased, fragment dropped
    (two paths to the same page are one entry with two provenance paths)."""
    parts = urlsplit(locator)
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, "")
    )


def origin_of(locator: str) -> str:
    parts = urlsplit(locator)
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"


def fingerprint(locator: str) -> str:
    """The dedup fingerprint: SHA-256 of the normalized locator (a safe request fingerprint)."""
    return hashlib.sha256(normalized(locator).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class FrontierLimits:
    """The campaign's finite frontier bounds and route whitelist (origin → its C201 route Ref)."""

    max_depth: int
    max_new_origins: int
    max_candidates: int
    exploration_share: float
    discovery_disabled: bool
    allowed_routes: Mapping[str, Mapping[str, Any]]


@dataclass
class _Entry:
    entry_id: str
    sequence: int
    locator: str
    parent_id: str | None
    seed_id: str
    depth: int
    cell: Mapping[str, Any]
    reason: str
    candidate_kind: str | None
    tier: int
    state: str
    next_eligible_at: datetime
    recorded_at: datetime
    route_ref: Mapping[str, Any]
    stop_reason: str | None = None
    explanation: str = "not yet ranked"
    attempts: int = 0
    lease: tuple[str, int] | None = None
    provenance: list[str] = field(default_factory=list)
    observation_id: str | None = None
    catalog_id: str | None = None
    validator: str | None = None

    @property
    def origin(self) -> str:
        return origin_of(self.locator)

    @property
    def fingerprint(self) -> str:
        return fingerprint(self.locator)

    @property
    def cell_id(self) -> str:
        return str(self.cell["id"])


@dataclass(frozen=True, slots=True)
class EntryView:
    """A frozen read of one entry."""

    entry_id: str
    sequence: int
    locator: str
    parent_id: str | None
    seed_id: str
    depth: int
    cell: Mapping[str, Any]
    reason: str
    candidate_kind: str | None
    tier: int
    state: str
    next_eligible_at: datetime
    recorded_at: datetime
    route_ref: Mapping[str, Any]
    stop_reason: str | None
    explanation: str
    attempts: int
    provenance: tuple[str, ...]
    observation_id: str | None
    catalog_id: str | None
    fingerprint: str


@dataclass(frozen=True, slots=True)
class Staged:
    """A computed commit: the entry's disposition and the children it adds (``apply``)."""

    entry_id: str
    observation_id: str
    disposition: str
    stop_reason: str | None
    children: tuple[_Entry, ...]
    provenance: tuple[tuple[str, str], ...]  # (existing entry id, parent entry id)
    new_origins: tuple[str, ...]
    expanded: int


class Frontier:
    """One iteration's frontier (module docstring). Not thread-safe: the registry's lock guards
    every call."""

    def __init__(self, iteration_id: str, limits: FrontierLimits, new_id: Callable[[str], str]):
        self.iteration_id = iteration_id
        self.limits = limits
        self._new_id = new_id
        self._entries: dict[str, _Entry] = {}
        self._by_fingerprint: dict[str, str] = {}
        self._origins: set[str] = set()
        self._new_origins = 0
        self._expanded = 0  # children admitted for expansion (the candidate cap's count)
        self._taken_cells: Counter[str] = Counter()
        self._taken_origins: Counter[str] = Counter()
        self._steps = 0
        self._explored = 0
        self.fence = 0
        self.holder: str | None = None

    # --- reads ------------------------------------------------------------------------------

    def views(self) -> tuple[EntryView, ...]:
        return tuple(self._view(e) for e in sorted(self._entries.values(), key=_by_sequence))

    def view(self, entry_id: str) -> EntryView | None:
        entry = self._entries.get(entry_id)
        return None if entry is None else self._view(entry)

    def paused_count(self) -> int:
        return sum(1 for e in self._entries.values() if e.state == "paused")

    def open_count(self) -> int:
        return sum(1 for e in self._entries.values() if e.state in OPEN_STATES)

    def unexpanded(self) -> int:
        """Entries the iteration did not expand: still open or paused, or recorded beyond a cap."""
        return sum(
            1
            for e in self._entries.values()
            if e.state in {*OPEN_STATES, "paused", "budget_exhausted"}
            or e.stop_reason in UNEXPANDED_REASONS
        )

    def cells_visited(self) -> tuple[str, ...]:
        return tuple(sorted(self._taken_cells))

    @staticmethod
    def _view(e: _Entry) -> EntryView:
        return EntryView(
            e.entry_id, e.sequence, e.locator, e.parent_id, e.seed_id, e.depth, e.cell, e.reason,
            e.candidate_kind, e.tier, e.state, e.next_eligible_at, e.recorded_at, e.route_ref,
            e.stop_reason, e.explanation, e.attempts, tuple(e.provenance), e.observation_id,
            e.catalog_id, e.fingerprint,
        )  # fmt: skip

    # --- insertion ----------------------------------------------------------------------------

    def insert_start(
        self,
        locator: str,
        *,
        seed_id: str,
        cell: Mapping[str, Any],
        reason: str,
        tier: int,
        candidate_kind: str | None,
        route_ref: Mapping[str, Any] | None,
        at: datetime,
        catalog_id: str | None = None,
        validator: str | None = None,
        paused: bool = False,
        stop: str | None = None,
    ) -> EntryView | None:
        """A starting entry at depth 0: an admitted seed (tier 2) or a due recheck (tier 0);
        ``stop`` records it unexpanded (``terminal``) with that reason, never to be read (a
        locator off the campaign's routes: ``route_ref`` ``None``). ``None``: the locator is
        already in this iteration (its path is recorded once)."""
        found = self._by_fingerprint.get(fingerprint(locator))
        if found is not None:
            return None
        state = "terminal" if stop is not None else ("paused" if paused else "queued")
        route = route_ref if route_ref is not None else _unlisted_route(origin_of(locator))
        entry = _Entry(
            self._new_id("frontier-entry"), len(self._entries), locator, None, seed_id, 0,
            dict(cell), reason, candidate_kind, tier, state, at, at, dict(route),
            stop_reason=stop, catalog_id=catalog_id, validator=validator,
        )  # fmt: skip
        if stop is not None:
            entry.explanation = f"not ranked: recorded unexpanded ({stop})"
        self._add(entry)
        if stop is None:
            self._origins.add(entry.origin)
        return self._view(entry)

    def _add(self, entry: _Entry) -> None:
        if entry.state not in INSERT_STATES:
            raise DiscoveryRefusal("invalid", "frontier_insert_state")
        self._entries[entry.entry_id] = entry
        self._by_fingerprint[entry.fingerprint] = entry.entry_id

    # --- moves --------------------------------------------------------------------------------

    def _move(self, entry: _Entry, to: str) -> None:
        if to not in FRONTIER_STATES or (entry.state, to) not in TRANSITIONS:
            raise DiscoveryRefusal("conflict", "frontier_transition_unsupported")
        entry.state = to

    def claim_fence(self, holder: str, fence: int) -> None:
        """Adopt a kernel claim: a newer fence returns every step a stale holder left leased or
        fetching to ``retry_wait``; an older one is refused (``stale_fence``)."""
        if fence < self.fence or (fence == self.fence and self.holder not in (None, holder)):
            raise DiscoveryRefusal("stale", "stale_fence")
        if fence > self.fence or holder != self.holder:
            for entry in self._entries.values():
                if entry.state in ("leased", "fetching") and entry.lease != (holder, fence):
                    self._move(entry, "retry_wait")
                    entry.lease = None
        self.fence, self.holder = fence, holder

    def _current(self, entry_id: str, holder: str, fence: int) -> _Entry:
        entry = self._entries.get(entry_id)
        if entry is None:
            raise DiscoveryRefusal("absent", "frontier_entry_absent")
        if (holder, fence) != (self.holder, self.fence) or entry.lease != (holder, fence):
            raise DiscoveryRefusal("stale", "stale_fence")
        return entry

    def select(self, now: datetime) -> EntryView | None:
        """The next entry to step (module docstring), moved to ``eligible`` with its explanation;
        ``None``: no entry is due."""
        due = []
        for entry in self._entries.values():
            if entry.state in OPEN_STATES and entry.next_eligible_at <= now:
                due.append(entry)
        if not due:
            return None
        tiers = {e.tier for e in due}
        share = self.limits.exploration_share
        explore = EXPLORATION_TIER in tiers and self._explored < share * (self._steps + 1)
        tier = EXPLORATION_TIER if explore else min(tiers)
        chosen = min(
            (e for e in due if e.tier == tier),
            key=lambda e: (self._taken_cells[e.cell_id], self._taken_origins[e.origin], e.sequence),
        )
        if chosen.state != "eligible":
            self._move(chosen, "eligible")
        chosen.explanation = (
            f"tier {tier} ({RANK_TIERS[tier]}); cell {chosen.cell_id} had "
            f"{self._taken_cells[chosen.cell_id]} prior steps; origin {chosen.origin} had "
            f"{self._taken_origins[chosen.origin]}; exploration {self._explored} of "
            f"{self._steps} steps against share {share}"
        )
        return self._view(chosen)

    def lease(self, entry_id: str, holder: str, fence: int) -> None:
        entry = self._entries[entry_id]
        if (holder, fence) != (self.holder, self.fence):
            raise DiscoveryRefusal("stale", "stale_fence")
        self._move(entry, "leased")
        entry.lease = (holder, fence)
        entry.attempts += 1
        self._steps += 1
        self._explored += entry.tier == EXPLORATION_TIER
        self._taken_cells[entry.cell_id] += 1
        self._taken_origins[entry.origin] += 1

    def fetching(self, entry_id: str, holder: str, fence: int) -> None:
        self._move(self._current(entry_id, holder, fence), "fetching")

    def block(self, entry_id: str, state: str, reason: str) -> None:
        """Close an eligible or leased entry without a fetch: denied use (``policy_blocked``) or a
        route or limit stop (``terminal``); the entry and its reason are kept."""
        entry = self._entries[entry_id]
        self._move(entry, state)
        entry.stop_reason = reason
        entry.lease = None

    def validator(self, entry_id: str) -> str | None:
        """The validator a conditional read of the entry carries (a recheck or a seed whose
        representation is retained)."""
        return self._entries[entry_id].validator

    def link_catalog(self, entry_id: str, catalog_id: str) -> None:
        self._entries[entry_id].catalog_id = catalog_id

    # --- the atomic commit ------------------------------------------------------------------

    def stage(
        self,
        entry_id: str,
        holder: str,
        fence: int,
        observation_id: str,
        outcome: str,
        links: Sequence[Link],
        now: datetime,
        *,
        paused: bool,
        known: Mapping[str, tuple[str, str | None]] | None = None,
        children_left: float | None = None,
        leaf_reason: str = "no_links",
    ) -> Staged:
        """Compute the commit of one fetched entry (nothing changes until ``apply``).

        ``known`` maps the fingerprint of every locator the campaign already recorded as a catalog
        object to that object and its retained validator: such a child is the same candidate (its
        read observes the object; no second object is ever created). ``children_left`` is the
        campaign's remaining ``children`` budget (``None``: unbounded): a child past it is kept
        ``budget_exhausted`` (``children_budget``). ``leaf_reason`` names an entry that listed no
        link (``not_modified`` when the representation was unchanged and has no retained links).
        """
        entry = self._current(entry_id, holder, fence)
        if entry.state != "fetching":
            raise DiscoveryRefusal("conflict", "frontier_transition_unsupported")
        if outcome != "observed":
            return Staged(entry_id, observation_id, "terminal", outcome, (), (), (), 0)
        children: list[_Entry] = []
        seen: dict[str, _Entry] = {}
        provenance: list[tuple[str, str]] = []
        origins: list[str] = []
        counts = [self._expanded, self._new_origins]
        for link in links:
            key = fingerprint(link.locator)
            existing = self._by_fingerprint.get(key)
            if existing is not None or key in seen:
                target = existing or seen[key].entry_id
                if target != entry_id:
                    provenance.append((target, entry_id))
                continue
            catalog_id, validator = (known or {}).get(key, (None, None))
            child = self._admitted(
                link.locator, entry.entry_id, entry.seed_id, entry.depth + 1, entry.cell,
                link.reason, link.candidate_kind, EXPLORATION_TIER, now, paused, origins, counts,
                children_left, len(self._entries) + len(children), catalog_id, validator,
            )  # fmt: skip
            children.append(child)
            seen[key] = child
        disposition = "expanded" if links else "terminal"
        stop_reason = None if links else leaf_reason
        return Staged(
            entry_id, observation_id, disposition, stop_reason, tuple(children),
            tuple(provenance), tuple(origins), counts[0] - self._expanded,
        )  # fmt: skip

    def _admitted(
        self,
        locator: str,
        parent_id: str | None,
        seed_id: str,
        depth: int,
        cell: Mapping[str, Any],
        reason: str,
        candidate_kind: str | None,
        tier: int,
        now: datetime,
        paused: bool,
        origins: list[str],
        counts: list[int],
        children_left: float | None,
        sequence: int,
        catalog_id: str | None,
        validator: str | None,
    ) -> _Entry:
        """A new child entry with its caps applied before enqueue (module docstring); ``counts``
        (expansions, new origins) and ``origins`` advance when it is admitted for expansion."""
        origin = origin_of(locator)
        state, stop = ("paused" if paused else "queued"), None
        fresh_origin = origin not in self._origins and origin not in origins
        expansions = counts[0] - self._expanded
        if depth > self.limits.max_depth:
            state, stop = "terminal", "depth_limit"
        elif origin not in self.limits.allowed_routes:
            state, stop = "terminal", "route_not_allowed"
        elif self.limits.discovery_disabled:
            state, stop = "terminal", "discovery_disabled"
        elif fresh_origin and counts[1] >= self.limits.max_new_origins:
            state, stop = "budget_exhausted", "origin_cap"
        elif counts[0] >= self.limits.max_candidates:
            state, stop = "budget_exhausted", "candidate_cap"
        elif children_left is not None and expansions + 1 > children_left:
            state, stop = "budget_exhausted", "children_budget"
        else:
            counts[0] += 1
            if fresh_origin:
                counts[1] += 1
                origins.append(origin)
        route = self.limits.allowed_routes.get(origin) or _unlisted_route(origin)
        child = _Entry(
            self._new_id("frontier-entry"), sequence, locator, parent_id, seed_id, depth,
            dict(cell), reason, candidate_kind, tier, state, now, now, dict(route),
            stop_reason=stop, catalog_id=catalog_id, validator=validator,
        )  # fmt: skip
        if stop is not None:
            child.explanation = f"not ranked: recorded unexpanded ({stop})"
        return child

    def insert_carried(
        self,
        view: EntryView,
        from_iteration: str,
        at: datetime,
        *,
        paused: bool,
        catalog_id: str | None,
        validator: str | None,
        children_left: float | None,
    ) -> EntryView | None:
        """Carry an entry the parent iteration left unexpanded (open, paused, beyond a cap or
        denied) into this one: same locator, seed, cell, depth and parent path, re-admitted under
        this iteration's caps (``None``: the locator is already here)."""
        if fingerprint(view.locator) in self._by_fingerprint:
            return None
        origins: list[str] = []
        counts = [self._expanded, self._new_origins]
        child = self._admitted(
            view.locator, view.parent_id, view.seed_id, view.depth, view.cell,
            f"carried from {from_iteration}: {view.reason}"[:512], view.candidate_kind, view.tier,
            at, paused, origins, counts, children_left, len(self._entries), catalog_id, validator,
        )  # fmt: skip
        self._add(child)
        self._origins.update(origins)
        self._new_origins, self._expanded = counts[1], counts[0]
        return self._view(child)

    def apply(self, staged: Staged) -> None:
        """Apply a staged commit in one step (module docstring)."""
        entry = self._entries[staged.entry_id]
        self._move(entry, "observed")
        entry.observation_id = staged.observation_id
        if staged.disposition == "expanded":
            self._move(entry, "expanded")
        else:
            self._move(entry, "terminal")
            entry.stop_reason = staged.stop_reason
        entry.lease = None
        for child in staged.children:
            self._add(child)
        for target, parent in staged.provenance:
            if parent not in self._entries[target].provenance:
                self._entries[target].provenance.append(parent)
        self._origins.update(staged.new_origins)
        self._new_origins += len(staged.new_origins)
        self._expanded += staged.expanded

    # --- campaign controls --------------------------------------------------------------------

    def pause(self) -> None:
        for entry in self._entries.values():
            if entry.state in OPEN_STATES:
                self._move(entry, "paused")

    def resume(self) -> None:
        for entry in self._entries.values():
            if entry.state == "paused":
                self._move(entry, "queued")

    def cancel(self, reason: str) -> None:
        for entry in self._entries.values():
            if entry.state in {*OPEN_STATES, "paused", "leased", "fetching"}:
                self._move(entry, "cancelled")
                entry.stop_reason = reason
                entry.lease = None

    def exhaust(self, reason: str) -> None:
        """Close every open entry ``budget_exhausted`` with ``reason`` (the campaign's budget or
        deadline stopped the iteration; the entries are kept, never dropped)."""
        for entry in self._entries.values():
            if entry.state in OPEN_STATES:
                self._move(entry, "budget_exhausted")
                entry.stop_reason = reason
                entry.explanation = f"not ranked: recorded unexpanded ({reason})"

    def mark_unrecordable(self, entry_id: str) -> None:
        """A read candidate the catalog refuses to record: its closed entry keeps the reason."""
        self._entries[entry_id].stop_reason = "candidate_not_recordable"

    def document(
        self,
        view: EntryView,
        campaign_ref: Mapping[str, Any],
        policy_ref: Mapping[str, Any],
        retention_ref: Mapping[str, Any],
        producer_id: str,
    ) -> dict[str, Any]:
        """The C201 ``FrontierEntry`` document of ``view``. Its input is the parent read's
        MetadataObservation when that read was recorded as one (the parent is a catalog object's
        locator, ADR-143 §6); the parent entry itself is ``parent_entry_id``."""
        parent = None if view.parent_id is None else self._entries.get(view.parent_id)
        observed = (
            None
            if parent is None or parent.catalog_id is None or parent.observation_id is None
            else parent.observation_id
        )  # fmt: skip
        return frontier_document(view, self.iteration_id, campaign_ref, policy_ref, retention_ref,
                                 producer_id, observed)  # fmt: skip


def _by_sequence(entry: _Entry) -> int:
    return entry.sequence


def _unlisted_route(origin: str) -> dict[str, Any]:
    """The route reference of an origin outside the campaign's whitelist (recorded, never
    fetched)."""
    hex_digest = hashlib.sha256(origin.encode()).hexdigest()
    return {
        "kind": "UnlistedRoute",
        "id": origin[:512],
        "version": "0",
        "digest": {"algorithm": "sha256", "hex": hex_digest, "subject": "safe_request_fingerprint"},
    }


def _time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def frontier_document(
    view: EntryView,
    iteration_id: str,
    campaign_ref: Mapping[str, Any],
    policy_ref: Mapping[str, Any],
    retention_ref: Mapping[str, Any],
    producer_id: str,
    parent_observation_id: str | None = None,
) -> dict[str, Any]:
    """The C201 ``FrontierEntry`` document of one entry. The locator is named by its fingerprint
    (an opaque ``Id``) with the locator itself as ``locator_id`` when it fits the C201 ``Id``
    bound; the parent's recorded MetadataObservation (if any) is the envelope's input."""
    inputs = []
    if parent_observation_id is not None:
        inputs.append(
            {"kind": "metadata_observation", "id": parent_observation_id, "locator_id": None}
        )
    return {
        "envelope": {
            "id": view.entry_id,
            "schema_version": SCHEMA_VERSION,
            "recorded_at": _time(view.recorded_at),
            "producer_id": producer_id,
            "retention_ref": dict(retention_ref),
            "input_refs": inputs,
        },
        "campaign_ref": dict(campaign_ref),
        "iteration_id": iteration_id,
        "locator_ref": {
            "kind": "evidence_object",
            "id": "locator-" + view.fingerprint[:32],
            "locator_id": view.locator if len(view.locator) <= 512 else None,
        },
        "parent_entry_id": view.parent_id,
        "seed_ref": {"kind": "evidence_object", "id": view.seed_id, "locator_id": None},
        "depth": view.depth,
        "coverage_cell_ref": dict(view.cell),
        "discovery_reason": view.reason,
        "priority_policy_ref": dict(policy_ref),
        "priority_explanation": view.explanation,
        "next_eligible_at": _time(view.next_eligible_at),
        "route_ref": dict(view.route_ref),
        "robots_evidence_ref": None,
        "dedup_fingerprint": {
            "algorithm": "sha256",
            "hex": view.fingerprint,
            "subject": "safe_request_fingerprint",
        },
        "state": view.state,
        "attempt_count": view.attempts,
        "stop_reason": view.stop_reason,
    }
