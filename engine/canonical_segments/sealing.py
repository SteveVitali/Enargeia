"""Writing one sealed set of a scope's accepted records (ADR-334 to ADR-337, ADR-340).

``plan`` and ``seal`` each run in the caller's transaction; ``stage`` makes short ones of its own
between the files, and holds none while a file travels; ``write`` does the three with a commit after
each. TX-A stays the one writer of a commit: a set is sealed after the commits that it holds, as a
second, verified representation of rows that stay the authority, and its members join the last of
those commits in the one table that says so. No commit, head, group or acceptance is written or
changed.

``plan`` refuses what the rows can show before a byte is stored: it makes the files, proves the
whole set (``validation``) and only then records the plan. ``plan`` and ``seal`` each ask twice who
may: before their long work, without keeping a lock for it, and right before they write. In between
they hold the lock of the scope's sets and no other. ``stage`` asks before each
file whether the plan is still the last one and the caller may still store. ``seal`` trusts nothing
that was said before. It reads the accepted rows again, makes each file again and compares it with
what the store has, octet by octet; reads the stored files with the reader; proves the whole set
again; then asks control, the job with its fence, the uses and the epoch under its locks, and only
then writes the objects, their copies, the segments, the members, the validation and the manifest,
all at once. An execution refusal (``ExecutionRefusal``) is passed on as it is.

Whoever pays for the work gives a ``Traffic`` and finds in it what was asked of the store, also
after a refusal. Nothing here reserves or charges a budget.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Final

import psycopg

from engine.canonical_commits import (
    CommitRefusal,
    CurrentGates,
    Part,
    require_schema_revision,
)
from engine.canonical_content import ContentLimits
from engine.canonical_projections import Builder
from engine.codec import CODEC_ID, VersionRef, selected_bytes_digest
from engine.schemas import D201

from .accepted import (
    Bounds,
    Commit,
    Connection,
    Content,
    Range,
    Retention,
    commits_of,
    read_content,
    retention_of,
    stored_parts,
)
from .content import semantic_digest
from .current import Authority, Permitted, lock_scope, require_open, require_writable
from .files import SegmentDamaged, SegmentFile, library, open_file
from .layouts import FORMAT, KEY_INDEX, KINDS, LAYOUT_DIGEST, LAYOUTS, MEDIA_TYPE, Row
from .record_store import MANIFEST, PLAN, VALIDATION, count_records, store_record
from .sets import (
    ADD,
    AVAILABLE,
    Doc,
    SegmentSet,
    digest_subject,
    has_members,
    read_sets,
    segment_facts,
)
from .staging import (
    Plan,
    PlannedFile,
    StagedDiffers,
    StagedFile,
    files_of,
    next_attempt,
    planned_files,
    read_last_plan,
    record_attempt,
    stage_file,
    staged_bytes,
    staged_files,
)
from .stores import SegmentStore, StoreCalls, StoredBytes, Traffic
from .validation import CHECKS, keys_before, require_index_followed, require_union


@dataclass(frozen=True, slots=True)
class Prepared:
    """A recorded plan with its files as they are to be and what its records are of, or the set that
    is sealed already."""

    plan: Plan | None
    files: tuple[PlannedFile, ...] = field(repr=False, default=())
    parts: frozenset[Part] = frozenset()
    sealed: SegmentSet | None = None


_OBJECT: Final = (
    b"INSERT INTO engine_p2.object_representation (object_id, scope_id, digest, digest_subject,"
    b" byte_length, media_type, retention_ref, observed_at, state)"
    b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
)
_COPY: Final = (
    b"INSERT INTO engine_p2.object_copy (copy_id, object_id, store_id, opaque_location,"
    b" provider_version, verified_at, last_checked_at, state, retention_ref)"
    b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
)
_SEGMENT: Final = (
    b"INSERT INTO engine_p2.canonical_segment (segment_id, scope_id, object_id, schema_uri,"
    b" schema_version, kind, record_count, semantic_digest, validator_digest,"
    b" index_manifest_digest, validation_receipt_id, sealed_at)"
    b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)
_MEMBER: Final = (
    b"INSERT INTO engine_p2.segment_member (scope_id, knowledge_sequence, segment_id, membership)"
    b" VALUES (%s, %s, %s, %s)"
)


def sha256_of(data: bytes) -> str:
    return selected_bytes_digest([data]).hex


def open_segment(calls: StoreCalls, one: SegmentSet, kind: str, bounds: Bounds) -> SegmentFile:
    """One file of a sealed set, its octets compared with their recorded length and SHA-256 before
    anything reads them. There is no other file that is looked at instead."""
    segment = one.segments[kind]
    if segment.byte_length > bounds.file_octets:
        raise CommitRefusal("segment_exceeds_bound", "unavailable", kind)
    found = calls.get(segment.location, segment.provider_version, segment.byte_length)
    if len(found.data) != segment.byte_length or sha256_of(found.data) != segment.sha256:
        raise SegmentDamaged(kind)
    return open_file(
        LAYOUTS[kind], found.data, records=segment.records, decoded_max=bounds.decoded_octets
    )


@dataclass(frozen=True, slots=True)
class _Work:
    """What is known of a range under the lock of its scope, before its records are read. ``held``:
    the set that it is already."""

    base: tuple[SegmentSet, ...]
    held: SegmentSet | None
    commits: tuple[Commit, ...]
    retention: Retention | None
    parts: frozenset[Part]


@dataclass(frozen=True, slots=True)
class SegmentSets:
    """The writer of one installation. ``producer``: the exact version of the code that writes and
    validates, whose digest every segment row names. ``limits``: those of the validator by which
    the installation accepts changes."""

    store: SegmentStore
    gates: CurrentGates
    producer: VersionRef
    bounds: Bounds = field(default_factory=Bounds)
    limits: ContentLimits = field(default_factory=ContentLimits)

    def plan(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority, *,
        differing: VersionRef | None = None,
    ) -> Prepared:  # fmt: skip
        """Record the plan to go on with (``next_attempt``) in the caller's transaction, if the set
        can be sealed. ``differing``: the plan for which ``stage`` or ``seal`` has just said
        ``StagedDiffers``. If it is still the last one, a new plan replaces it."""
        return self._plan(conn, tenant_id, asked, authority, differing=differing)

    def set_aside(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority,
        decision: VersionRef,
    ) -> Prepared:  # fmt: skip
        """Replace the last plan of a set that was never sealed, whatever it says, by a new one over
        the records as they are read now, and begin to count anew. ``decision`` is the record by
        which somebody decided that, kept in the new plan as it is given: who may decide is not
        known here. Nothing in the store is touched."""
        if type(decision) is not VersionRef:
            raise CommitRefusal("segment_decision_invalid", "invalid", asked.scope_id)
        prepared = self._plan(conn, tenant_id, asked, authority, decision=decision)
        if prepared.sealed is not None:
            raise CommitRefusal("segment_range_taken", "conflict", asked.scope_id)
        return prepared

    def stage(
        self, conn: Connection, tenant_id: str, prepared: Prepared, authority: Authority,
        traffic: Traffic | None = None,
    ) -> None:  # fmt: skip
        """Write the files that are not there yet. Right before each one, a transaction of its own
        asks whether the plan is the last one recorded and the caller may store now; then the store
        has as long as the job had left at that moment."""
        plan = prepared.plan
        if plan is None:
            return
        _require_idle(conn)
        counted, planned = Traffic() if traffic is None else traffic, plan.files()
        for file in prepared.files:
            with conn.transaction():
                self._require_last(conn, tenant_id, plan, authority)
                permitted = require_writable(
                    conn, self.gates, tenant_id, plan.asked.scope_id, authority, plan.retention,
                    prepared.parts,
                )  # fmt: skip
            calls = StoreCalls(self.store, permitted.seconds, counted)
            stage_file(calls, planned[file.kind], file)

    def seal(
        self, conn: Connection, tenant_id: str, plan: Plan, authority: Authority,
        traffic: Traffic | None = None,
    ) -> SegmentSet:  # fmt: skip
        """Prove the staged files and record the set in the caller's transaction (module
        docstring). A set that is sealed already is returned, whoever sealed it."""
        asked = plan.asked
        work = self._work(conn, tenant_id, asked)
        if work.held is None:
            self._require_last(conn, tenant_id, plan, authority)
            if plan.body()["base"] != (work.base[-1].manifest.to_json() if work.base else None):
                raise CommitRefusal("segment_base_changed", "stale", plan.set_id)
        permitted = self._permitted(conn, tenant_id, asked, authority, work)
        if work.held is not None:
            return work.held
        content = self._content(conn, tenant_id, asked, work)
        meant = {k: [len(r), semantic_digest(LAYOUTS[k], r)] for k, r in content.rows.items()}
        if work.retention != plan.retention or meant != {
            kind: [said["records"], said["semantic_digest"]]
            for kind, said in plan.body()["content"].items()
        }:
            raise CommitRefusal("segment_content_differs", "conflict", plan.set_id)
        expected = planned_files(content, plan.files(), self.bounds)
        calls = StoreCalls(
            self.store, permitted.seconds, Traffic() if traffic is None else traffic
        )  # fmt: skip
        stored, followed = self._stored(calls, plan, expected)
        checked = self._proved(conn, asked, work, expected) | followed | {
            "every_group_read_whole": content.groups,
            "files_equal_accepted_rows": sum(len(file.rows) for file in expected),
        }  # fmt: skip
        now = self._require_writable(conn, tenant_id, asked, authority, work).at
        return self._record(
            conn, tenant_id, plan, content, expected, stored, checked, authority, now
        )  # fmt: skip

    def write(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority,
        traffic: Traffic | None = None,
    ) -> SegmentSet:  # fmt: skip
        """Plan, stage and seal, with a commit after the plan and after the seal. Whoever calls it
        again after any interruption goes on with the same plan. Octets that are not the file's are
        left where they are, and one more plan is made with new names."""
        _require_idle(conn)
        counted = Traffic() if traffic is None else traffic
        with conn.transaction():
            prepared = self._plan(conn, tenant_id, asked, authority)
        try:
            return self._finish(conn, tenant_id, prepared, authority, counted)
        except StagedDiffers:
            if prepared.plan is None:
                raise
            with conn.transaction():
                again = self._plan(
                    conn, tenant_id, asked, authority, differing=prepared.plan.ref
                )  # fmt: skip
            return self._finish(conn, tenant_id, again, authority, counted)

    def staged(self, conn: Connection, tenant_id: str, scope_id: str) -> tuple[StagedFile, ...]:
        """Every location that an attempt has named, orphans included (``staged_files``)."""
        sealed = read_sets(conn, tenant_id, scope_id, self.bounds.sets)
        return staged_files(conn, tenant_id, scope_id, sealed, self.bounds)

    def _finish(
        self, conn: Connection, tenant_id: str, prepared: Prepared, authority: Authority,
        traffic: Traffic,
    ) -> SegmentSet:  # fmt: skip
        if prepared.sealed is not None:
            return prepared.sealed
        if prepared.plan is None:
            raise CommitRefusal("segment_plan_missing", "unavailable")
        self.stage(conn, tenant_id, prepared, authority, traffic)
        with conn.transaction():
            return self.seal(conn, tenant_id, prepared.plan, authority, traffic)

    def _plan(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority, *,
        differing: VersionRef | None = None, decision: VersionRef | None = None,
    ) -> Prepared:  # fmt: skip
        work = self._work(conn, tenant_id, asked)
        self._permitted(conn, tenant_id, asked, authority, work)
        if work.held is not None or work.retention is None:
            return Prepared(None, sealed=work.held)
        content = self._content(conn, tenant_id, asked, work)
        last, body = next_attempt(
            conn, tenant_id, asked, content, work.retention,
            work.base[-1] if work.base else None, self.producer, self.store.store_id,
            authority.policy_epoch, differing=differing, decision=decision,
        )  # fmt: skip
        if last is None and (
            count_records(conn, asked.scope_id, PLAN, tenant_id) >= self.bounds.plans
        ):  # one more could not be listed (``staged``), and its files not be found
            raise CommitRefusal("segment_exceeds_bound", "unavailable", "plans of the scope")
        files = planned_files(content, files_of(body), self.bounds)
        self._proved(conn, asked, work, files)
        now = self._require_writable(conn, tenant_id, asked, authority, work).at
        plan = record_attempt(conn, self.producer, body, now) if last is None else last
        return Prepared(plan, files, work.parts)

    def _work(self, conn: Connection, tenant_id: str, asked: Range) -> _Work:
        """Take the lock of the scope and say what the range is. Refused: one that does not follow
        the last set, and one more set than the scope may have."""
        scope = asked.scope_id
        lock_scope(conn, scope)
        require_open(conn, self.gates, tenant_id, scope)
        require_schema_revision(conn)
        base = read_sets(conn, tenant_id, scope, self.bounds.sets)
        held = next((one for one in base if one.asked == asked), None)
        if held is None:
            _require_next(asked, base)
            if len(base) >= self.bounds.sets:
                raise CommitRefusal("segment_exceeds_bound", "unavailable", "sets of the scope")
            if sum(one.segments[KEY_INDEX].records for one in base) > self.bounds.base_keys:
                raise CommitRefusal("segment_exceeds_bound", "unavailable", "keys of the scope")
        commits = commits_of(conn, tenant_id, asked, self.bounds)
        if not base and has_members(conn, scope):  # every commit is the tenant's, and no set is
            raise CommitRefusal("segment_records_differ", "unavailable", scope)
        return _Work(base, held, commits, retention_of(asked, commits), stored_parts(conn, asked))

    def _permitted(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority, work: _Work
    ) -> Permitted:
        """Asked before long work, with every lock given back: nobody who accepts, sets a barrier or
        keeps the lease alive waits for that work. It is asked again before anything is written."""
        with conn.transaction(force_rollback=True):
            return self._require_writable(conn, tenant_id, asked, authority, work)

    def _require_writable(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority, work: _Work
    ) -> Permitted:
        return require_writable(
            conn, self.gates, tenant_id, asked.scope_id, authority, work.retention, work.parts
        )  # fmt: skip

    def _content(self, conn: Connection, tenant_id: str, asked: Range, work: _Work) -> Content:
        return read_content(conn, tenant_id, asked, work.commits, self.bounds, self.limits)

    def _proved(
        self, conn: Connection, asked: Range, work: _Work, files: tuple[PlannedFile, ...]
    ) -> dict[str, int]:
        """What is proved of the rows, whatever has become of any file (``require_union``)."""
        before = keys_before(conn, asked.scope_id, work.base, self.bounds.base_keys)
        return require_union(conn, asked, {file.kind: file.rows for file in files}, before)

    def _require_last(
        self, conn: Connection, tenant_id: str, plan: Plan, authority: Authority
    ) -> None:  # fmt: skip
        """Refuse a plan that is not recorded as it is, that another one has replaced, or that is
        for another epoch, store, producer, layout or library than these."""
        asked, body = plan.asked, plan.body()
        recorded = read_last_plan(conn, tenant_id, asked.scope_id, plan.set_id)
        if recorded is None or recorded.ref != plan.ref or recorded.body() != body:
            raise CommitRefusal("segment_plan_superseded", "stale", plan.set_id)
        own = {
            "format": FORMAT, "layouts": LAYOUT_DIGEST, "producer": self.producer.to_json(),
            "store_id": self.store.store_id, "library": library(),
        }  # fmt: skip
        if any(body[name] != value for name, value in own.items()):
            raise CommitRefusal("segment_plan_superseded", "stale", plan.set_id)
        if body["policy_epoch"] != authority.policy_epoch:
            raise CommitRefusal("policy_epoch_changed", "stale", asked.scope_id)

    def _stored(
        self, calls: StoreCalls, plan: Plan, expected: tuple[PlannedFile, ...]
    ) -> tuple[dict[str, StoredBytes], dict[str, int]]:
        """What the store has of each file now, which is the file, and which the reader reads as
        the rows that were accepted."""
        planned, stored = plan.files(), {}
        opened: dict[str, SegmentFile] = {}
        rows: dict[str, tuple[Row, ...]] = {}
        for file in expected:
            found = staged_bytes(calls, planned[file.kind], file)
            reader = open_file(
                LAYOUTS[file.kind], found.data, records=len(file.rows),
                decoded_max=self.bounds.decoded_octets,
            )  # fmt: skip
            rows[file.kind] = reader.rows()
            if rows[file.kind] != file.rows:
                raise CommitRefusal("segment_rows_differ", "unavailable", file.kind)
            stored[file.kind], opened[file.kind] = found, reader
        names = {kind: str(planned[kind]["segment_id"]) for kind in KINDS}
        return stored, require_index_followed(opened, rows, names)

    def _record(
        self, conn: Connection, tenant_id: str, plan: Plan, content: Content,
        expected: tuple[PlannedFile, ...], stored: dict[str, StoredBytes],
        checked: Mapping[str, int], authority: Authority, now: datetime,
    ) -> SegmentSet:  # fmt: skip
        """Every row of the set, in the transaction that holds the locks."""
        asked, retention, planned = plan.asked, plan.retention, plan.files()
        segments = [
            segment_facts(
                f.kind, planned[f.kind], sha256_of(stored[f.kind].data), len(f.data), len(f.rows),
                f.semantic_digest, self.store.store_id, stored[f.kind].version,
            )
            for f in expected
        ]  # fmt: skip
        common = {
            "set_id": plan.set_id, "tenant_id": tenant_id, "scope_id": asked.scope_id,
            "after": asked.after, "upto": asked.upto, "base": plan.body()["base"],
            "format": FORMAT, "layouts": LAYOUT_DIGEST, "retention": retention.to_json(),
            "validator": self.producer.to_json(), "plan": plan.ref.to_json(),
            "segments": segments, "left_out": dict(content.left_out),
        }  # fmt: skip
        writer = Builder(asked.scope_id, self.producer, retention.policy_id)
        schema = VersionRef("Schema", D201.uri, D201.version, D201.sha256)
        validation = store_record(conn, writer, {
            **common, "schema_ref": schema.to_json(), "codec": CODEC_ID,
            "checks": [{"check": name, "result": "passed", "count": checked[name], "of": of}
                       for name, of in CHECKS.items()],
            "knowledge_vector": [{"scope_id": scope, "sequence": at}
                                 for scope, at in sorted(content.vector.items())],
            "counts": {"commits": content.commits, "groups": content.groups},
            "guards": {"job_id": authority.job_id, "fence": authority.fence,
                       "policy_epoch": authority.policy_epoch,
                       "use_evaluation_ids": [str(use["f1_evaluation"]["id"])
                                              for use in authority.uses]},
        }, VALIDATION, plan.set_id, now)  # fmt: skip
        manifest = store_record(
            conn, writer, {**common, "validation": validation.to_json()}, MANIFEST, plan.set_id, now
        )  # fmt: skip
        for s in segments:
            self._insert(conn, asked, s, manifest, validation, retention.policy_id, now)
        found = read_sets(conn, tenant_id, asked.scope_id, self.bounds.sets)
        if not found or found[-1].manifest != manifest:
            raise CommitRefusal("segment_set_unrecorded", "unavailable", plan.set_id)
        return found[-1]

    def _insert(
        self, conn: Connection, asked: Range, s: Doc, manifest: VersionRef, validation: VersionRef,
        kept: str, now: datetime,
    ) -> None:  # fmt: skip
        scope = asked.scope_id
        conn.execute(_OBJECT, (
            s["object_id"], scope, s["sha256"], digest_subject(s["kind"]), s["byte_length"],
            MEDIA_TYPE, kept, now, AVAILABLE,
        ))  # fmt: skip
        conn.execute(_COPY, (
            s["copy_id"], s["object_id"], s["store_id"], s["location"], s["provider_version"], now,
            now, AVAILABLE, kept,
        ))  # fmt: skip
        conn.execute(_SEGMENT, (
            s["segment_id"], scope, s["object_id"], D201.uri, D201.version, s["kind"],
            s["records"], s["semantic_digest"], self.producer.digest, manifest.digest,
            validation.id, now,
        ))  # fmt: skip
        conn.execute(_MEMBER, (scope, asked.upto, s["segment_id"], ADD))


def _require_idle(conn: Connection) -> None:
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE or conn.autocommit:
        raise CommitRefusal("transaction_open", "invalid", "it makes its own transactions")


def _require_next(asked: Range, base: tuple[SegmentSet, ...]) -> None:
    """A set begins where the last one ends."""
    at = base[-1].asked.upto if base else 0
    if asked.after < at:
        raise CommitRefusal("segment_range_taken", "conflict", asked.scope_id)
    if asked.after > at:
        raise CommitRefusal("segment_range_gap", "invalid", asked.scope_id)


__all__ = ["Prepared", "SegmentSets", "open_segment"]
