"""Writing one sealed set of a scope's accepted records (ADR-334 to ADR-337).

``plan`` and ``seal`` each run in the caller's transaction and ``stage`` in none; ``write`` does the
three with a commit after each. TX-A stays the one writer of a commit: a set is sealed after the
commits that it holds, as a second, verified representation of rows that stay the authority, and its
members join the last of those commits in the one table that says so. No commit, head, group or
acceptance is written or changed.

``seal`` trusts nothing that was said before. It reads the accepted rows again, makes each file
again and compares it with what the store has, octet by octet; reads the stored files with the
reader; proves the whole set (``validation``); then asks control, the epoch, the job with its fence
and the use under its locks, and only then writes the objects, their copies, the segments, the
members, the validation and the manifest, all at once. An execution refusal (``ExecutionRefusal``)
is passed on as it is.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, CurrentGates, require_schema_revision
from engine.canonical_projections import Builder
from engine.codec import CODEC_ID, VersionRef, selected_bytes_digest
from engine.schemas import D201

from .accepted import Bounds, Connection, Content, Range, Retention, read_content
from .content import semantic_digest
from .current import Authority, lock_scope, require_open, require_writable
from .files import SegmentDamaged, SegmentFile, open_file
from .layouts import (
    CLOSURES,
    FORMAT,
    KEY_INDEX,
    KINDS,
    LAYOUT_DIGEST,
    LAYOUTS,
    MEDIA_TYPE,
    Row,
)
from .record_store import MANIFEST, VALIDATION, store_record
from .sets import (
    ADD,
    AVAILABLE,
    Doc,
    SegmentSet,
    digest_subject,
    read_sets,
    segment_facts,
)
from .staging import (
    ATTEMPTS_MAX,
    Plan,
    PlannedFile,
    StagedDiffers,
    StagedFile,
    plan_attempt,
    planned_files,
    read_plans,
    stage_file,
    staged_bytes,
    staged_files,
)
from .stores import SegmentStore, StoredBytes, fetch
from .validation import CHECKS, Known, keys_of, require_index_followed, require_union


@dataclass(frozen=True, slots=True)
class Prepared:
    """A recorded plan with the content that it was made for, or the set that is sealed already."""

    plan: Plan | None
    content: Content | None = field(repr=False, default=None)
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


def read_index(
    store: SegmentStore, one: SegmentSet, kind: str, bounds: Bounds
) -> tuple[Any, ...]:  # fmt: skip
    """The rows of one file of a sealed set."""
    return open_segment(store, one, kind, bounds).rows()


def open_segment(store: SegmentStore, one: SegmentSet, kind: str, bounds: Bounds) -> SegmentFile:
    """One file of a sealed set, its octets compared with their recorded length and SHA-256 before
    anything reads them. There is no other file that is looked at instead."""
    segment = one.segments[kind]
    if not segment.available or segment.store_id != store.store_id:
        raise CommitRefusal("segment_object_unavailable", "unavailable", kind)
    if segment.byte_length > bounds.octets:
        raise CommitRefusal("segment_exceeds_bound", "unavailable", kind)
    found = fetch(store, segment.location, segment.provider_version, segment.byte_length)
    if len(found.data) != segment.byte_length or sha256_of(found.data) != segment.sha256:
        raise SegmentDamaged(kind)
    return open_file(LAYOUTS[kind], found.data, records=segment.records)


@dataclass(frozen=True, slots=True)
class SegmentSets:
    """The writer of one installation. ``producer``: the exact version of the code that writes and
    validates, whose digest every segment row names."""

    store: SegmentStore
    gates: CurrentGates
    producer: VersionRef
    bounds: Bounds = field(default_factory=Bounds)

    def plan(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority, *,
        fresh: bool = False,
    ) -> Prepared:  # fmt: skip
        """Record the attempt to go on with (``plan_attempt``) in the caller's transaction."""
        lock_scope(conn, asked.scope_id)
        require_open(conn, self.gates, tenant_id, asked.scope_id)
        require_schema_revision(conn)
        base = read_sets(conn, tenant_id, asked.scope_id, self.bounds.sets)
        held = next((one for one in base if one.asked == asked), None)
        content = None
        if held is None:
            _require_next(asked, base)
            content = read_content(conn, tenant_id, asked, self.bounds)
        retention = _retention_of(held) if held is not None else None
        if content is not None:
            retention = content.retention
        now = require_writable(
            conn, self.gates, tenant_id, asked.scope_id, authority, retention
        )  # fmt: skip
        if content is None or retention is None:
            return Prepared(None, None, held)
        plan = plan_attempt(
            conn, tenant_id, asked, content, retention, base[-1] if base else None, self.producer,
            self.store.store_id, authority.policy_epoch, now, fresh=fresh,
        )  # fmt: skip
        return Prepared(plan, content)

    def stage(self, prepared: Prepared) -> None:
        """Write the files that are not there yet. It holds no transaction."""
        if prepared.plan is None or prepared.content is None:
            return
        files = prepared.plan.files()
        for file in planned_files(prepared.content, files, self.bounds):
            stage_file(self.store, files[file.kind], file)

    def seal(
        self, conn: Connection, tenant_id: str, plan: Plan, authority: Authority
    ) -> SegmentSet:  # fmt: skip
        """Prove the staged files and record the set in the caller's transaction (module
        docstring). A set that is sealed already is returned, whoever sealed it."""
        asked = plan.asked
        lock_scope(conn, asked.scope_id)
        require_open(conn, self.gates, tenant_id, asked.scope_id)
        require_schema_revision(conn)
        base = read_sets(conn, tenant_id, asked.scope_id, self.bounds.sets)
        held = next((one for one in base if one.asked == asked), None)
        if held is not None:
            require_writable(
                conn, self.gates, tenant_id, asked.scope_id, authority, _retention_of(held)
            )  # fmt: skip
            return held
        self._require_last_attempt(conn, tenant_id, plan, base, authority)
        content = read_content(conn, tenant_id, asked, self.bounds)
        meant = {k: [len(r), semantic_digest(LAYOUTS[k], r)] for k, r in content.rows.items()}
        if content.retention != plan.retention or meant != {
            kind: [said["records"], said["semantic_digest"]]
            for kind, said in plan.body()["content"].items()
        }:
            raise CommitRefusal("segment_content_differs", "conflict", plan.set_id)
        expected = planned_files(content, plan.files(), self.bounds)
        stored = self._stored(plan, expected)
        rows = {file.kind: file.rows for file in expected}
        require_union(conn, asked, rows, self._base_keys(base))
        now = require_writable(
            conn, self.gates, tenant_id, asked.scope_id, authority, plan.retention
        )  # fmt: skip
        return self._record(conn, tenant_id, plan, content, expected, stored, authority, now)

    def write(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority
    ) -> SegmentSet:  # fmt: skip
        """Plan, stage and seal, with a commit after the plan and after the seal. Whoever calls it
        again after any interruption goes on with the same attempt. Octets that are not the file's
        are left where they are, and one more attempt is made under new names."""
        if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE or conn.autocommit:
            raise CommitRefusal("transaction_open", "invalid", "write makes its own transactions")
        try:
            return self._attempt(conn, tenant_id, asked, authority, fresh=False)
        except StagedDiffers:
            return self._attempt(conn, tenant_id, asked, authority, fresh=True)

    def staged(self, conn: Connection, tenant_id: str, scope_id: str) -> tuple[StagedFile, ...]:
        """Every location that an attempt has named, orphans included (``staged_files``)."""
        sealed = read_sets(conn, tenant_id, scope_id, self.bounds.sets)
        by_id = {one.set_id: one for one in sealed}
        return staged_files(conn, tenant_id, scope_id, by_id, self.bounds)

    def _attempt(
        self, conn: Connection, tenant_id: str, asked: Range, authority: Authority, *, fresh: bool
    ) -> SegmentSet:  # fmt: skip
        with conn.transaction():
            prepared = self.plan(conn, tenant_id, asked, authority, fresh=fresh)
        if prepared.sealed is not None:
            return prepared.sealed
        if prepared.plan is None:
            raise CommitRefusal("segment_plan_missing", "unavailable", asked.scope_id)
        self.stage(prepared)
        with conn.transaction():
            return self.seal(conn, tenant_id, prepared.plan, authority)

    def _require_last_attempt(
        self, conn: Connection, tenant_id: str, plan: Plan, base: tuple[SegmentSet, ...],
        authority: Authority,
    ) -> None:  # fmt: skip
        """Refuse a plan that is not recorded as it is, or that stands on what is no more."""
        asked, body = plan.asked, plan.body()
        recorded = read_plans(conn, tenant_id, asked.scope_id, plan.set_id, ATTEMPTS_MAX)
        if not recorded or recorded[-1].ref != plan.ref or recorded[-1].body() != body:
            raise CommitRefusal("segment_plan_superseded", "stale", plan.set_id)
        if (body["format"], body["layouts"], body["producer"]) != (
            FORMAT, LAYOUT_DIGEST, self.producer.to_json(),
        ) or body["store_id"] != self.store.store_id:  # fmt: skip
            raise CommitRefusal("segment_plan_superseded", "stale", plan.set_id)
        _require_next(asked, base)
        if body["base"] != (base[-1].manifest.to_json() if base else None):
            raise CommitRefusal("segment_base_changed", "stale", plan.set_id)
        if body["policy_epoch"] != authority.policy_epoch:
            raise CommitRefusal("policy_epoch_changed", "stale", asked.scope_id)

    def _stored(
        self, plan: Plan, expected: tuple[PlannedFile, ...]
    ) -> dict[str, StoredBytes]:  # fmt: skip
        """What the store has of each file now, which is the file, and which the reader reads as
        the rows that were accepted."""
        planned, stored = plan.files(), {}
        opened: dict[str, SegmentFile] = {}
        rows: dict[str, tuple[Row, ...]] = {}
        for file in expected:
            found = staged_bytes(self.store, planned[file.kind], file)
            reader = open_file(LAYOUTS[file.kind], found.data, records=len(file.rows))
            rows[file.kind] = reader.rows()
            if rows[file.kind] != file.rows:
                raise CommitRefusal("segment_rows_differ", "unavailable", file.kind)
            stored[file.kind], opened[file.kind] = found, reader
        names = {kind: str(planned[kind]["segment_id"]) for kind in KINDS}
        require_index_followed(opened, rows, names)
        return stored

    def _base_keys(self, base: tuple[SegmentSet, ...]) -> Known:
        """Every record of the sets before, from their verified index files."""
        if sum(one.segments[KEY_INDEX].records for one in base) > self.bounds.base_keys:
            raise CommitRefusal("segment_exceeds_bound", "unavailable", "keys of the scope")
        found: dict[Any, int] = {}
        for one in base:
            own = keys_of(read_index(self.store, one, KEY_INDEX, self.bounds))
            if found.keys() & own.keys():
                raise CommitRefusal("segment_records_differ", "unavailable", one.set_id)
            found |= own
        return found

    def _record(
        self, conn: Connection, tenant_id: str, plan: Plan, content: Content,
        expected: tuple[PlannedFile, ...], stored: dict[str, StoredBytes], authority: Authority,
        now: datetime,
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
            "segments": segments,
        }  # fmt: skip
        writer = Builder(asked.scope_id, self.producer, retention.policy_id)
        schema = VersionRef("Schema", D201.uri, D201.version, D201.sha256)
        validation = store_record(conn, writer, {
            **common, "schema_ref": schema.to_json(), "codec": CODEC_ID, "checks": list(CHECKS),
            "counts": {"commits": content.commits, "groups": content.groups,
                       "closures": len(content.rows[CLOSURES])},
            "guards": {"job_id": authority.job_id, "fence": authority.fence,
                       "policy_epoch": authority.policy_epoch,
                       "use_evaluation_id": str(authority.use["f1_evaluation"]["id"])},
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


def _retention_of(one: SegmentSet) -> Retention:
    kept = one.body()["retention"]
    return Retention(kept["id"], kept["version"])


def _require_next(asked: Range, base: tuple[SegmentSet, ...]) -> None:
    """A set begins where the last one ends."""
    at = base[-1].asked.upto if base else 0
    if asked.after < at:
        raise CommitRefusal("segment_range_taken", "conflict", asked.scope_id)
    if asked.after > at:
        raise CommitRefusal("segment_range_gap", "invalid", asked.scope_id)


__all__ = ["Prepared", "SegmentSets", "open_segment", "read_index"]
