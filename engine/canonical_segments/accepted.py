"""The accepted records of one scope and range of commits, from the rows that are the authority
(ADR-334, ADR-340).

A range is ``(after, upto]`` of one control scope. Every commit of it is there, and each that an
accepted group made is the tenant's, for a file is of one tenant; another tenant's commit is told
like one that is missing. A commit that no group made (an installation's first one) has no record
of these kinds. Every group is read whole (``read_accepted``), so an assertion that contradicts its
body, its change or its lineage manifest is refused and never copied. Entities and closures are
taken as they stand, if a group made their commit: no landed reader compares them with a change.

One range is kept under one retention policy. ``cohorts`` says how a longer one is to be cut.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    CommitRefusal,
    Part,
    parts_of,
    stored_frontier,
    visible_group,
)
from engine.canonical_content import ContentLimits
from engine.causal_lineage import ASSERTION
from engine.codec import encode
from engine.semantic_acceptance import read_accepted, stated_retention

from .content import index_entry, ordered
from .files import DECODED_MAX
from .layouts import ASSERTIONS, CLOSURES, ENTITIES, LAYOUTS, LINEAGE, Row

Connection = psycopg.Connection[Any]


@dataclass(frozen=True, slots=True)
class Bounds:
    """How much may go together. More is refused whole: nothing is sampled (08 §4).

    ``groups``, ``assertions``, ``octets`` and ``edges`` say how many commits go into one set. They
    are not asked of a range with one change: that one has been accepted as it is, within the
    limits of its content (``ContentLimits``), and can be cut no further. The others are asked of
    every set."""

    commits: int = 10_000
    groups: int = 1_000
    assertions: int = 5_000
    octets: int = 64 * 1024 * 1024  # of everything that is read of the changes
    edges: int = 200_000
    file_octets: int = 256 * 1024 * 1024  # of one file, as it is stored
    decoded_octets: int = DECODED_MAX  # of one file, as it is read
    frontier: int = 512  # scopes that the commits of a set stand on
    sets: int = 1_000  # of one scope
    base_keys: int = 200_000  # of the sets before
    plans: int = 10_000  # of one scope: as many as are listed, and no more are recorded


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
    """The rows of each content file, in their order. ``vector``: what the last commit that a group
    made stands on, which is no less than what any commit before it stands on. ``left_out``: what
    the range accepted that no file holds (``left_out``)."""

    rows: Mapping[str, tuple[Row, ...]]
    commits: int
    groups: int
    vector: Mapping[str, int] = field(default_factory=dict)
    left_out: Mapping[str, int] = field(default_factory=dict)


# Of each change only the policies that it stated to store the scope's records under.
_COMMITS: Final = (
    "SELECT p.sequence, n.group_id, g.group_id, jsonb_path_query_array(s.proposal_body,"
    " '$.attempt.participants[*] ? (@.scope_id == $scope).current_policy_bindings[*]"
    ' ? (@.gate_act == "store").retention_ref\','
    " jsonb_build_object('scope', %(scope)s::text))"
    " FROM g2_contract.commit_point p LEFT JOIN engine_p2.commit_group_member n"
    " ON n.scope_id = p.scope_id AND n.knowledge_sequence = p.sequence"
    " LEFT JOIN engine_p2.commit_group g ON g.group_id = n.group_id AND"
    + visible_group("%(tenant)s")
    + " LEFT JOIN engine_p2.change_set s ON s.group_id = g.group_id AND s.scope_id = n.scope_id"
    " WHERE p.scope_id = %(scope)s AND p.sequence > %(after)s AND p.sequence <= %(upto)s"
    " ORDER BY p.sequence LIMIT %(most)s"
).encode()
# What reading the groups takes: of every member scope the assertions and the change, and of each
# change the content, allocation and lineage manifests with their partitions.
_OCTETS: Final = (
    b"WITH named AS (SELECT DISTINCT s.group_id, r.ref->>'kind' AS kind, r.ref->>'id' AS id,"
    b" r.ref->>'version' AS version FROM engine_p2.change_set s, LATERAL (VALUES"
    b" (s.proposal_body#>'{effect,proposed_content_manifest}'),"
    b" (s.proposal_body#>'{effect,allocation_manifest_ref}'),"
    b" (s.proposal_body#>'{effect,lineage_manifest}')) r(ref) WHERE s.group_id = ANY(%(groups)s)),"
    b" manifests AS (SELECT n.group_id, a.body FROM named n JOIN engine_p2.artifact_version a"
    b" ON (a.kind, a.artifact_id, a.version) = (n.kind, n.id, n.version)),"
    b" parts AS (SELECT a.body FROM (SELECT DISTINCT m.group_id, p.ref->>'kind' AS kind,"
    b" p.ref->>'id' AS id, p.ref->>'version' AS version FROM manifests m,"
    b" LATERAL jsonb_path_query(m.body, '$.partitions[*].partition_ref') p(ref)) q"
    b" JOIN engine_p2.artifact_version a"
    b" ON (a.kind, a.artifact_id, a.version) = (q.kind, q.id, q.version))"
    b" SELECT (SELECT coalesce(sum(octet_length(v.proposal_body::text)), 0)"
    b" FROM engine_p2.commit_group_member n JOIN engine_p2.assertion_version v"
    b" ON v.scope_id = n.scope_id AND v.known_from = n.knowledge_sequence"
    b" WHERE n.group_id = ANY(%(groups)s))"
    b" + (SELECT coalesce(sum(octet_length(s.proposal_body::text)), 0) FROM engine_p2.change_set s"
    b" WHERE s.group_id = ANY(%(groups)s))"
    b" + (SELECT coalesce(sum(octet_length(body::text)), 0) FROM manifests)"
    b" + (SELECT coalesce(sum(octet_length(body::text)), 0) FROM parts)"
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
# The use that each assertion rests on, and for a commit that has entities or closures, which name
# no use, those that its change stored the scope's records under.
_USES: Final = (
    "SELECT DISTINCT b.use#>'{f1_evaluation,request_scope,resource_versions}',"
    " b.use#>'{f1_evaluation,request_scope,field_policy_versions}' FROM ("
    "SELECT proposal_body->'current_policy_binding' AS use FROM engine_p2.assertion_version"
    + _IN_RANGE.format(at="known_from")
    + " UNION ALL SELECT jsonb_path_query(s.proposal_body,"
    " '$.attempt.participants[*] ? (@.scope_id == $scope).current_policy_bindings[*]"
    ' ? (@.gate_act == "store")\','
    " jsonb_build_object('scope', s.scope_id::text)) FROM engine_p2.change_set s"
    " WHERE s.scope_id = %(scope)s AND s.knowledge_sequence IN ("
    "SELECT created_sequence FROM engine_p2.entity_anchor"
    + _IN_RANGE.format(at="created_sequence")
    + " UNION SELECT known_to FROM engine_p2.assertion_closure"
    + _IN_RANGE.format(at="known_to")
    + ")) b"
).encode()
_ASSERTION_KEYS: Final = (
    "SELECT assertion_id, version, known_from, semantic_digest FROM engine_p2.assertion_version"
    + _IN_RANGE.format(at="known_from")
    + " LIMIT %(most)s"
).encode()
_LEFT_OUT: Final = (
    "SELECT kind, count(*) FROM engine_p2.accepted_artifact"
    + _IN_RANGE.format(at="knowledge_sequence")
    + " GROUP BY kind UNION ALL SELECT 'D201.SourceRecordHandleV2', count(*)"
    " FROM engine_p2.native_handle_v2"
    + _IN_RANGE.format(at="created_sequence")
    + " UNION ALL SELECT 'NativeHandleAttachment', count(*) FROM engine_p2.native_handle_attachment"
    + _IN_RANGE.format(at="accepted_sequence")
    + " UNION ALL SELECT 'native_entity_link', count(*) FROM engine_p2.native_entity_link"
    + _IN_RANGE.format(at="knowledge_sequence")
).encode()


def _too_much(what: str) -> CommitRefusal:
    return CommitRefusal("segment_exceeds_bound", "unavailable", what)


def _values(asked: Range, **more: Any) -> dict[str, Any]:
    return {"scope": asked.scope_id, "after": asked.after, "upto": asked.upto} | more


def commits_of(
    conn: Connection, tenant_id: str, asked: Range, bounds: Bounds
) -> tuple[Commit, ...]:
    """Every commit of the range, in order. One of another tenant is told like one that is not
    there."""
    if asked.upto - asked.after > bounds.commits:
        raise _too_much(f"{asked.upto - asked.after} commits")
    values = _values(asked, tenant=tenant_id, most=bounds.commits + 1)
    found = []
    for sequence, made_by, group, policies in conn.execute(_COMMITS, values).fetchall():
        if made_by is not None and group is None:
            continue
        retention = None
        if group is not None:
            if policies is None:
                raise CommitRefusal("accepted_change_missing", "unavailable", str(group))
            bindings = [{"gate_act": "store", "retention_ref": named} for named in policies]
            own = {"scope_id": asked.scope_id, "current_policy_bindings": bindings}
            said = {"attempt": {"participants": [own]}}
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


def retention_of(asked: Range, commits: Sequence[Commit]) -> Retention | None:
    """The one policy of the range. ``None``: no group made any commit of it."""
    retained = {commit.retention for commit in commits} - {None}
    if len(retained) > 1:
        raise CommitRefusal("segment_retention_mixed", "invalid", asked.scope_id)
    return next(iter(retained), None)


def stored_parts(conn: Connection, asked: Range) -> frozenset[Part]:
    """The resources and field policies of every record in the range (ADR-340 §1), before a body is
    read. An assertion names its own. An entity or a closure names none; what covers it is what its
    change was permitted to store in the scope."""
    found: set[Part] = set()
    for resources, policies in conn.execute(_USES, _values(asked)).fetchall():
        if not resources or not policies:
            raise CommitRefusal("accepted_rows_differ", "unavailable", "a record without a use")
        scope = {"resource_versions": resources, "field_policy_versions": policies}
        found |= parts_of({"f1_evaluation": {"request_scope": scope}})
    return frozenset(found)


def read_entities(conn: Connection, asked: Range, most: int) -> list[Row]:
    rows = conn.execute(_ENTITIES, _values(asked, most=most + 1)).fetchall()
    return _bounded(ENTITIES, [(str(r[0]), int(r[1]), *map(str, r[2:])) for r in rows], most)


def read_closures(conn: Connection, asked: Range, most: int) -> list[Row]:
    rows = conn.execute(_CLOSURES, _values(asked, most=most + 1)).fetchall()
    exact = [(str(r[0]), str(r[1]), int(r[2]), int(r[3]), *map(str, r[4:])) for r in rows]
    return _bounded(CLOSURES, exact, most)


def read_keys(conn: Connection, asked: Range, most: int) -> list[Row]:
    """What a key index says of every record of the range, but for where it is (``index_entry``).
    No body is read: an assertion's hash is the digest that was accepted with it."""
    held = conn.execute(_ASSERTION_KEYS, _values(asked, most=most + 1)).fetchall()
    found = [(ASSERTION, str(r[0]), str(r[1]), int(r[2]), str(r[3])) for r in held]
    _bounded(ASSERTIONS, found, most)
    found += [index_entry(ENTITIES, row) for row in read_entities(conn, asked, most)]
    found += [index_entry(CLOSURES, row) for row in read_closures(conn, asked, most)]
    return found


