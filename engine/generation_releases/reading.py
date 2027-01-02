"""What is there of a tenant's releases, and which of them a reader may be told now
(ADR-325 §4, ADR-326 §3).

A release tells its manifest: the cuts, the references of what was accepted by them, the component
digests and the uses it is served under. So it is told only while every one of those uses stands in
every scope of it, no scope has a barrier and no open repair holds anything by its cuts. One that
may not be told is left out of a list, a head, a comparison and a history alike, and asked for by
its ID it is as if it never was. Nothing says that one was left out: every list says the same
constant words. When nobody can say, nothing is told.

A reader asks ``may_be_told`` in a snapshot of its own after everything else was read, and it locks
nothing: what is restricted after that snapshot is withheld from the next answer.

``require_rows`` is for whoever answers a question from the rows of a release: index rows are
written in place, and one whose rows are not what it was published with answers nothing
(``release_rows_differ``; ADR-323 §3).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    Bounds,
    Generation,
    compare,
    is_sealed,
    read_generation,
)
from engine.codec import VersionRef

from .gates import ReleaseGates, held_cuts, require_free, require_served, scope_epochs
from .manifests import MANIFEST, Cuts, Doc, manifest_problem, same
from .publication import scopes_of
from .record_store import Connection, database_now
from .validation import Validation, last_validation

RELEASES_MAX: Final = 200  # of one tenant, the newest first, that one reading judges
_WITHHELD: Final = ("forbidden", "stale")


@dataclass(frozen=True, slots=True)
class Release:
    """One published release, equal to its sealed manifest. ``revision``: of the head, where it is
    one. ``observed_at``: when a transaction after the COMMIT was first recorded to see it."""

    release_id: str
    publication_scope: str
    ordinal: int
    lower_bound: datetime
    observed_at: datetime | None
    revision: int | None
    manifest: Doc = field(repr=False)

    @property
    def ref(self) -> VersionRef:
        return manifest_ref(self.manifest)


def manifest_ref(manifest: Doc) -> VersionRef:
    """A release by its own digest, which covers everything that it holds."""
    return VersionRef(MANIFEST, manifest["release_id"], "1", manifest["manifest_digest"])


def cuts(manifest: Doc) -> Cuts:
    return tuple((s["scope_id"], s["knowledge_sequence"]) for s in manifest["scope_vector"])


_RELEASES: Final = (
    b"SELECT r.release_id, r.publication_scope, r.ordinal, r.published_lower_bound,"
    b" r.visibility_observed_at, h.revision, a.digest, a.body, r.generation_id, r.effect_key,"
    b" r.fingerprint, r.projection_manifest_digest, r.prior_release_id, r.root_ledger_id,"
    b" r.publisher_job_id, r.publisher_fence, r.vector_validation_ref,"
    b" (SELECT jsonb_agg(jsonb_build_array(s.scope_id, s.knowledge_sequence,"
    b' s.policy_epoch_at_build, s.coverage_manifest_ref) ORDER BY s.scope_id COLLATE "C")'
    b" FROM engine_p2.release_scope s WHERE s.release_id = r.release_id)"
    b" FROM engine_p2.engine_release r JOIN j1_contract.job j ON j.job_id = r.publisher_job_id"
    b" JOIN engine_p2.artifact_version a ON a.scope_id = r.manifest_scope"
    b" AND a.kind = r.manifest_kind AND a.artifact_id = r.manifest_id"
    b" AND a.version = r.manifest_version"
    b" LEFT JOIN engine_p2.release_head h ON h.release_id = r.release_id"
    b" WHERE j.tenant_id = %s AND (%s::text IS NULL OR r.release_id = %s)"
    b" AND (NOT %s OR h.release_id IS NOT NULL)"
    b' ORDER BY r.published_lower_bound DESC, r.release_id COLLATE "C" LIMIT %s'
)


def read_releases(
    conn: Connection, tenant_id: str, *, name: str | None = None, heads: bool = False,
    most: int = RELEASES_MAX,
) -> tuple[Release, ...]:  # fmt: skip
    """The tenant's releases, the newest first. Refused: one whose rows and manifest differ."""
    rows = conn.execute(_RELEASES, (tenant_id, name, name, heads, most)).fetchall()
    return tuple(_release(row) for row in rows)


