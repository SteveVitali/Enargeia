"""Planning a set and writing its files (08 §5, "Stage"; ADR-336, ADR-337).

The plan is recorded and committed before a byte is written. It names the range, what the set
before it is, what each file will mean, and the random IDs and locations of the six files, minted
once. So whatever is in the store afterwards is accounted for, whoever stopped and wherever.

Nothing that is staged can be read: a reader starts from the members of a sealed set, and a plan is
none. The same work finds its plan again and goes on with it. A file that is there already is used
if it is exactly the one that would be written, octet by octet; another one is left where it is, and
the work goes on under a new attempt with new names. Nothing is ever replaced or deleted here; what
attempts have left is told by ``staged_files`` to whoever disposes of it.
"""

from __future__ import annotations

import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Builder
from engine.codec import VersionRef

from .accepted import Bounds, Connection, Content, Range, Retention
from .content import index_rows, semantic_digest
from .files import ROW_GROUP_ROWS, write_file
from .layouts import FORMAT, KINDS, LAYOUT_DIGEST, LAYOUTS, Row
from .record_store import PLAN, read_records, store_record
from .sets import Doc, SegmentSet, set_id_of
from .stores import LocationTaken, SegmentStore, StoredBytes, fetch

ATTEMPTS_MAX: Final = 8  # of one set; then somebody has to look at the store
State = Literal["sealed", "open", "superseded"]


class StagedDiffers(CommitRefusal):
    """At a location of the plan is something else than its file."""

    def __init__(self, kind: str) -> None:
        super().__init__("segment_staged_bytes_differ", "unavailable", kind)


@dataclass(frozen=True, slots=True)
class Plan:
    """One recorded attempt at a set."""

    ref: VersionRef
    _body: Doc = field(repr=False)

    @property
    def set_id(self) -> str:
        return str(self._body["set_id"])

    @property
    def attempt(self) -> int:
        return int(self._body["attempt"])

    @property
    def asked(self) -> Range:
        return Range(self._body["scope_id"], self._body["after"], self._body["upto"])

    @property
    def retention(self) -> Retention:
        kept = self._body["retention"]
        return Retention(kept["id"], kept["version"])

    def body(self) -> dict[str, Any]:
        return dict(self._body)

    def files(self) -> dict[str, Doc]:
        return {str(f["kind"]): f for f in self._body["files"]}


@dataclass(frozen=True, slots=True)
class PlannedFile:
    """A file as it is to be: what it means, and its exact octets."""

    kind: str
    rows: tuple[Row, ...] = field(repr=False)
    semantic_digest: str
    data: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class StagedFile:
    """Where an attempt has written, or may have."""

    set_id: str
    attempt: int
    kind: str
    object_id: str
    store_id: str
    location: str
    state: State


def planned_files(
    content: Content, files: Mapping[str, Doc], bounds: Bounds
) -> tuple[PlannedFile, ...]:
    """The six files of ``content`` under the names of a plan, in the order of their writing."""
    names = {kind: str(files[kind]["segment_id"]) for kind in KINDS}
    rows = dict(content.rows) | index_rows(content.rows, names, ROW_GROUP_ROWS)
    found = tuple(
        PlannedFile(kind, rows[kind], semantic_digest(LAYOUTS[kind], rows[kind]),
                    write_file(LAYOUTS[kind], rows[kind]))
        for kind in KINDS
    )  # fmt: skip
    if large := [file.kind for file in found if len(file.data) > bounds.octets]:
        raise CommitRefusal("segment_exceeds_bound", "unavailable", large[0])
    return found


def read_plans(
    conn: Connection, tenant_id: str, scope_id: str, set_id: str | None, most: int
) -> tuple[Plan, ...]:
    """The attempts at the set, or at every set of the scope, the last one of each last."""
    found = read_records(conn, scope_id, PLAN, tenant_id, most, set_id)
    plans = [Plan(ref, body) for ref, body in found.values()]
    return tuple(sorted(plans, key=lambda plan: (plan.set_id, plan.attempt)))


