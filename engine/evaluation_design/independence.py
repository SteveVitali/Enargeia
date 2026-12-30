"""What counts as one independent group of a study: the one implementation (ADR-263).

Two opportunities of a frame are in one group when they share any of these values, directly or
through others:

* the split policy's group key (a protocol row's ``dependence_group_id``) or any value of the
  split's grouping dimensions, read from the frame's manifest;
* a member of the protocol row that names what it depends on (``UNIT_MEMBERS``): its sampling unit
  and its copy, entity, revision and correction cluster;
* for one interval plan's count only, a member that plan's own grouping dimensions name
  (``GROUPING_MEMBER``, for example the publisher lineage).

Every opportunity of the frame links, whatever its role, exposure, stratum or disposition: leaving a
linking one out would count the ones it links as independent (ADR-262 §2). A count then selects
from whole groups: how many of them the counted rows reach. A missing value joins nothing. It is not
evidence of independence either: the protocol names no such cluster, and a claim over its rows rests
on the ``independence_evidence_refs`` its interval plan must cite. Values are compared within one
member: a manifest's ``entity_cluster`` and a row's ``entity_cluster_id`` are not known to be the
same names. A dimension an interval plan itself names is stricter: a row that states no value of it
has no known group under that plan, so the plan supports no interval over it
(``unstated_dimensions``; ADR-264 §4).

Nothing else in the engine counts independent groups. ``EvaluationDesigns.study_groups`` gives a
recorded protocol's groups from exactly the manifest and split its frame cites; ``stated_groups``
gives what a protocol body shows on its own, before its frame is read.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from .vocabulary import DIMENSION_MEMBER, GROUPING_MEMBER, UNIT_MEMBERS, UNTOUCHED

type _Value = tuple[str, str]  # (the member or dimension it is a value of, the value)
type _Groups = tuple[frozenset[str], ...]
# A split that says nothing: the protocol's own rows carry their group keys.
_NO_SPLIT: Final[Mapping[str, Any]] = {"assignments": (), "grouping_dimensions": ()}


@dataclass(frozen=True, slots=True)
class StudyGroups:
    """The independent groups of one study protocol over its whole frame (module docstring).

    ``joined``: every group; ``planned``: per interval plan, the groups its own dimensions join
    further; ``untouched``: the protocol's rows in each group that is untouched evidence, every row
    of it ``untouched_representative`` and stated unexposed. One exposed or development row spoils
    its whole group. An opportunity the frame excluded links but has no row, so it neither spoils a
    group nor is evidence (ADR-262 §2)."""

    joined: _Groups
    planned: tuple[_Groups, ...]
    untouched: _Groups

    def count(self, opportunity_ids: Collection[str], plan: int | None = None) -> int:
        """How many groups the opportunities reach, under interval plan ``plan`` when given."""
        groups = self.joined if plan is None else self.planned[plan]
        read = frozenset(opportunity_ids)
        return sum(1 for group in groups if group & read)

    def fewest(self, opportunity_ids: Collection[str], plans: Iterable[int]) -> tuple[int, int]:
        """``(plan, count)``: the plan of ``plans`` under which the opportunities reach the fewest
        groups (the first of equals), so the order of the plans never decides a count."""
        count, plan = min((self.count(opportunity_ids, plan), plan) for plan in plans)
        return plan, count


def unstated_dimensions(
    plan: Mapping[str, Any], rows: Collection[Mapping[str, Any]]
) -> list[str]:
    """The interval plan's grouping dimensions that some of ``rows`` states no value of, in the
    plan's order (``source_cycle``: no row can state one)."""
    found = []
    for dimension in plan["grouping_dimensions"]:
        member = GROUPING_MEMBER[dimension]
        if member is None or any(row[member] is None for row in rows):
            found.append(str(dimension))
    return found


def dependence_values(member: str, opportunity: Mapping[str, Any]) -> list[str]:
    """What a manifest opportunity depends on in one grouping dimension's member (empty: not
    known). A source is one dependence value whatever its version or digest."""
    raw = opportunity[member]
    if member == "source_refs":
        return [f"{r['schema_uri']}|{r['kind']}|{r['id']}" for r in raw]
    return [] if raw is None else [str(raw)]


def _stated(row: Mapping[str, Any], members: Iterable[str]) -> list[_Value]:
    return [(member, str(row[member])) for member in members if row[member] is not None]


def _joined(values: Mapping[str, Sequence[_Value]]) -> _Groups:
    """The names grouped by any shared value, directly or through others."""
    holders: dict[_Value, list[str]] = {}
    for name, held in values.items():
        for value in held:
            holders.setdefault(value, []).append(name)
    groups: list[frozenset[str]] = []
    placed: set[str] = set()
    for name in values:
        if name in placed:
            continue
        group, waiting = {name}, [name]
        while waiting:
            for value in values[waiting.pop()]:
                linked = [n for n in holders.pop(value, ()) if n not in group]
                group.update(linked)
                waiting += linked
        placed |= group
        groups.append(frozenset(group))
    return tuple(groups)


def study_groups(
    body: Mapping[str, Any],
    opportunities: Mapping[str, Mapping[str, Any]],
    split: Mapping[str, Any],
) -> StudyGroups:
    """The groups of the study protocol ``body`` over its frame: the manifest's ``opportunities``
    by ID and the ``split`` policy (module docstring)."""
    rows = {str(row["opportunity_id"]): row for row in body["opportunities"]}
    members = [DIMENSION_MEMBER[dimension] for dimension in split["grouping_dimensions"]]
    values: dict[str, list[_Value]] = {name: [] for name in (*opportunities, *rows)}
    for name, opportunity in opportunities.items():
        values[name] += [
            (f"manifest:{member}", value)
            for member in members
            if member is not None
            for value in dependence_values(member, opportunity)
        ]
    for assignment in split["assignments"]:
        # A row's dependence group is its split assignment's group key (``study_frame``).
        held = values.setdefault(str(assignment["opportunity_id"]), [])
        held.append(("dependence_group_id", str(assignment["group_key"])))
    for name, row in rows.items():
        values[name] += _stated(row, UNIT_MEMBERS)

    def under(plan: Mapping[str, Any]) -> _Groups:
        named = [GROUPING_MEMBER[dimension] for dimension in plan["grouping_dimensions"]]
        more = [m for m in named if m is not None]
        return _joined(
            values | {name: [*values[name], *_stated(row, more)] for name, row in rows.items()}
        )

    joined = _joined(values)
    clean = {
        name
        for name, row in rows.items()
        if row["analytic_role"] == UNTOUCHED and row["exposure"]["state"] == "unexposed"
    }
    studied = [group & rows.keys() for group in joined]
    return StudyGroups(
        joined=joined,
        planned=tuple(under(plan) for plan in body["interval_plans"]),
        untouched=tuple(group for group in studied if group and group <= clean),
    )


def stated_groups(body: Mapping[str, Any]) -> StudyGroups:
    """What a protocol body shows of its groups on its own: at least as many as its frame has,
    since the manifest and the split can only join more."""
    return study_groups(body, {}, _NO_SPLIT)