def _bounded(what: str, rows: list[Row], most: int) -> list[Row]:
    if len(rows) > most:
        raise _too_much(what)
    return rows


def left_out(conn: Connection, asked: Range) -> dict[str, int]:
    """How many records of other kinds the range accepted, by kind: the accepted artifacts, with
    the manifests themselves, and the native handles, attachments and links. Native observations
    and batches have no commit by which they could be counted."""
    found: dict[str, int] = {}
    for kind, count in conn.execute(_LEFT_OUT, _values(asked)).fetchall():
        if count:  # an attachment may be in both tables, and is one
            found[str(kind)] = max(int(count), found.get(str(kind), 0))
    return found


def read_content(
    conn: Connection, tenant_id: str, asked: Range, commits: Sequence[Commit], bounds: Bounds,
    limits: ContentLimits,
) -> Content:  # fmt: skip
    """Every record of the range, complete or refused. ``limits``: those of the validator that
    accepted its changes, or the largest of several."""
    groups = [commit.group_id for commit in commits if commit.group_id is not None]
    together = len(groups) > 1
    if together:
        _require_bounded(conn, asked, groups, bounds)
    assertions, lineage = _assertions(
        conn, tenant_id, asked, groups, bounds.edges if together else None, limits
    )
    most = bounds.assertions if together else limits.max_items
    entities = read_entities(conn, asked, most)
    closures = read_closures(conn, asked, most)
    made = {commit.sequence for commit in commits if commit.group_id is not None}
    if not {row[1] for row in entities} | {row[3] for row in closures} <= made:
        raise CommitRefusal("accepted_rows_differ", "unavailable", "a commit of no group")
    unordered = {ENTITIES: entities, ASSERTIONS: assertions, CLOSURES: closures, LINEAGE: lineage}
    rows = {kind: ordered(LAYOUTS[kind], listed) for kind, listed in unordered.items()}
    vector = _vector(conn, asked, max(made, default=None), bounds)
    return Content(rows, len(commits), len(groups), vector, left_out(conn, asked))


