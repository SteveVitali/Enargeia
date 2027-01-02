"""TX-P: the one transaction that publishes a release (D201 §5 step 6; canonical §11.1; ADR-325).

"TX-P uses publisher's own job/fence and sorted scope/release locks. Verify all required
components, current policies, accepted vector and expected prior head, then publish one immutable
release vector/head/outbox." (canonical §11.1 step 6)

``publish`` runs in the publisher's open transaction. The one order of its locks: the tenant's
(the caller took it, so no index row of the tenant moves), the control rows of the publication
scope and of every included scope by ascending ID, the release head, and then the kernel's in the
kernel's own order. Before the first of them but the tenant's it reads every row again and compares
it with the generation, so that no scope waits for that.

An effect key that was published before is answered first: the same fingerprint gives the release
that is there, another one conflicts. Then the prior head must be exactly the one that the
candidate names. A candidate that lost that comparison is not repaired: the generation is
validated again, which makes another candidate (``stale_head``).

It writes the sealed manifest, the release, its scopes, the head, the effect and one pending outbox
row, or nothing. ``published_lower_bound`` is the database clock after the locks: nobody saw the
release before it. Whether and when it became visible is another question, which only a later
transaction can answer (``observe``). That a release is published says nothing of a delivery.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, conforms, validate_vector
from engine.canonical_projections import Bounds, Builder, Generation, read_rows
from engine.codec import VersionRef, encode, owner_digest
from engine.execution import scoped_ref
from engine.schemas import D201

from .gates import ReleaseGates, held_cuts, require_free, require_served, scope_epochs
from .manifests import MANIFEST, Cuts, Doc, candidate_problem, manifest_problem, same
from .record_store import Connection, database_now, read_record, store_record
from .validation import (
    VECTOR,
    Validation,
    attempted,
    generation_facts,
    last_validation,
    require_covered,
)

EFFECT: Final = "engine_release"
OUTBOX_ATTEMPTS: Final = 5


@dataclass(frozen=True, slots=True)
class Published:
    """``replayed``: this effect had been published before."""

    release_id: str
    ordinal: int
    replayed: bool


def scopes_of(publication_scope: str, vector: Cuts) -> tuple[str, ...]:
    return tuple(sorted({publication_scope, *(scope for scope, _ in vector)}))


def publish(
    conn: Connection, tenant_id: str, held: Generation, validation: Validation,
    publisher: Builder, gates: ReleaseGates, *, root_id: str,
    authorize: Callable[[int], Mapping[str, Any]], deadline: datetime, bounds: Bounds,
    beat: Any = lambda: None,
) -> Published:  # fmt: skip
    """Publish the candidate of ``validation`` into the scope of ``publisher`` (module docstring).
    ``authorize``: the kernel's word that the job may still act, at the scope's stored epoch, which
    gives the participant that it speaks for. It is asked last."""
    candidate, home = validation.candidate, publisher.scope_id
    vector = held.vector
    _require_last(conn, tenant_id, held, validation)
    if candidate["root_budget_id"] != root_id:
        raise CommitRefusal("budget_root_differs", "conflict")
    rows = _require_whole(conn, tenant_id, held, candidate, bounds, beat)
    now = database_now(conn)
    epochs = scope_epochs(conn, gates, tenant_id, scopes_of(home, vector), now, owned=home)
    _require_own_scope(conn, home, tenant_id)
    prior, revision = _locked_head(conn, home)
    now = database_now(conn)  # whatever was waited for, the questions are asked after it
    bindings = candidate["publish_attempt"]["read_policy_bindings"]
    require_served(gates, tenant_id, bindings, epochs, now)
    require_free(held_cuts(conn, gates, tenant_id), vector)
    if (before := _published(conn, home, candidate)) is not None:
        return before
    if prior != candidate["expected_prior_release"]:
        raise CommitRefusal("stale_head", "stale")
    require_covered(rows, bindings)
    if not validate_vector(conn, vector).coherent:
        raise CommitRefusal("vector_not_coherent", "unavailable")
    own = authorize(epochs[home])
    now = database_now(conn)
    manifest = candidate | {"publish_attempt": attempted(own, bindings, now)}
    if (problem := manifest_problem(manifest)) is not None:
        raise CommitRefusal(problem, "unavailable")
    return _write(conn, tenant_id, publisher, manifest, own, revision, deadline, now)


def _require_last(
    conn: Connection, tenant_id: str, held: Generation, validation: Validation
) -> None:
    """Only the last validation of a validated generation may be published."""
    last = last_validation(conn, tenant_id, held)
    if last is None:
        raise CommitRefusal("generation_not_validated", "conflict")
    if last.ref != validation.ref:
        raise CommitRefusal("candidate_superseded", "stale")


def _require_whole(
    conn: Connection, tenant_id: str, held: Generation, candidate: Doc, bounds: Bounds, beat: Any
) -> Any:
    """The accepted rows, once the candidate is a release of what they give now."""
    named = VersionRef.from_json(candidate["vector_validation_ref"])
    proof = read_record(conn, VECTOR, named.id)
    if proof is None or not same(proof["artifact"], named.to_json()):
        raise CommitRefusal("release_records_differ", "unavailable", "vector validation")
    if not conforms(proof, D201, VECTOR):
        raise CommitRefusal("release_records_differ", "unavailable", "vector validation")
    facts = generation_facts(conn, tenant_id, held, proof, bounds, beat)
    if (problem := candidate_problem(facts, candidate)) is not None:
        raise CommitRefusal(problem, "conflict")
    return read_rows(conn, tenant_id, held.vector, bounds, beat)


_HEAD: Final = (
    b"SELECT release_id, revision FROM engine_p2.release_head WHERE publication_scope = %s"
    b" FOR UPDATE"
)
_FOREIGN: Final = (
    b"SELECT EXISTS (SELECT 1 FROM engine_p2.engine_release r JOIN j1_contract.job j"
    b" ON j.job_id = r.publisher_job_id WHERE r.publication_scope = %s"
    b" AND j.tenant_id IS DISTINCT FROM %s)"
)


def _require_own_scope(conn: Connection, home: str, tenant_id: str) -> None:
    """A scope has one head, so it is the publication scope of one tenant (ADR-325 §2)."""
    row = conn.execute(_FOREIGN, (home, tenant_id)).fetchone()
    if row is None or row[0] is not False:
        raise CommitRefusal("publication_scope_taken", "forbidden")


def _locked_head(conn: Connection, home: str) -> tuple[str | None, int]:
    """The head and its revision. The control row of the scope is held, so a scope without a head
    gets none until this transaction ends."""
    row = conn.execute(_HEAD, (home,)).fetchone()
    return (None, 0) if row is None else (str(row[0]), int(row[1]))


def _published(conn: Connection, home: str, candidate: Doc) -> Published | None:
    row = conn.execute(
        b"SELECT release_id, ordinal, fingerprint FROM engine_p2.engine_release"
        b" WHERE publication_scope = %s AND effect_key = %s",
        (home, candidate["effect_key"]),
    ).fetchone()
    if row is None:
        return None
    if row[2] != candidate["fingerprint"]:
        raise CommitRefusal("effect_conflict", "conflict")
    return Published(str(row[0]), int(row[1]), True)


def _write(
    conn: Connection, tenant_id: str, publisher: Builder, manifest: Doc, own: Mapping[str, Any],
    revision: int, deadline: datetime, now: datetime,
) -> Published:  # fmt: skip
    home, release = publisher.scope_id, str(manifest["release_id"])
    root, effect = manifest["root_budget_id"], manifest["effect_key"]
    store_record(conn, publisher, {"manifest": dict(manifest)}, MANIFEST, release, now)
    row = conn.execute(
        b"UPDATE g2_contract.control_scope SET publication_high_water = publication_high_water + 1"
        b" WHERE scope_id = %s RETURNING publication_high_water",
        (home,),
    ).fetchone()
    if row is None:
        raise CommitRefusal("control_unavailable", "unavailable", home)
    ordinal = int(row[0])
    conn.execute(
        b"INSERT INTO engine_p2.engine_release (release_id, generation_id, publication_scope,"
        b" ordinal, prior_release_id, publisher_job_id, publisher_fence, effect_key, fingerprint,"
        b" published_lower_bound, visibility_observed_at, manifest_scope, manifest_kind,"
        b" manifest_id, manifest_version, projection_manifest_digest, vector_validation_ref,"
        b" root_ledger_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, %s, %s, %s, '1',"
        b" %s, %s::jsonb, %s)",
        (release, manifest["generation_id"], home, ordinal, manifest["expected_prior_release"],
         own["job_id"], own["fence"], effect, manifest["fingerprint"], now, home, MANIFEST,
         release, manifest["manifest_digest"], _json(manifest["vector_validation_ref"]), root),
    )  # fmt: skip
    for scope in manifest["scope_vector"]:
        conn.execute(
            b"INSERT INTO engine_p2.release_scope (release_id, scope_id, knowledge_sequence,"
            b" policy_epoch_at_build, native_acceptance_vector_digest, ontology_vector_digest,"
            b" mapping_vector_digest, resolution_vector_digest, coverage_manifest_ref)"
            b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (release, scope["scope_id"], scope["knowledge_sequence"],
             scope["policy_epoch_at_build"], _pins("native_acceptance_refs", scope),
             _pins("ontology_refs", scope), _pins("mapping_refs", scope),
             _pins("resolution_ref", scope), scope["coverage_ref"]["id"]),
        )  # fmt: skip
    _move_head(conn, home, release, revision)
    conn.execute(
        b"INSERT INTO engine_p2.operation_effect (root_ledger_id, operation_kind, effect_key,"
        b" fingerprint, subject_scope, subject_kind, subject_id, subject_version, recorded_at)"
        b" VALUES (%s, %s, %s, %s, %s, %s, %s, '1', %s)",
        (root, EFFECT, effect, manifest["fingerprint"], home, MANIFEST, release, now),
    )
    conn.execute(
        b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
        b" dependency_id, state, fence, lease_until, attempts, max_attempts, deadline,"
        b" next_attempt_at) VALUES (%s, %s, %s, 'publish', %s, %s, 'pending', 0, NULL, 0, %s, %s,"
        b" NULL)",
        (scoped_ref("release-outbox", home, release), home, tenant_id, effect, release,
         OUTBOX_ATTEMPTS, deadline),
    )  # fmt: skip
    return Published(release, ordinal, False)


def _move_head(conn: Connection, home: str, release: str, revision: int) -> None:
    """The compare-and-set. The row is locked, so what it misses is no race but a fault."""
    if revision == 0:
        moved = conn.execute(
            b"INSERT INTO engine_p2.release_head (publication_scope, release_id, revision)"
            b" VALUES (%s, %s, 1) ON CONFLICT DO NOTHING",
            (home, release),
        ).rowcount
    else:
        moved = conn.execute(
            b"UPDATE engine_p2.release_head SET release_id = %s, revision = revision + 1"
            b" WHERE publication_scope = %s AND revision = %s",
            (release, home, revision),
        ).rowcount
    if moved != 1:
        raise CommitRefusal("stale_head", "stale")


def _pins(member: str, scope: Doc) -> str:
    """The digest of one member of a scope's pins, under its name."""
    artifact = {"kind": "ReleaseScopePins", "id": member, "version": "1"}
    return owner_digest("logical-artifact/1", {"artifact": artifact, member: scope[member]}).hex


def _json(value: Any) -> str:
    return encode(value).decode()


def observe(conn: Connection, release_id: str) -> bool:
    """Record that a transaction which began after the COMMIT saw the release, once. What was seen
    first stands; the clock is the one of this statement, after the release's own."""
    return conn.execute(
        b"UPDATE engine_p2.engine_release SET visibility_observed_at = clock_timestamp()"
        b" WHERE release_id = %s AND visibility_observed_at IS NULL",
        (release_id,),
    ).rowcount == 1  # fmt: skip


__all__ = ["EFFECT", "Published", "observe", "publish", "scopes_of"]
