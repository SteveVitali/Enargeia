"""A segment store in memory that can lose, damage, truncate and replay what it was given, and
accepted records in memory, for the tests of ``engine.canonical_segments``. Synthetic fixture state
only: nothing here was ever accepted, and no object store was ever asked."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Any, Final

from psycopg import sql

from engine.canonical_segments import (
    LAYOUTS,
    Authority,
    LocationTaken,
    Plan,
    Range,
    SegmentReader,
    SegmentSet,
    SegmentSets,
    StoredBytes,
)
from engine.canonical_segments.accepted import Content, Retention
from engine.canonical_segments.content import ordered
from engine.canonical_segments.layouts import (
    ASSERTIONS,
    CLOSURES,
    ENTITIES,
    KINDS,
    LINEAGE,
    Row,
)
from engine.codec import VersionRef, encode
from engine.semantic_acceptance import ASSERTION, AssertionIdentity
from engine.semantic_acceptance.envelopes import envelope_of

from .canonical_commits import TENANT, CommitWorld, FixtureUse, d201_example, gates
from .canonical_commits import _d201 as d201_fixtures

Doc = dict[str, Any]
STORE: Final = "fixture-store"
PRODUCER: Final = VersionRef("SegmentWriter", "segment-writer", "1", "5" * 64)
RETAINED: Final = Retention("scenario-retention", "1")  # what the journey's change states
PARENT: Final = ("C201.NativeObservationV2", "native-v2-1", "")


@dataclass
class FixtureStore:
    """``SegmentStore`` in memory. ``stop_after``: how many more writes succeed before one fails.
    ``kept_then_lost``: whether the one that fails was kept all the same. ``versions``: what a
    location has had, the last one being there now. ``named``: whether the store has a name for each
    of them (``v1``, ``v2``), by which it gives an older one too."""

    store_id: str = STORE
    stop_after: int | None = None
    kept_then_lost: bool = False
    named: bool = False
    versions: dict[str, list[bytes]] = field(default_factory=dict)
    puts: list[str] = field(default_factory=list)
    seconds: list[float] = field(default_factory=list)  # how long each call was given
    answers: Any = None  # what ``get`` says instead, or raises
    after_put: Callable[[], None] = lambda: None  # what happens once a file was written
    before_get: Callable[[], None] = lambda: None  # once, before the next file is read

    def put(self, location: str, data: bytes, seconds: float) -> None:
        self.seconds.append(seconds)
        if self.stop_after == 0:
            if self.kept_then_lost:
                self.versions.setdefault(location, [data])
            raise TimeoutError("the store did not answer")
        if self.versions.get(location):
            raise LocationTaken(location)
        if self.stop_after is not None:
            self.stop_after -= 1
        self.versions[location] = [data]
        self.puts.append(location)
        self.after_put()

    def get(
        self, location: str, version: str | None, most: int, seconds: float
    ) -> StoredBytes | None:
        self.seconds.append(seconds)
        happens, self.before_get = self.before_get, lambda: None
        happens()
        if isinstance(self.answers, BaseException):
            raise self.answers
        if self.answers is not None:
            return self.answers  # type: ignore[no-any-return]
        held = self.versions.get(location)
        if not held:
            return None
        if not self.named:
            return StoredBytes(held[-1][:most])
        at = len(held) if version is None else int(version.removeprefix("v"))
        return StoredBytes(held[at - 1][:most], f"v{at}")

    def now(self, location: str) -> bytes:
        return self.versions[location][-1]

    def replace(self, location: str, data: bytes) -> None:
        """What a store that keeps its promises never does."""
        assert self.now(location) != data
        self.versions[location].append(data)

    def damage(self, location: str) -> None:
        data = self.now(location)
        middle = len(data) // 2
        self.replace(location, data[:middle] + bytes([data[middle] ^ 1]) + data[middle + 1 :])

    def truncate(self, location: str) -> None:
        self.replace(location, self.now(location)[:-1])

    def lose(self, location: str) -> None:
        del self.versions[location]


def store_use(epoch: int = 3, **changes: Any) -> Doc:
    """The fixture's store use, which names the retention policy of the journey's change."""
    found: Doc = copy.deepcopy(d201_fixtures()["current_use_bindings"]["store"])
    found["f1_evaluation"]["policy_epoch"] = found["current_policy_epoch_at_gate"] = epoch
    return found | changes


def narrowed(member: str, *kept: int) -> Doc:
    """The fixture's store use with only some of its resources or field policies, or, if none is
    ``kept``, with another one instead."""
    found = store_use()
    scope = found["f1_evaluation"]["request_scope"]
    scope[member] = [scope[member][at] for at in kept] or [{"id": "another", "version": "1"}]
    return found


def proposal(**changes: Any) -> Doc:
    """The body of D201's accepted status assertion."""
    return dict(d201_example(10)["instance"]["proposal"]) | changes


def assertion_row(
    name: str, known_from: int = 1, body: Mapping[str, Any] | None = None, version: str = "1"
) -> Row:
    """The row of one accepted assertion of scope A, its envelope and digests exact."""
    given = dict(proposal() if body is None else body)
    envelope = envelope_of(
        AssertionIdentity(name, version), given, ("A", known_from), f"group-{known_from}",
        VersionRef("retention_policy", RETAINED.policy_id, RETAINED.version, "9" * 64),
    )  # fmt: skip
    return (
        name, version, known_from, f"group-{known_from}", given["subject"]["kind"],
        given["subject"]["id"], given["predicate"]["id"], given["predicate"]["version"],
        envelope["semantic_digest"], envelope["record_digest"], encode(envelope),
    )  # fmt: skip


