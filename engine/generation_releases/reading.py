"""What is there of a tenant's releases, and which of them a reader may be told now
(ADR-325 §4, ADR-326 §3, ADR-330 §2).

A release tells its manifest: the cuts, the references of what was accepted by them, the component
digests and the uses it is served under. Whether it may be told is asked of the present and not of
the day it was published: the uses are the ones under which its owner serves the tenant's releases
now. In each scope of the release at least one of them must be at the scope's epoch and of a part of
the release, every such use must stand, and together they must be of everything that the release was
published under. No scope may have a barrier and no open repair may hold anything by its cuts.

One that may not be told is left out of a list, a head, a comparison and a history alike, and asked
for by its ID it is as if it never was. Nothing says that one was left out: every list says the same
constant words. When nobody can say, nothing is told. ``standing_of`` asks for all of it at once
and whatever is asked for, so that not knowing is the same answer for a name that never was.

A reader asks in a snapshot of its own after everything else was read, and it locks nothing: what
is restricted after that snapshot is withheld from the next answer.

``require_rows`` is for whoever answers a question from the rows of a release: index rows are
written in place, and one whose rows are not what it was published with answers nothing
(``release_rows_differ``; ADR-323 §3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, exact_digest
from engine.canonical_projections import (
    Bounds,
    Generation,
    compare,
    latest_vector,
    read_generation,
)
from engine.codec import VersionRef

from .gates import (
    AT,
    Part,
    ReleaseGates,
    held_cuts,
    judged,
    parts_of,
    scope_epochs,
    scopes_of,
)
from .manifests import MANIFEST, Cuts, Doc, manifest_problem, same
from .record_store import Connection, database_now
from .references import PublicationSources
from .validation import VALIDATION, serve_bindings

MARKS_MAX: Final = 1000  # of one tenant, the newest first, that one reading asks about


@dataclass(frozen=True, slots=True)
class Release:
    """One published release, equal to its accepted manifest. ``revision``: of the head, where it is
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
        return release_ref(self.manifest)


def manifest_ref(manifest: Doc) -> VersionRef:
    """A candidate by the digest that it states of itself: of what it would publish, and not of the
    attempt that would do it. Nothing is registered under it."""
    return VersionRef(MANIFEST, manifest["release_id"], "1", manifest["manifest_digest"])


def release_ref(manifest: Doc) -> VersionRef:
    """A published release by the digest that its accepted manifest is registered with
    (``release-record/1``: of all of it, with the attempt that published it)."""
    return VersionRef(MANIFEST, manifest["release_id"], "1", exact_digest(MANIFEST, manifest))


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
    most: int = MARKS_MAX,
) -> tuple[Release, ...]:  # fmt: skip
    """The tenant's releases, the newest first. Refused: one whose rows and manifest differ."""
    rows = conn.execute(_RELEASES, (tenant_id, name, name, heads, most)).fetchall()
    return tuple(_release(row) for row in rows)


def _release(row: Sequence[Any]) -> Release:
    release, scope, ordinal, lower, seen, revision, digest, body, *stored = row
    try:
        manifest = dict(body)
        own = manifest["publish_attempt"]["participants"][0]
        said = [manifest[m] for m in (
            "generation_id", "effect_key", "fingerprint", "manifest_digest",
            "expected_prior_release", "root_budget_id",
        )] + [own["job_id"], own["fence"], manifest["vector_validation_ref"],
              [[s["scope_id"], s["knowledge_sequence"], s["policy_epoch_at_build"],
                s["coverage_ref"]["id"]] for s in manifest["scope_vector"]]]  # fmt: skip
        whole = (
            exact_digest(MANIFEST, manifest) == digest
            and (manifest["release_id"], own["scope_id"]) == (release, scope)
            and manifest_problem(manifest) is None
            and same(said, stored)
        )
    except (KeyError, TypeError, IndexError, CommitRefusal):
        whole = False
    if not whole:
        raise CommitRefusal("release_records_differ", "unavailable", str(release))
    return Release(str(release), str(scope), int(ordinal), lower, seen,
                   None if revision is None else int(revision), manifest)  # fmt: skip


# --- who may be told -------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Mark:
    """What is asked about one manifest: which one it is, its cuts, and what its uses are of."""

    ref: VersionRef
    generation_id: str
    cuts: Cuts
    parts: frozenset[Part] = field(repr=False)

    @property
    def release_id(self) -> str:
        return self.ref.id


def mark_of(ref: VersionRef, manifest: Doc) -> Mark:
    """``ref``: ``release_ref`` of a published release, ``manifest_ref`` of a candidate."""
    uses = manifest["publish_attempt"]["read_policy_bindings"]
    parts: frozenset[Part] = frozenset().union(*map(parts_of, uses))
    return Mark(ref, str(manifest["generation_id"]), cuts(manifest), parts)