def plan_attempt(
    conn: Connection, tenant_id: str, asked: Range, content: Content, retention: Retention,
    base: SegmentSet | None, producer: VersionRef, store_id: str, epoch: int, now: datetime, *,
    fresh: bool,
) -> Plan:  # fmt: skip
    """The attempt to go on with, or a new one: if there is none, if it was for another epoch, base
    or store, or with ``fresh``. The same range always has the same records, so an attempt that
    expected others is refused: one of the two readings was wrong."""
    set_id = set_id_of(tenant_id, asked)
    earlier = read_plans(conn, tenant_id, asked.scope_id, set_id, ATTEMPTS_MAX)
    meant = {kind: {"records": len(rows), "semantic_digest": semantic_digest(LAYOUTS[kind], rows)}
             for kind, rows in content.rows.items()}  # fmt: skip
    standing = {
        "policy_epoch": epoch, "base": None if base is None else base.manifest.to_json(),
        "store_id": store_id, "layouts": LAYOUT_DIGEST, "producer": producer.to_json(),
    }  # fmt: skip
    for plan in earlier:
        if plan.body()["content"] != meant or plan.retention != retention:
            raise CommitRefusal("segment_content_differs", "conflict", set_id)
    if earlier and not fresh:
        last = earlier[-1]
        if all(last.body()[name] == value for name, value in standing.items()):
            return last
    attempt = len(earlier) + 1
    if attempt > ATTEMPTS_MAX:
        raise CommitRefusal("segment_attempts_exhausted", "unavailable", set_id)
    body = {
        "set_id": set_id, "attempt": attempt, "tenant_id": tenant_id, "scope_id": asked.scope_id,
        "after": asked.after, "upto": asked.upto, "format": FORMAT,
        "retention": retention.to_json(), "content": meant,
        "files": [{"kind": kind, "segment_id": _minted("segment"), "object_id": _minted("object"),
                   "copy_id": _minted("copy"), "location": _minted("s")} for kind in KINDS],
        **standing,
    }  # fmt: skip
    writer = Builder(asked.scope_id, producer, retention.policy_id)
    store_record(conn, writer, body, PLAN, f"{set_id}-{attempt}", now)
    return read_plans(conn, tenant_id, asked.scope_id, set_id, ATTEMPTS_MAX)[-1]


def _minted(what: str) -> str:
    """A random name. It is made of nothing that the file is about."""
    return f"{what}-{secrets.token_hex(16)}"


def stage_file(store: SegmentStore, planned: Doc, file: PlannedFile) -> None:
    """Write one file where the plan says, unless it is there. Whether a write that failed did
    something is found out by the next one."""
    try:
        store.put(str(planned["location"]), file.data)
    except LocationTaken:
        staged_bytes(store, planned, file)
    except Exception:
        raise CommitRefusal("segment_store_unavailable", "unavailable", file.kind) from None


def staged_bytes(store: SegmentStore, planned: Doc, file: PlannedFile) -> StoredBytes:
    """What the store has for the file, which is exactly the file. Refused otherwise."""
    found = fetch(store, str(planned["location"]), None, len(file.data))
    if found.data != file.data:
        raise StagedDiffers(file.kind)
    return found


def staged_files(
    conn: Connection, tenant_id: str, scope_id: str, sealed: Mapping[str, SegmentSet],
    bounds: Bounds,
) -> tuple[StagedFile, ...]:  # fmt: skip
    """Every location that an attempt in the scope named. ``superseded``: no sealed set has it and
    nobody will go on with it, so whatever is there is an orphan."""
    plans = read_plans(conn, tenant_id, scope_id, None, bounds.sets * ATTEMPTS_MAX)
    last = {plan.set_id: plan.ref for plan in plans}
    found = []
    for plan in plans:
        own = sealed.get(plan.set_id)
        state: State = "superseded"
        if own is not None:
            state = "sealed" if own.plan == plan.ref else "superseded"
        elif last[plan.set_id] == plan.ref:
            state = "open"
        found += [
            StagedFile(plan.set_id, plan.attempt, kind, str(f["object_id"]),
                       str(plan.body()["store_id"]), str(f["location"]), state)
            for kind, f in plan.files().items()
        ]  # fmt: skip
    return tuple(found)


__all__ = [
    "ATTEMPTS_MAX",
    "Plan",
    "PlannedFile",
    "StagedDiffers",
    "StagedFile",
    "State",
    "plan_attempt",
    "planned_files",
    "read_plans",
    "stage_file",
    "staged_bytes",
    "staged_files",
]