def edge_row(
    name: str, parent: tuple[str, str, str] = PARENT, known_from: int = 1, *, role: str = "value",
    kind: str = "evidence", selector: str = "/support/0", scope: str = "A",
) -> Row:  # fmt: skip
    return (name, "1", known_from, *parent, scope, role, kind, selector)


def on_assertion(name: str) -> tuple[str, str, str]:
    return ASSERTION, name, "1"


def entity_row(name: str, known_from: int = 1) -> Row:
    return (name, known_from, "Permit", "1", "fixture", "source_described")


def closure_row(
    name: str, known_from: int, known_to: int, cause: str = "semantic_retracted"
) -> Row:  # fmt: skip
    return (name, "1", known_from, known_to, cause, f"decision-{name}")


def content_of(
    names: Sequence[str] = ("one", "three", "two"), *, known_from: int = 1,
    edges: Sequence[Row] = (), closures: Sequence[Row] = (), entities: Sequence[Row] = (),
) -> Content:  # fmt: skip
    """The records of a range in which each of ``names`` was accepted, each resting on the fixture's
    observation beside ``edges``."""
    listed: dict[str, Sequence[Row]] = {
        ENTITIES: entities, CLOSURES: closures,
        ASSERTIONS: [assertion_row(name, known_from) for name in names],
        LINEAGE: [*(edge_row(name, known_from=known_from) for name in names), *edges],
    }  # fmt: skip
    rows = {kind: ordered(LAYOUTS[kind], one) for kind, one in listed.items()}
    return Content(rows, 1, 1, {"A": known_from}, {})


def file_names(prefix: str = "x") -> dict[str, Doc]:
    """What a plan says of its files."""
    return {
        kind: {"kind": kind, "segment_id": f"segment-{prefix}-{kind}",
               "object_id": f"object-{prefix}-{kind}", "copy_id": f"copy-{prefix}-{kind}",
               "location": f"s-{prefix}-{kind}"}
        for kind in KINDS
    }  # fmt: skip


def answering(rows: Sequence[Any]) -> Any:
    """A connection that answers every question with ``rows``."""
    found = [*rows]
    return SimpleNamespace(execute=lambda *_: SimpleNamespace(
        fetchall=lambda: found, fetchone=lambda: found[0] if found else None))  # fmt: skip


SEGMENT_TABLES: Final = (
    "object_representation", "object_copy", "canonical_segment", "segment_member",
)  # fmt: skip


class SegmentWorld:
    """Accepted records on PostgreSQL (A:2, B:2), a store in memory, and a running job for each
    scope whose budget root is opened now: whatever ran before, it still pays."""

    def __init__(self, connect: Callable[[], Any]) -> None:
        self.connect = connect
        self.conn = connect()
        self.store = FixtureStore()
        self.use = FixtureUse()
        world = CommitWorld(self.conn)
        self.fences = {}
        for scope in ("A", "B"):
            job = f"job-segment-{scope}"
            world.root(job, scope, f"cancel-{job}", ledger=f"ledger-{job}")
            self.fences[scope] = world.claim(job, scope=scope).fence
        self.conn.commit()

    @property
    def sets(self) -> SegmentSets:
        return SegmentSets(self.store, gates(self.use), PRODUCER)

    @property
    def reader(self) -> SegmentReader:
        return SegmentReader(self.store, gates(self.use))

    def authority(self, scope: str = "A", **changes: Any) -> Authority:
        given = Authority(f"job-segment-{scope}", self.fences[scope], 3, (store_use(),))
        return replace(given, **changes)

    def write(
        self, scope: str = "A", after: int = 0, upto: int = 2, conn: Any = None
    ) -> SegmentSet:
        found = conn or self.conn
        return self.sets.write(found, TENANT, Range(scope, after, upto), self.authority(scope))

    def planned(
        self, sets: SegmentSets | None = None, after: int = 0, upto: int = 2, **changes: Any
    ) -> Plan:
        """A recorded plan of the range whose files are all in the store."""
        found, authority = sets or self.sets, self.authority()
        prepared = found.plan(self.conn, TENANT, Range("A", after, upto), authority, **changes)
        self.conn.commit()
        found.stage(self.conn, TENANT, prepared, authority)
        assert prepared.plan is not None
        return prepared.plan

    def staged(self, conn: Any = None) -> list[tuple[int, str]]:
        """Each attempt in scope A with what became of its files."""
        given = conn or self.conn
        found = self.sets.staged(given, TENANT, "A")
        given.commit()
        assert len(found) % len(KINDS) == 0
        return sorted({(one.attempt, one.state) for one in found})

    def x(self, query: str, *params: object) -> None:
        """One change of one row, committed: what nobody is to do, and the tests do."""
        assert self.conn.execute(query.encode(), params).rowcount == 1, query
        self.conn.commit()

    def counts(self) -> dict[str, int]:
        """The rows of every table of the two contracts and of the engine."""
        tables = self.conn.execute(
            b"SELECT schemaname, tablename FROM pg_tables"
            b" WHERE schemaname IN ('engine_p2', 'g2_contract', 'j1_contract')"
        ).fetchall()
        found = {}
        for schema, table in tables:
            row = self.conn.execute(
                sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(schema, table))
            ).fetchone()
            found[f"{schema}.{table}"] = int(row[0])
        self.conn.commit()
        return found
