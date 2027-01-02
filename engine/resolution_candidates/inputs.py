"""The accepted assertions that a search reads, on PostgreSQL, and whether they may be used
(ADR-344, ADR-347, ADR-350).

A population is every registered entity of one type and identity scope of which the tenant may use
at least one accepted assertion at the cut. ``eligible`` finds those assertions in the accepted rows
themselves, never in the index, which could lack one: it takes their names and, once each, their
uses, and no body. Nothing indexes those rows by entity, so it reads all of the tenant's. What it
finds is frozen by name. ``features`` reads exactly the frozen ones by their key, each with its
index row, which the one landed rule compares with the body (``index_row_state``). Two things can be
wrong with such a row. The index may not hold a value of this kind, and say so: the entity is then
``unseen`` in the pass that wanted it. Or the row is missing or is not its body's: that is damage,
and nothing is searched or told before the index is repaired.

Whether an assertion may be used is asked of the landed judge (``UsesNow``): its ``derive`` use is
current and no open repair holds it. Where nobody can say, nothing is searched or told.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, UseGate, visible_group
from engine.codec import encode
from engine.normalization import ReleaseHolds, UsesNow, Verdict, every, last_pass
from engine.semantic_acceptance import (
    ASSERTION,
    INDEX_COLUMNS,
    INDEX_JOINS,
    AssertionIdentity,
    index_row_state,
    semantic_digest,
)
from engine.semantic_eligibility import ObservedControl, StoredControls

from .declared import Side
from .passes import Feature

Connection = psycopg.Connection[Any]
Name = tuple[str, str]  # the ID and version of an accepted assertion
Clock = Callable[[Connection], datetime]
HELD: Final = "held"  # ``index_row_state``: the index holds the value
DAMAGED: Final = "not_projected"  # there is no row, or one that is not its body's
# The states of a value that say that there is none. The others say that one may be there.
ABSENT: Final = frozenset(
    {"explicit_null", "empty_string", "source_omitted", "not_in_schema", "xml_nil"}
)
_PARTS: Final = ("issuer", "namespace", "program", "epoch", "literal")
CHUNK: Final = 250  # how many assertions are read before the lease is renewed

_ACCEPTED: Final = (
    " FROM engine_p2.assertion_version v"
    " JOIN engine_p2.entity_anchor e ON e.entity_id = v.entity_id"
    " JOIN engine_p2.commit_group_member k"
    " ON k.scope_id = v.scope_id AND k.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = k.group_id"
)
_CUT: Final = "(%(cut)s::jsonb->>{}.scope_id)::bigint"
# One row for each use of a scope: the names it lets out.
_BY_USE: Final = (
    "SELECT r.scope_id, r.use,"
    ' array_agg(r.id ORDER BY r.id COLLATE "C", r.version COLLATE "C"),'
    ' array_agg(r.version ORDER BY r.id COLLATE "C", r.version COLLATE "C"){}'
    " FROM ({}) r GROUP BY 1, 2"
)
_NAMED: Final = (
    "SELECT v.scope_id::text AS scope_id, v.proposal_body->'current_policy_binding' AS use,"
    " v.assertion_id::text AS id, v.version::text AS version"
)
_ELIGIBLE: Final = _BY_USE.format(
    ", sum(r.octets)::bigint",
    _NAMED + ", octet_length(v.proposal_body::text) AS octets" + _ACCEPTED
    + " LEFT JOIN engine_p2.assertion_closure c"
    " ON c.assertion_id = v.assertion_id AND c.version = v.version"
    " WHERE v.scope_id = ANY(%(scopes)s::text[]) AND e.type_id = %(type)s"
    " AND e.type_version = %(type_version)s AND e.identity_scope = %(identity_scope)s"
    " AND v.known_from <= " + _CUT.format("v")
    + " AND e.created_sequence <= " + _CUT.format("e")
    + " AND (c.known_to IS NULL OR c.known_to > " + _CUT.format("v") + ")"
    " AND" + visible_group("%(tenant)s") + " LIMIT %(most)s"
).encode()  # fmt: skip
_FROZEN: Final = (
    " JOIN unnest(%(ids)s::text[], %(versions)s::text[]) AS frozen (id, version)"
    " ON v.assertion_id = frozen.id AND v.version = frozen.version"
)
_USES: Final = _BY_USE.format(
    "", _NAMED + _ACCEPTED + _FROZEN + " WHERE" + visible_group("%(tenant)s")
).encode()
_OWN: Final[Mapping[str, str]] = {
    "assertion_id": "v.assertion_id", "version": "v.version",
    "semantic_digest": "v.semantic_digest", "proposal_body": "v.proposal_body",
    "entity_id": "e.entity_id", "type_id": "e.type_id", "type_version": "e.type_version",
    "identity_scope": "e.identity_scope",
}  # fmt: skip
_COLUMNS: Final = {**_OWN, **INDEX_COLUMNS}
_FEATURES: Final = (
    "SELECT " + ", ".join(f"({c})" for c in _COLUMNS.values()) + _ACCEPTED + _FROZEN + INDEX_JOINS
    + " WHERE" + visible_group("%(tenant)s")
    + ' ORDER BY v.assertion_id COLLATE "C", v.version COLLATE "C"'
).encode()  # fmt: skip


@dataclass(frozen=True, slots=True)
class Under:
    """The assertions that one ``derive`` use lets out in one scope."""

    scope_id: str
    use: Any = field(repr=False)
    names: tuple[Name, ...]


@dataclass(frozen=True, slots=True)
class Bounds:
    """What one population may take, both of its sides together. A larger one is refused whole:
    nothing is a first part."""

    assertions: int = 5_000
    octets: int = 64 * 1024 * 1024


def eligible(
    conn: Connection, tenant_id: str, sides: Sequence[Side], vector: Sequence[tuple[str, int]],
    bounds: Bounds,
) -> tuple[Under, ...]:  # fmt: skip
    """Every accepted assertion about an entity of one of ``sides`` that is open at the cut."""
    found, assertions, octets = list[Under](), 0, 0
    for side in sides:
        rows = conn.execute(_ELIGIBLE, {
            "scopes": [scope for scope, _ in vector], "type": side.type[0],
            "type_version": side.type[1], "identity_scope": side.identity_scope,
            "cut": encode(dict(vector)).decode(), "tenant": tenant_id,
            "most": bounds.assertions + 1,
        }).fetchall()  # fmt: skip
        found += map(_under, rows)
        assertions += sum(len(row[2]) for row in rows)
        octets += sum(int(row[4]) for row in rows)
        if assertions > bounds.assertions or octets > bounds.octets:
            raise CommitRefusal("population_exceeds_bound", "unavailable")
    return tuple(found)


def uses_of(conn: Connection, tenant_id: str, names: Sequence[Name]) -> tuple[Under, ...]:
    """The uses of exactly ``names``. One that is not there any more is a missing row."""
    found = tuple(map(_under, conn.execute(_USES, _named(tenant_id, names)).fetchall()))
    if sorted(n for one in found for n in one.names) != sorted(names):
        raise CommitRefusal("accepted_rows_differ", "unavailable")
    return found


def _under(row: Sequence[Any]) -> Under:
    return Under(str(row[0]), row[1], tuple(zip(map(str, row[2]), map(str, row[3]), strict=True)))


def _named(tenant_id: str, names: Sequence[Name]) -> dict[str, Any]:
    ids, versions = [n for n, _ in names], [v for _, v in names]
    return {"ids": ids, "versions": versions, "tenant": tenant_id}


def features(
    conn: Connection, tenant_id: str, names: Sequence[Name],
    beat: Callable[[], object] = lambda: None,
) -> tuple[Feature, ...]:  # fmt: skip
    """What exactly ``names`` state, each compared with its own digest and its own index row.
    ``beat`` is called before each part that is read."""
    wanted, found = sorted(names), list[Feature]()
    for at in range(0, len(wanted), CHUNK):
        beat()
        rows = conn.execute(_FEATURES, _named(tenant_id, wanted[at : at + CHUNK])).fetchall()
        found += (_feature(dict(zip(_COLUMNS, row, strict=True))) for row in rows)
    if [one.source[:2] for one in found] != wanted:
        raise CommitRefusal("accepted_rows_differ", "unavailable")
    return tuple(found)


def _feature(got: Mapping[str, Any]) -> Feature:
    name, version = str(got["assertion_id"]), str(got["version"])
    body, digest = got["proposal_body"], str(got["semantic_digest"])
    if semantic_digest(AssertionIdentity(name, version), body) != digest:
        raise CommitRefusal("accepted_digest_differs", "unavailable", name)
    state = index_row_state(got, body, digest)
    if state == DAMAGED:
        raise CommitRefusal("accepted_index_differs", "unavailable", name)
    polarity, identifier, target = str(body["polarity"]), None, None
    if state == HELD and polarity == "asserts" and got["identifier_id"] is not None:
        identifier = {part: got[f"identifier_{part}"] for part in _PARTS}
    if state == HELD and polarity == "asserts" and got["target_record_id"] is not None:
        target = str(got["target_record_id"])
    predicate = body["predicate"]
    return Feature(
        str(got["entity_id"]), (str(got["type_id"]), str(got["type_version"])),
        str(got["identity_scope"]), (name, version, digest),
        (str(predicate["id"]), str(predicate["version"])),
        unseen_value(polarity, str(got["value_state"]), held=state == HELD),
        identifier, target,
    )  # fmt: skip


def unseen_value(polarity: str, value_state: str, *, held: bool) -> bool:
    """Whether the assertion may state a value that is not here: it states one that the index does
    not hold, its state is no true absence (``ABSENT``), or nobody knows whether it holds. What it
    denies is no value that it has."""
    if polarity == "denies":
        return False
    if polarity != "asserts":
        return True
    return value_state not in ABSENT and not (held and value_state == "present")


@dataclass(frozen=True, slots=True)
class Judge:
    """Who says whether an assertion may be used now: the landed use gate, controls and repairs."""

    gate: UseGate | None
    controls: StoredControls
    holds: ReleaseHolds | None

    def admitted(
        self, conn: Connection, tenant_id: str, under: Sequence[Under], clock: Clock
    ) -> tuple[Name, ...]:
        """Those of ``under`` that may be used at this moment, by the current witness. Refused where
        nobody can say it of one. What may not be used is left out and named nowhere."""
        uses = self._last(conn, tenant_id, under, clock)
        found, unknown = [], False
        for name, verdict in _judged(uses, under):
            unknown = unknown or verdict is None
            found += [name] if verdict is True else []
        if unknown:
            raise CommitRefusal("current_use_unknown", "unavailable")
        return tuple(sorted(found))

    def all_stand(
        self, conn: Connection, tenant_id: str, under: Sequence[Under], clock: Clock,
        named: Iterable[tuple[str, tuple[str, str, str]]] = (),
    ) -> Verdict:  # fmt: skip
        """Whether all of ``under`` may be used now and no open repair names one of ``named``, each
        with its scope. An empty population rests on nothing that could be withheld."""
        uses = self._last(conn, tenant_id, under, clock)
        verdicts = [verdict for _, verdict in _judged(uses, under)]
        verdicts += [uses.unnamed(node, scope) for scope, node in named]
        return every(verdicts) if verdicts else True

    def stored(
        self, conn: Connection, tenant_id: str, under: Sequence[Under], now: datetime
    ) -> Verdict:
        """``all_stand`` by the stored rows of a read-only snapshot, without a witness."""
        uses = UsesNow(self.gate, self.controls, self.holds, conn, tenant_id, now, False, {})
        verdicts = [verdict for _, verdict in _judged(uses, under)]
        return every(verdicts) if verdicts else True

    def _last(
        self, conn: Connection, tenant_id: str, under: Sequence[Under], clock: Clock
    ) -> UsesNow:
        scopes: dict[str, ObservedControl | None] = {}

        def uses() -> UsesNow:
            return UsesNow(self.gate, self.controls, self.holds, conn, tenant_id, clock(conn), True,
                           scopes)  # fmt: skip

        return last_pass(uses, (one.scope_id for one in under))


def _judged(uses: UsesNow, under: Sequence[Under]) -> list[tuple[Name, Verdict]]:
    found = []
    for one in under:
        use = None if one.use is None else uses.current(one.use, one.scope_id)
        for name in one.names:
            found.append((name, every([use, uses.free((ASSERTION, *name))])))
    return found


__all__ = [
    "ABSENT",
    "Bounds",
    "Clock",
    "Connection",
    "Judge",
    "Name",
    "Under",
    "eligible",
    "features",
    "unseen_value",
    "uses_of",
]
