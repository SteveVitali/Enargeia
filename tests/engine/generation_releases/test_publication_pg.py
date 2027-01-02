"""Validation and TX-P as jobs of the kernel on PostgreSQL (ADR-323 to ADR-326, ADR-330). Each test
commits in a copy of its own, with a budget root of its own. Synthetic fixture state only: a release
here was approved by nobody and delivered to nobody."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    ROW_QUERY,
    Generation,
    build,
    lock_tenant,
    read_generation,
)
from engine.causal_lineage import ASSERTION
from engine.execution import AttemptOutcome, Usage, cancel, claim, finish, read_job
from engine.generation_releases import (
    Mark,
    Operation,
    PublishedReleases,
    Release,
    ReleaseOperationHandler,
    Request,
    Validation,
    admit,
    candidate_marks,
    last_validation,
    mark_of,
    may_be_told,
    observe,
    publication,
    read_comparisons,
    read_operation,
    read_releases,
    read_validation,
    record_comparison,
    require_rows,
)
from engine.generation_releases import validation as validations
from tests.support.canonical_commits import (
    EPOCH,
    TENANT,
    FixtureUse,
    context,
)
from tests.support.canonical_projections import BUILDER
from tests.support.execution import AUTHORITY
from tests.support.generation_releases import (
    HOME,
    PUBLISHER,
    ROOT,
    FixtureSources,
    publication_scope,
    release_gates,
    resealed,
    serve_binding,
)
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import FixtureHolds
from tests.support.semantic_acceptance import LICENCE, connections, standing_world
from tests.support.support_attachments import accept_later

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]
CUT = (("A", 2), ("B", 2))
SERVE = "correction-fixture-use-serve"
WRITTEN = ("engine_p2.engine_release", "engine_p2.release_scope", "engine_p2.release_head",
           "engine_p2.operation_effect", "engine_p2.operation_effect_outcome",
           "g2_contract.outbox")  # fmt: skip
HELD = FixtureHolds(lambda node: node[1] == "fixture-assertion-1")


@pytest.fixture
def connect(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("release_jobs", owner=owner, copy_of=observed_again.name)
    for opened in connections(pg_cluster, name, owner):
        conn = opened()
        publication_scope(conn)
        build(conn, TENANT, CUT, BUILDER, capabilities=ROW_QUERY, now=now())
        conn.commit()
        yield opened


def now() -> datetime:
    return datetime.now(UTC)


def generation(conn: Any) -> Generation:
    found = read_generation(conn, TENANT, None)
    conn.commit()
    assert found is not None
    return found


def validation(conn: Any) -> Validation:
    found = last_validation(conn, TENANT, generation(conn))
    conn.commit()
    assert found is not None
    return found


def request(conn: Any, command: str, action: Any = "validate") -> Request:
    given = validation(conn).ref if action == "publish" else None
    return Request(action, generation(conn).ref, given, command, "p1", ROOT)


def asked(conn: Any, wanted: Request) -> Operation:
    """Admitted and committed."""
    try:
        done = admit(conn, wanted, context=context(HOME), authority=AUTHORITY, publisher=PUBLISHER)
        conn.commit()
    except CommitRefusal:
        conn.rollback()
        raise
    return done


def handler(connect: Connect, sources: Any = None, **gates: Any) -> ReleaseOperationHandler:
    said = sources or FixtureSources()
    return ReleaseOperationHandler(connect, release_gates(**gates), PUBLISHER, said)


def claimed(conn: Any, operation: Operation) -> tuple[Any, Any]:
    job = read_job(conn, operation.operation_id, [HOME], TENANT)
    assert job is not None
    held = claim(conn, job.job_id, f"attempt-{job.job_id}", handler(lambda: conn).reservation(job),
                 context(HOME))  # fmt: skip
    conn.commit()
    return job, held


def run(connect: Connect, operation: Operation, **gates: Any) -> Operation:
    """One attempt as the worker makes it, and what was recorded."""
    conn = connect()
    job, held = claimed(conn, operation)
    outcome = handler(connect, **gates).run(job, held, now)
    assert (outcome.effect_state, outcome.failure_class) == ("committed", None)
    assert finish(conn, job.job_id, held.fence, outcome, context(HOME)) == "succeeded"
    conn.commit()
    found = read_operation(conn, TENANT, operation.operation_id)
    conn.commit()
    assert found is not None
    return found


def validated(connect: Connect, command: str = "v1", **gates: Any) -> Validation:
    conn = connect()
    done = run(connect, asked(conn, request(conn, command)), **gates)
    assert (done.state, done.failure) == ("completed", None)
    return validation(conn)


def published(connect: Connect, command: str = "p1", **gates: Any) -> Operation:
    conn = connect()
    return run(connect, asked(conn, request(conn, command, "publish")), **gates)


def written(conn: Any) -> dict[str, int]:
    found = {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in WRITTEN}
    conn.commit()
    return found


def releases(conn: Any, **options: Any) -> tuple[Release, ...]:
    found = read_releases(conn, TENANT, **options)
    conn.commit()
    return found


def marks(*found: Release) -> list[Mark]:
    return [mark_of(release.ref, release.manifest) for release in found]


def told(conn: Any, sources: FixtureSources, *found: Release) -> tuple[bool, ...]:
    said = may_be_told(conn, release_gates(), sources, TENANT, HOME, marks(*found))
    conn.commit()
    return said


def refused(act: Callable[[], Any]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code


def damage(conn: Any, statement: str, rows: int = 1) -> None:
    assert conn.execute(statement.encode()).rowcount == rows, statement
    conn.commit()


def test_a_validated_generation_is_published_as_one_release(connect: Connect) -> None:
    conn = connect()
    before = written(conn)
    assert last_validation(conn, TENANT, generation(conn)) is None
    candidate = validated(connect).candidate
    assert [(s["scope_id"], s["knowledge_sequence"]) for s in candidate["scope_vector"]] == [*CUT]
    assert candidate["expected_prior_release"] is None and written(conn) == before
    done = published(connect)
    assert (done.state, done.failure) == ("completed", None)
    added = {t: n - before[t] for t, n in written(conn).items()}
    assert added == dict(zip(WRITTEN, (1, 2, 1, 1, 1, 1), strict=True))
    (release,) = releases(conn, heads=True)
    assert release.release_id == done.release_id == candidate["release_id"]
    assert (release.ordinal, release.revision, release.publication_scope) == (1, 1, HOME)
    assert release.observed_at is not None and release.observed_at >= release.lower_bound
    # another attempt than the validation's, and the same effect
    assert release.manifest["fingerprint"] == candidate["fingerprint"]
    (own,) = release.manifest["publish_attempt"]["participants"]
    assert own["job_id"] == done.operation_id
    row = conn.execute(
        "SELECT kind, state, dependency_id, max_attempts FROM g2_contract.outbox"
        " WHERE effect_key = %s", (release.manifest["effect_key"],),
    ).fetchone()  # fmt: skip
    assert row == ("publish", "pending", release.release_id, 5)  # owed, and delivered to nobody
    # the accepted manifest is registered as it is, by the digest of all of it (ADR-330 §3)
    row = conn.execute(
        "SELECT body, digest, digest_subject FROM engine_p2.artifact_version"
        " WHERE kind = 'EngineReleaseManifest'"
    ).fetchone()
    assert row == (release.manifest, release.ref.digest, "release-record/1")
    assert release.ref.digest != release.manifest["manifest_digest"]
    receipt = conn.execute(
        "SELECT outcome_id, outcome_ref FROM engine_p2.operation_effect_outcome"
        " WHERE effect_key = %s", (release.manifest["effect_key"],),
    ).fetchone()  # fmt: skip
    assert receipt == ("accepted", release.ref.to_json())
    assert require_rows(conn, TENANT, release).generation_id == generation(conn).generation_id
    assert told(conn, FixtureSources(), release) == (True,)
    assert not observe(conn, release.release_id)  # what was seen first stands
    assert releases(conn)[0].observed_at == release.observed_at
    (mark,) = candidate_marks(conn, TENANT)
    assert (mark.ref.digest, mark.cuts) == (candidate["manifest_digest"], CUT)
    assert not read_releases(conn, "another") and not candidate_marks(conn, "another")
    assert read_validation(conn, "another", validation(conn).validation_id) is None


def test_a_lost_answer_is_settled_and_the_same_effect_is_published_once(connect: Connect) -> None:
    """The COMMIT stood and did not answer: the record says so, and no second release is made."""
    conn = connect()
    validated(connect)
    operation = asked(conn, request(conn, "p1", "publish"))
    job, held = claimed(conn, operation)
    assert handler(connect).recorded(job) == "absent"

    class Lost:
        """A connection whose COMMIT of the work is done and then does not answer."""

        def __init__(self) -> None:
            self.conn, self.commits = connect(), 0

        def __getattr__(self, name: str) -> Any:
            return getattr(self.conn, name)

        def commit(self) -> None:
            self.conn.commit()
            self.commits += 1
            if self.commits == 2:
                raise psycopg.OperationalError("the connection is lost")

    lost: Any = Lost
    with pytest.raises(psycopg.OperationalError):
        handler(lost).run(job, held, now)
    (release,) = releases(conn)
    assert release.observed_at is None  # that it was committed is not that somebody saw it
    assert handler(connect).recorded(job) == "completed"
    assert releases(conn)[0].observed_at is not None
    settled = AttemptOutcome(held.attempt_id, "committed", None, Usage.of(attempts=1),
                             result_ref=job.job_id)  # fmt: skip
    finish(conn, job.job_id, held.fence, settled, context(HOME))
    conn.commit()
    assert asked(conn, request(conn, "p1", "publish")).release_id == release.release_id
    before = written(conn)
    again = published(connect, "p2")  # another command for the same candidate
    assert again.outcome is not None and again.outcome["replayed"] is True
    assert again.release_id == release.release_id and written(conn) == before
    damage(conn, "UPDATE engine_p2.engine_release SET fingerprint = repeat('a', 64)")
    other = published(connect, "p3")  # the same key for another effect
    assert (other.state, other.failure) == ("failed", "effect_conflict")
    assert refused(lambda: releases(conn)) == "release_records_differ"


def test_a_publication_that_was_cancelled_before_it_writes_nothing(connect: Connect) -> None:
    conn = connect()
    validated(connect)
    before = written(conn)
    job, held = claimed(conn, asked(conn, request(conn, "p1", "publish")))
    cancel(conn, job.cancellation_scope_id, "authority", context(HOME))
    conn.commit()
    outcome = handler(connect).run(job, held, now)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "stale_fence")
    assert written(conn) == before and handler(connect).recorded(job) == "absent"


def test_a_superseded_worker_publishes_nothing(connect: Connect) -> None:
    conn = connect()
    validated(connect)
    before = written(conn)
    job, held = claimed(conn, asked(conn, request(conn, "p1", "publish")))
    outcome = handler(connect).run(job, replace(held, fence=held.fence + 1), now)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "stale_fence")
    assert written(conn) == before


def test_a_lost_head_is_validated_again_and_never_overwritten(connect: Connect) -> None:
    conn = connect()
    first = validated(connect)
    assert published(connect).state == "completed"
    second = validated(connect, "v2")
    assert second.candidate["expected_prior_release"] == first.candidate["release_id"]
    # the head moves before the second one is published
    damage(conn, "UPDATE engine_p2.release_head SET revision = revision + 1")
    done = published(connect, "p2")
    assert done.state == "completed"  # its prior release is still the head
    (head,) = releases(conn, heads=True)
    assert (head.release_id, head.ordinal, head.revision) == (done.release_id, 2, 3)
    assert (
        refused(lambda: asked(conn, replace(request(conn, "p3", "publish"), validation=first.ref)))
        == "candidate_superseded"
    )
    validated(connect, "v3")
    operation = asked(conn, request(conn, "p4", "publish"))
    older = first.candidate["release_id"]
    damage(conn, f"UPDATE engine_p2.release_head SET release_id = '{older}'")
    before = written(conn)
    lost = run(connect, operation)
    assert (lost.state, lost.failure) == ("failed", "stale_head") and written(conn) == before


@pytest.mark.parametrize(
    ("harm", "code"),
    [("UPDATE engine_p2.assertion_index SET lineage_ref = 'another'"
      " WHERE assertion_id = 'fixture-assertion-1'", "components_differ"),
     ("UPDATE g2_contract.control_scope SET policy_epoch = policy_epoch + 1"
      " WHERE scope_id = 'B'", "policy_epoch_changed"),
     ("UPDATE g2_contract.control_scope SET barrier_installed = true WHERE scope_id = 'B'",
      "scope_barrier"),
     ("UPDATE engine_p2.generation SET state = 'abandoned'", "generation_not_validated")],
)  # fmt: skip
def test_what_changed_since_the_validation_stops_the_publication(
    connect: Connect, harm: str, code: str
) -> None:
    conn = connect()
    validated(connect)
    operation = asked(conn, request(conn, "p1", "publish"))
    before = written(conn)
    damage(conn, harm)
    done = run(connect, operation)
    assert (done.state, done.failure) == ("failed", code)
    assert written(conn) == before and releases(conn) == ()


@pytest.mark.parametrize(
    ("gates", "code"),
    [({"use": FixtureUse(denied={SERVE})}, "use_denied"),
     ({"use": FixtureUse(denied_in={(SERVE, "B")})}, "use_denied"),
     ({"use": FixtureUse(unknown={SERVE})}, "current_use_unknown"),
     ({"holds": None}, "repairs_unknown"),
     ({"holds": FixtureHolds(lambda node: node[1] == "fixture-assertion-2")},
      "release_content_held")],
)  # fmt: skip
def test_every_gate_is_asked_in_the_publication_itself(
    connect: Connect, gates: dict[str, Any], code: str
) -> None:
    conn = connect()
    validated(connect)
    before = written(conn)
    done = published(connect, **gates)
    assert (done.state, done.failure) == ("failed", code) and written(conn) == before


def test_rows_that_are_not_the_generations_are_not_validated(connect: Connect) -> None:
    conn = connect()
    damage(conn, "DELETE FROM engine_p2.source_link_index")
    done = run(connect, asked(conn, request(conn, "v1")))
    assert (done.state, done.failure) == ("failed", "components_differ")
    held = read_generation(conn, TENANT, done.generation_id)
    conn.commit()
    assert held is not None and held.state == "failed"
    wanted = Request("validate", held.ref, None, "v2", "p1", ROOT)
    assert run(connect, asked(conn, wanted)).failure == "generation_not_live"


def test_a_build_keeps_the_rows_that_a_published_head_rests_on(connect: Connect) -> None:
    """ADR-323 §3: it is refused unless its caller names the release that gives way. A failure of
    the rows makes nothing of the validation that the release had (ADR-330 §7)."""
    conn = connect()
    validated(connect)
    release = published(connect).release_id
    assert release is not None
    damage(conn, "UPDATE engine_p2.assertion_index SET lineage_ref = 'another'"
           " WHERE assertion_id = 'fixture-assertion-1'")  # fmt: skip
    (head,) = releases(conn, heads=True)
    assert refused(lambda: require_rows(conn, TENANT, head)) == "release_rows_differ"
    conn.rollback()
    failed = run(connect, asked(conn, request(conn, "v2")))
    assert failed.failure == "components_differ" and generation(conn).state == "validated"
    built = build(conn, TENANT, CUT, BUILDER, capabilities=ROW_QUERY, now=now())
    conn.commit()
    assert built.rewritten == 1  # what it wrote is what the release had
    assert require_rows(conn, TENANT, head).generation_id == head.manifest["generation_id"]
    # the target of the link is no longer registered, so a build writes another row of it
    damage(conn, "DELETE FROM engine_p2.source_link_index")
    damage(conn, f"DELETE FROM engine_p2.source_subject WHERE source_record_id = '{LICENCE}'")

    def again(*yielding: Any) -> Any:
        return build(conn, TENANT, CUT, BUILDER, capabilities=ROW_QUERY, now=now(),
                     yielding=yielding)  # fmt: skip

    assert refused(again) == "release_rests_on_rows"
    conn.rollback()
    assert refused(lambda: again(replace(head.ref, digest="a" * 64))) == "release_rests_on_rows"
    conn.rollback()
    assert again(head.ref).rewritten == 1
    assert refused(lambda: require_rows(conn, TENANT, head)) == "release_rows_differ"
    conn.rollback()


def test_one_operation_at_a_time_and_each_once(connect: Connect) -> None:
    busy, conn = connect(), connect()
    wanted = request(conn, "v1")
    lock_tenant(busy, TENANT)
    assert refused(lambda: asked(conn, wanted)) == "release_operation_open"
    busy.rollback()
    first = asked(conn, wanted)
    assert first.open and asked(conn, wanted) == first
    assert refused(lambda: asked(conn, request(conn, "v2"))) == "release_operation_open"
    other = replace(wanted, root_id="another")
    assert refused(lambda: asked(conn, other)) == "release_operation_differs"
    run(connect, first)
    assert refused(lambda: asked(conn, replace(other, command_id="v3"))) == "budget_root_differs"
    gone = replace(wanted.generation, id="generation-none")
    absent = replace(wanted, command_id="v4", generation=gone)
    assert refused(lambda: asked(conn, absent)) == "generation_absent"
    left = asked(conn, replace(wanted, command_id="v5"))
    job = read_job(conn, left.operation_id, [HOME], TENANT)
    assert job is not None
    cancel(conn, job.cancellation_scope_id, "authority", context(HOME))
    conn.commit()
    ended = read_operation(conn, TENANT, left.operation_id)
    assert ended is not None and (ended.state, ended.job_state) == ("unanswered", "cancelled")
    assert ended.ended_at is not None and ended.ended_at >= left.recorded_at


def test_a_scope_publishes_for_one_tenant(connect: Connect) -> None:
    conn = connect()
    validated(connect)
    assert published(connect).state == "completed"
    publication._require_own_scope(conn, HOME, TENANT)
    assert refused(lambda: publication._require_own_scope(conn, HOME, "t2")) == (
        "publication_scope_taken"
    )


def test_a_release_rests_on_what_was_accepted_by_its_cuts(connect: Connect) -> None:
    conn = connect()
    validated(connect)
    release = published(connect).release_id
    nodes = [(ASSERTION, "fixture-assertion-1", "1"), (ASSERTION, "another", "1"),
             ("Observation", "fixture-assertion-1", "1")]  # fmt: skip
    found = PublishedReleases().dependents(conn, TENANT, nodes, dict(CUT), 10)
    assert found is not None
    assert [(e.child, e.parent) for e in found] == [
        (("EngineReleaseManifest", release, "1"), nodes[0])
    ]
    assert PublishedReleases().dependents(conn, TENANT, nodes, dict(CUT), 0) is None
    assert PublishedReleases().dependents(conn, "another", nodes, dict(CUT), 10) == []
    conn.commit()


def test_a_comparison_is_kept_with_its_bound(connect: Connect) -> None:
    conn = connect()
    validated(connect)
    published(connect)
    validated(connect, "v2")
    published(connect, "p2")
    after, before = (one.manifest for one in releases(conn))
    _, body = record_comparison(
        conn, PUBLISHER, "comparison-1", TENANT, before, after, 1, "p1", now()
    )
    assert body["total"] == len(body["rows"]) == 0  # the same cut: only the act differs
    other = resealed(before, generation_id="another", storage_mode="canonical_segments")
    _, body = record_comparison(
        conn, PUBLISHER, "comparison-2", TENANT, other, after, 1, "p1", now()
    )
    assert (body["total"], len(body["rows"])) == (2, 1)

    def found(tenant: str = TENANT, earlier: str = before["release_id"], most: int = 10) -> Any:
        kept = read_comparisons(conn, tenant, after["release_id"], [earlier], most)
        return [name for name, _, _ in kept]

    assert found() == ["comparison-2", "comparison-1"] and found(most=1) == ["comparison-2"]
    assert found("another") == found(earlier="release-none") == []
    damage(conn, "UPDATE engine_p2.artifact_version SET body = body || '{\"total\": 7}'"
           " WHERE artifact_id = 'comparison-2'")  # fmt: skip
    assert refused(found) == "release_records_differ"
    conn.rollback()


def test_an_older_generation_never_takes_the_head(
    connect: Connect, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Neither while a repair holds what it has nor after that (ADR-330 §1)."""
    conn = connect()
    validated(connect)
    older = generation(conn)
    first = published(connect).release_id
    accept_later(connect(), standing_world())
    vector = (("A", 3), ("B", 2))
    newer = build(conn, TENANT, vector, BUILDER, capabilities=ROW_QUERY, now=now()).generation
    conn.commit()
    # nobody states what the proof of a vector over two groups is (D-DATA02A-6)
    undefined = run(connect, asked(conn, request(conn, "v2")))
    assert undefined.failure == "group_membership_undefined"
    one = validations._GROUPS + b" ORDER BY 1 LIMIT 1"
    monkeypatch.setattr(validations, "_GROUPS", one)
    validated(connect, "v3")
    second = published(connect, "p2").release_id
    before = written(conn)
    for command, holds in (("v4", HELD), ("v5", FixtureHolds(lambda node: False))):
        wanted = Request("validate", older.ref, None, command, "p1", ROOT)
        done = run(connect, asked(conn, wanted), holds=holds)
        assert (done.state, done.failure) == ("failed", "generation_superseded")
    (head,) = releases(conn, heads=True)
    assert (head.release_id, head.manifest["generation_id"]) == (second, newer.generation_id)
    assert written(conn) == before and [r.release_id for r in releases(conn)] == [second, first]
    later = PublishedReleases().dependents(conn, TENANT, [(ASSERTION, "later", "1")], {}, 10)
    assert later is not None and [edge.child[1] for edge in later] == [second]  # by its own cut


