"""Planning a set and writing its files (08 §5, "Stage"; ADR-336, ADR-337, ADR-340 §§3-6).

The plan is recorded and committed before a byte is written, and made before it is recorded: what
can be refused is refused between the two. It names the range, what the set before it is, what each
file will mean, and the random IDs and locations of the six files, minted once. So whatever is in
the store afterwards is accounted for, whoever stopped and wherever.

Nothing that is staged can be read: a reader starts from the members of a sealed set, and a plan is
none. The same work finds its last plan again and goes on with it. A file that is there already is
used if it is exactly the one that would be written, octet by octet; another one is left where it
is, and the work goes on with a new plan that has new names and replaces the last. So it does when
something changed on which the files or their names stand: the epoch, the base, the store, the
producer or the library. Each plan says which one it replaces and why. Only one that found other
octets counts as a fault of the store; of all of them together there are not more than
``PLANS_MAX`` either, so that two installations that take turns do not go on for ever.

Nothing is ever replaced or deleted in a store here; what attempts have left is told by
``staged_files`` to whoever disposes of it.
"""

from __future__ import annotations

import secrets
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Builder
from engine.codec import VersionRef

from .accepted import Bounds, Connection, Content, Range, Retention
from .content import index_rows, semantic_digest
from .files import ROW_GROUP_ROWS, library, open_file, write_file
from .layouts import FORMAT, KINDS, LAYOUT_DIGEST, LAYOUTS, Row
from .record_store import PLAN, read_last_attempt, read_records, store_record
from .sets import Doc, SegmentSet, set_id_of
from .stores import LocationTaken, StoreCalls, StoredBytes

# Of one set, since somebody last set a plan of it aside (``decision``):
FAULTS_MAX: Final = 8  # plans at whose locations were other octets: somebody looks at the store
PLANS_MAX: Final = 64  # plans at all: somebody looks at who plans
State = Literal["sealed", "open", "superseded"]


class StagedDiffers(CommitRefusal):
    """At a location of the plan is something else than its file."""

    def __init__(self, kind: str) -> None:
        super().__init__("segment_staged_bytes_differ", "unavailable", kind)


@dataclass(frozen=True, slots=True)
class Plan:
    """One recorded attempt at a set. ``faults`` and ``plans``: how many plans of the set found
    other octets, and how many there are with this one, since one was last set aside."""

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
        return files_of(self._body)


def files_of(body: Doc) -> dict[str, Doc]:
    return {str(f["kind"]): f for f in body["files"]}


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
    """The six files of ``content`` under the names of a plan, in the order of their writing. Each
    is one that the reader will open: a file above a bound is refused here, before it is stored."""
    names = {kind: str(files[kind]["segment_id"]) for kind in KINDS}
    rows = dict(content.rows) | index_rows(content.rows, names, ROW_GROUP_ROWS)
    found = []
    for kind in KINDS:
        layout, own = LAYOUTS[kind], rows[kind]
        file = PlannedFile(kind, own, semantic_digest(layout, own), write_file(layout, own))
        if len(file.data) > bounds.file_octets:
            raise CommitRefusal("segment_exceeds_bound", "unavailable", kind)
        open_file(layout, file.data, records=len(own), decoded_max=bounds.decoded_octets)
        found.append(file)
    return tuple(found)


def read_last_plan(
    conn: Connection, tenant_id: str, scope_id: str, set_id: str
) -> Plan | None:  # fmt: skip
    found = read_last_attempt(conn, scope_id, PLAN, tenant_id, set_id)
    return None if found is None else Plan(*found)


def next_attempt(
    conn: Connection, tenant_id: str, asked: Range, content: Content, retention: Retention,
    base: SegmentSet | None, producer: VersionRef, store_id: str, epoch: int, *,
    differing: VersionRef | None = None, decision: VersionRef | None = None,
) -> tuple[Plan | None, Doc]:  # fmt: skip
    """The last plan, to go on with, and its body; or none and the body of one that is to replace
    it (``record_attempt``): if it stood on something else, if other octets were found at its
    locations (``differing`` names it), or if ``decision`` sets it aside. The same range always has
    the same records, so a last plan that expected others is refused, for one of the two readings
    was wrong; only a decision passes over it."""
    set_id = set_id_of(tenant_id, asked)
    last = read_last_plan(conn, tenant_id, asked.scope_id, set_id)
    meant = {kind: {"records": len(rows), "semantic_digest": semantic_digest(LAYOUTS[kind], rows)}
             for kind, rows in content.rows.items()}  # fmt: skip
    standing = {
        "policy_epoch": epoch, "base": None if base is None else base.manifest.to_json(),
        "store_id": store_id, "layouts": LAYOUT_DIGEST, "producer": producer.to_json(),
        "library": library(),
    }  # fmt: skip
    faults, plans, replaces = 0, 1, None
    if last is None:
        if decision is not None:
            raise CommitRefusal("segment_plan_missing", "invalid", set_id)
    elif decision is not None:
        replaces = _replaced(last, "set_aside", decision)
    else:
        before = last.body()
        same_layouts = before["layouts"] == LAYOUT_DIGEST  # a digest is over its layout too
        if last.retention != retention or (same_layouts and before["content"] != meant):
            raise CommitRefusal("segment_content_differs", "conflict", set_id)
        damaged = last.ref == differing
        if not damaged and all(before[name] == value for name, value in standing.items()):
            return last, before
        faults, plans = before["faults"] + damaged, before["plans"] + 1
        replaces = _replaced(last, "other_octets" if damaged else "standing_changed", None)
    if faults >= FAULTS_MAX:
        raise CommitRefusal("segment_attempts_exhausted", "unavailable", set_id)
    if plans > PLANS_MAX:
        raise CommitRefusal("segment_plans_exhausted", "unavailable", set_id)
    attempt = 1 if last is None else last.attempt + 1
    return None, {
        "set_id": set_id, "attempt": attempt, "tenant_id": tenant_id, "scope_id": asked.scope_id,
        "after": asked.after, "upto": asked.upto, "format": FORMAT,
        "retention": retention.to_json(), "content": meant,
        "files": [{"kind": kind, "segment_id": _minted("segment"), "object_id": _minted("object"),
                   "copy_id": _minted("copy"), "location": _minted("s")} for kind in KINDS],
        "faults": faults, "plans": plans, "replaces": replaces, **standing,
    }  # fmt: skip