# Of a manifest only what a mark needs: a list asks about more of them than it shows.
_ASKED: Final = (
    "{1}, jsonb_build_object('release_id', {0}->'release_id',"
    " 'generation_id', {0}->'generation_id', 'scope_vector', {0}->'scope_vector',"
    " 'publish_attempt', jsonb_build_object('read_policy_bindings',"
    " {0}#>'{{publish_attempt,read_policy_bindings}}'))"
)
_MARKS: Final = (
    "SELECT " + _ASKED.format("a.body", "a.digest") + " FROM engine_p2.engine_release r"
    " JOIN j1_contract.job j ON j.job_id = r.publisher_job_id"
    " JOIN engine_p2.artifact_version a ON a.scope_id = r.manifest_scope"
    " AND a.kind = r.manifest_kind AND a.artifact_id = r.manifest_id"
    " AND a.version = r.manifest_version"
    " LEFT JOIN engine_p2.release_head h ON h.release_id = r.release_id"
    " WHERE j.tenant_id = %s AND (%s::text IS NULL OR r.release_id = %s)"
    " AND (NOT %s OR h.release_id IS NOT NULL)"
    ' ORDER BY r.published_lower_bound DESC, r.release_id COLLATE "C" LIMIT %s'
).encode()  # fmt: skip
_CANDIDATE_MARKS: Final = (
    "SELECT " + _ASKED.format(
        "v.body->'release_candidate'", "v.body#>>'{release_candidate,manifest_digest}'"
    ) + " FROM engine_p2.generation g"
    " JOIN engine_p2.artifact_version a ON a.kind = 'GenerationManifest'"
    " AND a.artifact_id = g.generation_id AND a.version = '1'"
    f" JOIN engine_p2.artifact_version v ON v.kind = '{VALIDATION}'"
    " AND v.artifact_id = g.validation_receipt_id AND v.version = '1'"
    " WHERE a.body->>'tenant_id' = %s AND g.state = 'validated'"
    ' ORDER BY g.created_at DESC, g.generation_id COLLATE "C" LIMIT %s'
).encode()  # fmt: skip


def release_marks(
    conn: Connection, tenant_id: str, *, name: str | None = None, heads: bool = False,
    most: int = MARKS_MAX,
) -> tuple[Mark, ...]:  # fmt: skip
    """The marks of the tenant's releases, the newest first. Nothing of them is checked here: who
    shows a release reads it whole (``read_releases``)."""
    return _marks(conn.execute(_MARKS, (tenant_id, name, name, heads, most)).fetchall())


def candidate_marks(conn: Connection, tenant_id: str, most: int = MARKS_MAX) -> tuple[Mark, ...]:
    """The marks of the last candidate of each validated generation, the newest first."""
    return _marks(conn.execute(_CANDIDATE_MARKS, (tenant_id, most)).fetchall())


def _marks(rows: Sequence[Sequence[Any]]) -> tuple[Mark, ...]:
    try:
        return tuple(
            mark_of(VersionRef(MANIFEST, body["release_id"], "1", digest), body)
            for digest, body in rows
        )
    except (KeyError, TypeError, ValueError):
        raise CommitRefusal("release_records_differ", "unavailable") from None


@dataclass(frozen=True, slots=True)
class Standing:
    """What holds for every release of the tenant at one moment. ``epochs``: of each scope, or
    ``None`` where it has a barrier. ``uses``: what each use at the scope's epoch is of, and whether
    it stands there. ``held``: where the assertions were accepted that an open repair holds."""

    epochs: Mapping[str, int | None]
    uses: Mapping[str, tuple[tuple[frozenset[Part], bool], ...]] = field(repr=False)
    held: tuple[tuple[str, int], ...] = field(repr=False)

    def tells(self, home: str, mark: Mark) -> bool:
        cut = dict(mark.cuts)
        if any(accepted <= cut.get(scope, 0) for scope, accepted in self.held):
            return False
        served: set[Part] = set()
        for scope in scopes_of(home, mark.cuts):
            mine = [(of, stands) for of, stands in self.uses.get(scope, ()) if of & mark.parts]
            if self.epochs.get(scope) is None or not mine or not all(s for _, s in mine):
                return False
            served = served.union(*(of for of, _ in mine))
        return mark.parts <= served


def standing_of(
    conn: Connection, gates: ReleaseGates, sources: PublicationSources, tenant_id: str, home: str
) -> Standing:
    """Ask everybody about every scope of the tenant and of ``home``, its publication scope.
    Refused ``unavailable``: one of them cannot say, whatever it was to be asked for."""
    held = held_cuts(conn, gates, tenant_id)
    scopes = scopes_of(home, latest_vector(conn, tenant_id))
    epochs = {scope: _epoch(conn, gates, tenant_id, scope) for scope in scopes}
    bindings, now = serve_bindings(conn, tenant_id, sources), database_now(conn)
    uses = {
        scope: tuple((parts_of(one), judged(gates, tenant_id, one, scope, now))
                     for one in bindings if one[AT] == epoch)
        for scope, epoch in epochs.items()
    }  # fmt: skip
    return Standing(epochs, uses, held)


def _epoch(conn: Connection, gates: ReleaseGates, tenant_id: str, scope: str) -> int | None:
    try:
        return scope_epochs(conn, gates, tenant_id, [scope])[scope]
    except CommitRefusal as refusal:
        if refusal.code == "scope_barrier":
            return None
        raise


def may_be_told(
    conn: Connection, gates: ReleaseGates, sources: PublicationSources, tenant_id: str, home: str,
    marks: Sequence[Mark],
) -> tuple[bool, ...]:  # fmt: skip
    """Whether each of them may be told now (module docstring)."""
    standing = standing_of(conn, gates, sources, tenant_id, home)
    return tuple(standing.tells(home, mark) for mark in marks)


def release_may_be_told(
    conn: Connection, gates: ReleaseGates, sources: PublicationSources, tenant_id: str, home: str,
    release: VersionRef,
) -> bool:  # fmt: skip
    """Whether the tenant may be told of the release now. One that never was is answered alike."""
    marks = release_marks(conn, tenant_id, name=release.id)
    return may_be_told(conn, gates, sources, tenant_id, home, marks) == (True,)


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
    "MARKS_MAX",
    "Mark",
    "Release",
    "candidate_marks",
    "cuts",
    "manifest_ref",
    "mark_of",
    "may_be_told",
    "read_releases",
    "release_marks",
    "release_may_be_told",
    "release_ref",
    "require_rows",
]