def _release(row: Sequence[Any]) -> Release:
    release, scope, ordinal, lower, seen, revision, digest, body, *stored = row
    try:
        manifest = body["manifest"]
        own = manifest["publish_attempt"]["participants"][0]
        said = [manifest[m] for m in (
            "generation_id", "effect_key", "fingerprint", "manifest_digest",
            "expected_prior_release", "root_budget_id",
        )] + [own["job_id"], own["fence"], manifest["vector_validation_ref"],
              [[s["scope_id"], s["knowledge_sequence"], s["policy_epoch_at_build"],
                s["coverage_ref"]["id"]] for s in manifest["scope_vector"]]]  # fmt: skip
        whole = (
            is_sealed(body, digest)
            and (manifest["release_id"], own["scope_id"]) == (release, scope)
            and manifest_problem(manifest) is None
            and same(said, stored)
        )
    except (KeyError, TypeError, IndexError):
        whole = False
    if not whole:
        raise CommitRefusal("release_records_differ", "unavailable", str(release))
    return Release(str(release), str(scope), int(ordinal), lower, seen,
                   None if revision is None else int(revision), manifest)  # fmt: skip


def read_validated(
    conn: Connection, tenant_id: str, most: int = RELEASES_MAX
) -> tuple[Validation, ...]:
    """The last validation of each validated generation of the tenant, the newest first."""
    rows = conn.execute(
        b"SELECT g.generation_id FROM engine_p2.generation g JOIN engine_p2.artifact_version a"
        b" ON a.kind = 'GenerationManifest' AND a.artifact_id = g.generation_id"
        b" AND a.version = '1' WHERE a.body->>'tenant_id' = %s AND g.state = 'validated'"
        b' ORDER BY g.created_at DESC, g.generation_id COLLATE "C" LIMIT %s',
        (tenant_id, most),
    ).fetchall()
    found = []
    for (name,) in rows:
        held = read_generation(conn, tenant_id, str(name))
        last = None if held is None else last_validation(conn, tenant_id, held)
        if last is not None:
            found.append(last)
    return tuple(found)


def may_be_told(
    conn: Connection, gates: ReleaseGates, tenant_id: str, home: str, manifests: Sequence[Doc]
) -> tuple[bool, ...]:
    """Whether each manifest may be told now (module docstring). ``home``: the publication scope.
    Refused ``unavailable``: nobody can say of one of them."""
    if not manifests:
        return ()
    held = held_cuts(conn, gates, tenant_id)
    now = database_now(conn)
    epochs: dict[str, int | None] = {}
    for scope in scopes_of(home, tuple(cut for m in manifests for cut in cuts(m))):
        epochs[scope] = _epoch(conn, gates, tenant_id, scope, now)
    now = database_now(conn)
    return tuple(_told(gates, tenant_id, home, m, epochs, held, now) for m in manifests)


def _epoch(
    conn: Connection, gates: ReleaseGates, tenant_id: str, scope: str, now: datetime
) -> int | None:
    """``None``: the scope has a barrier."""
    try:
        return scope_epochs(conn, gates, tenant_id, [scope], now)[scope]
    except CommitRefusal as refusal:
        if refusal.disposition in _WITHHELD:
            return None
        raise


def _told(
    gates: ReleaseGates, tenant_id: str, home: str, manifest: Doc,
    epochs: dict[str, int | None], held: tuple[tuple[str, int], ...], now: datetime,
) -> bool:  # fmt: skip
    mine: dict[str, int] = {}
    for scope in scopes_of(home, cuts(manifest)):
        epoch = epochs[scope]
        if epoch is None:
            return False
        mine[scope] = epoch
    try:
        require_free(held, cuts(manifest))
        bindings = manifest["publish_attempt"]["read_policy_bindings"]
        require_served(gates, tenant_id, bindings, mine, now)
    except CommitRefusal as refusal:
        if refusal.disposition in _WITHHELD:
            return False
        raise
    return True


def require_rows(
    conn: Connection, tenant_id: str, release: Release, bounds: Bounds | None = None
) -> Generation:
    """The generation of the release, once the stored rows are the ones it was published with.
    Nothing is repaired; a rebuild of the indexes restores them (``arch_c10_4``)."""
    held = read_generation(conn, tenant_id, release.manifest["generation_id"])
    if held is None or compare(conn, tenant_id, held, bounds).differing:
        raise CommitRefusal("release_rows_differ", "unavailable", release.release_id)
    return held


__all__ = [
    "RELEASES_MAX",
    "Release",
    "cuts",
    "manifest_ref",
    "may_be_told",
    "read_releases",
    "read_validated",
    "require_rows",
]