def record_attempt(conn: Connection, producer: VersionRef, body: Doc, now: datetime) -> Plan:
    scope_id, set_id = str(body["scope_id"]), str(body["set_id"])
    writer = Builder(scope_id, producer, str(body["retention"]["id"]))
    ref = store_record(conn, writer, dict(body), PLAN, f"{set_id}-{body['attempt']}", now)
    recorded = read_last_plan(conn, str(body["tenant_id"]), scope_id, set_id)
    if recorded is None or recorded.ref != ref:
        raise CommitRefusal("segment_plan_unrecorded", "unavailable", set_id)
    return recorded


def _replaced(last: Plan, cause: str, decision: VersionRef | None) -> dict[str, Any]:
    named = None if decision is None else decision.to_json()
    return {"plan": last.ref.to_json(), "cause": cause, "decision": named}


def _minted(what: str) -> str:
    """A random name. It is made of nothing that the file is about."""
    return f"{what}-{secrets.token_hex(16)}"


def stage_file(calls: StoreCalls, planned: Doc, file: PlannedFile) -> None:
    """Write one file where the plan says, unless it is there."""
    try:
        calls.put(str(planned["location"]), file.data)
    except LocationTaken:
        staged_bytes(calls, planned, file)


def staged_bytes(calls: StoreCalls, planned: Doc, file: PlannedFile) -> StoredBytes:
    """What the store has for the file, which is exactly the file. Refused otherwise."""
    found = calls.get(str(planned["location"]), None, len(file.data))
    if found.data != file.data:
        raise StagedDiffers(file.kind)
    return found


_EPOCH: Final = b"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id = %s"


def staged_files(
    conn: Connection, tenant_id: str, scope_id: str, sets: Sequence[SegmentSet], bounds: Bounds
) -> tuple[StagedFile, ...]:  # fmt: skip
    """Every location that an attempt in the scope named. ``open``: the last plan of a set that can
    still be sealed as it is: its range begins where the last set ends, and the policy epoch is its
    own. ``superseded``: neither sealed nor open, so whatever is there is an orphan. A write that
    was under way when its plan was replaced may still come there."""
    sealed = {one.set_id: one.plan for one in sets}
    end = sets[-1].asked.upto if sets else 0
    row = conn.execute(_EPOCH, (scope_id,)).fetchone()
    epoch = None if row is None else row[0]
    plans = [Plan(*found) for found in
             read_records(conn, scope_id, PLAN, tenant_id, bounds.plans).values()]  # fmt: skip
    plans.sort(key=lambda plan: (plan.set_id, plan.attempt))
    last = {plan.set_id: plan.ref for plan in plans}
    found = []
    for plan in plans:
        state: State = "superseded"
        if sealed.get(plan.set_id) == plan.ref:
            state = "sealed"
        elif (
            last[plan.set_id] == plan.ref
            and plan.asked.after == end
            and plan.body()["policy_epoch"] == epoch
        ):
            state = "open"
        found += [
            StagedFile(plan.set_id, plan.attempt, kind, str(f["object_id"]),
                       str(plan.body()["store_id"]), str(f["location"]), state)
            for kind, f in plan.files().items()
        ]  # fmt: skip
    return tuple(found)


__all__ = [
    "FAULTS_MAX",
    "PLANS_MAX",
    "Plan",
    "PlannedFile",
    "StagedDiffers",
    "StagedFile",
    "State",
    "files_of",
    "next_attempt",
    "planned_files",
    "read_last_plan",
    "record_attempt",
    "stage_file",
    "staged_bytes",
    "staged_files",
]