def test_a_generation_without_a_scope_of_the_head_never_follows_it(connect: Connect) -> None:
    """Both when it is validated and, had that been before, under the lock of the head."""
    conn = connect()
    validated(connect)
    first = published(connect).release_id
    validated(connect, "v2")
    operation = asked(conn, request(conn, "p2", "publish"))
    pins = ("policy_epoch_at_build, native_acceptance_vector_digest, ontology_vector_digest,"
            " mapping_vector_digest, resolution_vector_digest, coverage_manifest_ref")  # fmt: skip
    damage(conn, f"INSERT INTO engine_p2.release_scope (release_id, scope_id, knowledge_sequence,"
           f" {pins}) SELECT release_id, '{HOME}', 0, {pins} FROM engine_p2.release_scope"
           f" WHERE release_id = '{first}' AND scope_id = 'A'")  # fmt: skip
    before = written(conn)
    assert run(connect, operation).failure == "generation_superseded"
    assert run(connect, asked(conn, request(conn, "v3"))).failure == "generation_superseded"
    assert written(conn) == before


def test_scopes_at_different_epochs_publish_and_are_told_by_the_uses_of_now(
    connect: Connect,
) -> None:
    """The epoch of B moved after the build: the release says the one that the build had."""
    conn = connect()
    damage(conn, "UPDATE g2_contract.control_scope SET policy_epoch = policy_epoch + 1"
           " WHERE scope_id = 'B'")  # fmt: skip
    both = FixtureSources({"serving": lambda: [serve_binding(), serve_binding(EPOCH + 1)]})
    found = validated(connect, sources=both).candidate["scope_vector"]
    assert [scope["policy_epoch_at_build"] for scope in found] == [EPOCH, EPOCH]
    done = published(connect, sources=both)
    assert (done.state, done.failure) == ("completed", None)
    (release,) = releases(conn)
    assert told(conn, both, release) == (True,)
    assert told(conn, FixtureSources(), release) == (False,)  # nobody states a use for B now
