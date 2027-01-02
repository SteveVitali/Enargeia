"""The accepted records of one scope and range of commits, from the rows that are the authority
(ADR-334).

A range is ``(after, upto]`` of one control scope. Every commit of it is there, and each that an
accepted group made is the tenant's: a range with another tenant's commit is refused, for a file is
of one tenant. A commit that no group made (an installation's first one) has no record of these
kinds. Every group is read whole (``read_accepted``), so a row that contradicts its body, its change
or its lineage manifest is refused and never copied.

One range is kept under one retention policy. ``cohorts`` says how a longer one is to be cut.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, visible_group
from engine.codec import encode
from engine.semantic_acceptance import read_accepted, stated_retention

from .content import ordered
from .layouts import ASSERTIONS, CLOSURES, ENTITIES, LAYOUTS, LINEAGE, Row

Connection = psycopg.Connection[Any]


@dataclass(frozen=True, slots=True)
class Bounds:
    """What one set may take, and what the validation of it may read of the sets before it. More is
    refused whole: nothing is sampled (08 §4)."""

    commits: int = 10_000
    groups: int = 1_000
    assertions: int = 5_000
    octets: int = 64 * 1024 * 1024  # of the bodies that are read, and of each file
    edges: int = 200_000
    sets: int = 1_000  # of one scope
    base_keys: int = 200_000


@dataclass(frozen=True, slots=True)
class Retention:
    """The retention policy that a change stated for its scope."""

    policy_id: str
    version: str

    def to_json(self) -> dict[str, str]:
        return {"id": self.policy_id, "version": self.version}


@dataclass(frozen=True, slots=True)
class Range:
    scope_id: str
    after: int
    upto: int

    def __post_init__(self) -> None:
        if not (type(self.after) is type(self.upto) is int and 0 <= self.after < self.upto):
            raise CommitRefusal("segment_range_invalid", "invalid", self.scope_id)


@dataclass(frozen=True, slots=True)
class Cohort:
    """Neighbouring commits under one policy. ``None``: no group made any of them."""

    after: int
    upto: int
    retention: Retention | None


@dataclass(frozen=True, slots=True)
class Commit:
    sequence: int
    group_id: str | None
    retention: Retention | None


@dataclass(frozen=True, slots=True)
class Content:
    """The rows of each content file, in their order. ``retention``: ``None`` if no group made any
    commit of the range."""

    rows: Mapping[str, tuple[Row, ...]]
    commits: int
    groups: int
    retention: Retention | None


_COMMITS: Final = (
    "SELECT p.sequence, n.group_id, g.group_id, s.proposal_body#>'{attempt,participants}'"
    " FROM g2_contract.commit_point p LEFT JOIN engine_p2.commit_group_member n"
    " ON n.scope_id = p.scope_id AND n.knowledge_sequence = p.sequence"
    " LEFT JOIN engine_p2.commit_group g ON g.group_id = n.group_id AND"
    + visible_group("%(tenant)s")
    + " LEFT JOIN engine_p2.change_set s ON s.group_id = g.group_id AND s.scope_id = n.scope_id"
    " WHERE p.scope_id = %(scope)s AND p.sequence > %(after)s AND p.sequence <= %(upto)s"
    " ORDER BY p.sequence LIMIT %(most)s"
).encode()
# What reading the groups takes: the bodies of their assertions and changes in every member scope.
_OCTETS: Final = (
    b"SELECT (SELECT coalesce(sum(octet_length(v.proposal_body::text)), 0)"
    b" FROM engine_p2.commit_group_member n JOIN engine_p2.assertion_version v"
    b" ON v.scope_id = n.scope_id AND v.known_from = n.knowledge_sequence"
    b" WHERE n.group_id = ANY(%(groups)s))"
    b" + (SELECT coalesce(sum(octet_length(s.proposal_body::text)), 0) FROM engine_p2.change_set s"
    b" WHERE s.group_id = ANY(%(groups)s))"
)
_IN_RANGE: Final = " WHERE scope_id = %(scope)s AND {at} > %(after)s AND {at} <= %(upto)s"
_COUNTED: Final = (
    "SELECT count(*) FROM engine_p2.assertion_version" + _IN_RANGE.format(at="known_from")
).encode()
_ENTITIES: Final = (
    "SELECT entity_id, created_sequence, type_id, type_version, identity_scope, evidence_basis"
    " FROM engine_p2.entity_anchor" + _IN_RANGE.format(at="created_sequence") + " LIMIT %(most)s"
).encode()
_CLOSURES: Final = (
    "SELECT assertion_id, version, known_from, known_to, cause, decision_ref"
    " FROM engine_p2.assertion_closure" + _IN_RANGE.format(at="known_to") + " LIMIT %(most)s"
).encode()


def _too_much(what: str) -> CommitRefusal:
    return CommitRefusal("segment_exceeds_bound", "unavailable", what)


def _values(asked: Range, **more: Any) -> dict[str, Any]:
    return {"scope": asked.scope_id, "after": asked.after, "upto": asked.upto} | more


def commits_of(
    conn: Connection, tenant_id: str, asked: Range, bounds: Bounds
) -> tuple[Commit, ...]:
    """Every commit of the range, in order."""
    if asked.upto - asked.after > bounds.commits:
        raise _too_much(f"{asked.upto - asked.after} commits")
    values = _values(asked, tenant=tenant_id, most=bounds.commits + 1)
    found = []
    for sequence, made_by, group, participants in conn.execute(_COMMITS, values).fetchall():
        if made_by is not None and group is None:
            raise CommitRefusal("segment_range_of_another_tenant", "forbidden", asked.scope_id)
        retention = None
        if group is not None:
            if participants is None:
                raise CommitRefusal("accepted_change_missing", "unavailable", str(group))
            said = {"attempt": {"participants": participants}}
            retention = Retention(*stated_retention(said, asked.scope_id))
        found.append(Commit(int(sequence), None if group is None else str(group), retention))
    if [commit.sequence for commit in found] != list(range(asked.after + 1, asked.upto + 1)):
        raise CommitRefusal("segment_commits_missing", "unavailable", asked.scope_id)
    return tuple(found)


def cohorts(
    conn: Connection, tenant_id: str, asked: Range, bounds: Bounds | None = None
) -> tuple[Cohort, ...]:
    """The range cut into the longest ranges of one policy each, in order. Commits of no group go
    with what follows them, and at the end with what was before."""
    found: list[Cohort] = []
    after = asked.after
    for commit in commits_of(conn, tenant_id, asked, bounds or Bounds()):
        last = found[-1] if found else None
        if last is not None and commit.retention in (None, last.retention):
            found[-1] = Cohort(last.after, commit.sequence, last.retention)
        elif last is not None and last.retention is None:
            found[-1] = Cohort(last.after, commit.sequence, commit.retention)
        else:
            found.append(Cohort(after, commit.sequence, commit.retention))
        after = commit.sequence
    return tuple(found)


def read_content(
    conn: Connection, tenant_id: str, asked: Range, bounds: Bounds
) -> Content:  # fmt: skip
    """Every record of the range, complete or refused."""
    commits = commits_of(conn, tenant_id, asked, bounds)
    retained = {commit.retention for commit in commits} - {None}
    if len(retained) > 1:
        raise CommitRefusal("segment_retention_mixed", "invalid", asked.scope_id)
    groups = [commit.group_id for commit in commits if commit.group_id is not None]
    _require_bounded(conn, asked, groups, bounds)
    retention = next(iter(retained), None)
    assertions, lineage = _assertions(conn, tenant_id, asked, groups, retention, bounds)
    values = _values(asked, most=bounds.assertions + 1)
    entities = [(str(r[0]), int(r[1]), *map(str, r[2:]))
                for r in conn.execute(_ENTITIES, values).fetchall()]  # fmt: skip
    closures = [(str(r[0]), str(r[1]), int(r[2]), int(r[3]), *map(str, r[4:]))
                for r in conn.execute(_CLOSURES, values).fetchall()]  # fmt: skip
    for kind, listed in ((ENTITIES, entities), (CLOSURES, closures)):
        if len(listed) > bounds.assertions:
            raise _too_much(kind)
    made = {commit.sequence for commit in commits if commit.group_id is not None}
    if not {row[1] for row in entities} | {row[3] for row in closures} <= made:
        raise CommitRefusal("accepted_rows_differ", "unavailable", "a commit of no group")
    unordered = {ENTITIES: entities, ASSERTIONS: assertions, CLOSURES: closures, LINEAGE: lineage}
    rows = {kind: ordered(LAYOUTS[kind], listed) for kind, listed in unordered.items()}
    return Content(rows, len(commits), len(groups), retention)


def _require_bounded(
    conn: Connection, asked: Range, groups: list[str], bounds: Bounds
) -> None:  # fmt: skip
    """Before a body is sent."""
    if len(groups) > bounds.groups:
        raise _too_much(f"{len(groups)} groups")
    row = conn.execute(_OCTETS, {"groups": groups}).fetchone()
    if row is None or int(row[0]) > bounds.octets:
        raise _too_much("octets")
    if _counted(conn, asked) > bounds.assertions:
        raise _too_much("assertions")


def _counted(conn: Connection, asked: Range) -> int:
    row = conn.execute(_COUNTED, _values(asked)).fetchone()
    return 0 if row is None else int(row[0])


def _assertions(
    conn: Connection, tenant_id: str, asked: Range, groups: list[str], retention: Retention | None,
    bounds: Bounds,
) -> tuple[list[Row], list[Row]]:  # fmt: skip
    """The rows of the accepted assertions, and of everything that they rest on."""
    assertions: list[Row] = []
    lineage: list[Row] = []
    for group_id in groups:
        for accepted in read_accepted(conn, tenant_id, group_id) or ():
            if accepted.scope_id != asked.scope_id:
                continue  # of the group, in another scope: it is in a set of that one
            one, known, envelope = accepted.identity, accepted.sequence, accepted.envelope()
            kept = envelope["retention_ref"]
            if retention is None or (kept["id"], kept["version"]) != (
                retention.policy_id, retention.version,
            ):  # fmt: skip
                raise CommitRefusal("accepted_retention_differs", "unavailable", one.assertion_id)
            body = envelope["proposal"]
            subject, predicate = body["subject"], body["predicate"]
            name = (str(one.assertion_id), str(one.version), int(known))
            assertions.append((
                *name, group_id, subject["kind"], subject["id"], predicate["id"],
                predicate["version"], envelope["semantic_digest"], envelope["record_digest"],
                encode(envelope),
            ))  # fmt: skip
            lineage += [
                (*name, d.parent_kind, d.parent_id, d.parent_version, d.parent_scope, d.role,
                 d.dependency_kind, d.field_selector)
                for d in accepted.dependencies
            ]  # fmt: skip
            if len(lineage) > bounds.edges:
                raise _too_much("lineage edges")
    if len(assertions) != _counted(conn, asked):  # one whose commit no group made, or that moved
        raise CommitRefusal("accepted_rows_differ", "unavailable", asked.scope_id)
    return assertions, lineage


__all__ = [
    "Bounds",
    "Cohort",
    "Connection",
    "Content",
    "Range",
    "Retention",
    "cohorts",
    "commits_of",
    "read_content",
]