def _vector(conn: Connection, asked: Range, at: int | None, bounds: Bounds) -> dict[str, int]:
    vector = None if at is None else stored_frontier(conn, (asked.scope_id, at))
    if vector is None:
        raise CommitRefusal("frontier_unavailable", "unavailable", asked.scope_id)
    if len(vector) > bounds.frontier:
        raise _too_much(f"{len(vector)} scopes")
    return vector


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
    conn: Connection, tenant_id: str, asked: Range, groups: list[str], edges: int | None,
    limits: ContentLimits,
) -> tuple[list[Row], list[Row]]:  # fmt: skip
    """The rows of the accepted assertions, and of everything that they rest on."""
    assertions: list[Row] = []
    lineage: list[Row] = []
    for group_id in groups:
        for accepted in read_accepted(conn, tenant_id, group_id, limits) or ():
            if accepted.scope_id != asked.scope_id:
                continue  # of the group, in another scope: it is in a set of that one
            one, known, envelope = accepted.identity, accepted.sequence, accepted.envelope()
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
            if edges is not None and len(lineage) > edges:
                raise _too_much("lineage edges")
    if len(assertions) != _counted(conn, asked):  # one whose commit no group made, or that moved
        raise CommitRefusal("accepted_rows_differ", "unavailable", asked.scope_id)
    return assertions, lineage


__all__ = [
    "Bounds",
    "Cohort",
    "Commit",
    "Connection",
    "Content",
    "Range",
    "Retention",
    "cohorts",
    "commits_of",
    "left_out",
    "read_closures",
    "read_content",
    "read_entities",
    "read_keys",
    "retention_of",
    "stored_parts",
]
