"""The one act on PostgreSQL (AC1, AC2): accepted, replayed, refused, lost and raced. Every
activation, subject, predicate and policy row is synthetic fixture state."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from dataclasses import astuple
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitOutcomeUnknown, CommitRefusal, commit_change
from engine.canonical_content import NativeRef
from engine.codec import VersionRef
from engine.semantic_acceptance import (
    AssertionIdentity,
    StoredEvidence,
    StoredHandles,
    accepted_rows,
    read_accepted,
    read_accepted_assertion,
)
from engine.semantic_acceptance import act as act_module
from engine.semantic_acceptance.act import NOT_LOOKED_UP
from engine.semantic_eligibility import Replaced
from engine.use_policy import SourceHold
from tests.support.bound_uses import ACTS, JUDGED, BoundUses
from tests.support.canonical_commits import TENANT, CommitWorld, FixtureUse
from tests.support.change_cases import (
    STALE_OR_INCOMPLETE,
    another_activation,
    on_heads,
    other_effect,
    rebind,
    supersede,
)
from tests.support.semantic_acceptance import (
    IDENTITIES,
    RELATION_ID,
    STATUS_ID,
    UNTIL,
    AcceptedCopy,
    acceptance,
    at_epoch,
    change,
    rows_written,
)
from tests.support.semantic_eligibility import AssertionWorld

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection]


def staged(conn: Any, assertions: AssertionWorld, **changes: Any) -> Any:
    proposal = change(CommitWorld(conn), assertions, **changes)
    conn.commit()
    return proposal


def staged_apart(conn: Any, assertions: AssertionWorld, **changes: Any) -> Any:
    """``staged`` in a copy other tests stage in too."""
    return staged(conn, assertions, name=f"content-{uuid.uuid4().hex}", **changes)


def commit(conn: Any, assertions: AssertionWorld, proposal: Any, **options: Any) -> Any:
    identities = options.pop("identities", IDENTITIES)
    act = acceptance(assertions, **options)
    return act.commit(conn, proposal, identities, tenant_id=TENANT)


def refused(conn: Any, assertions: AssertionWorld, proposal: Any, **options: Any) -> Any:
    """The refusal's disposition and code, once nothing was written and the connection is idle."""
    before = rows_written(conn)
    with pytest.raises(CommitRefusal) as caught:
        commit(conn, assertions, proposal, **options)
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert rows_written(conn) == before
    return caught.value.disposition, caught.value.code


def test_the_change_is_accepted_with_its_exact_envelopes(
    accepted_copy: AcceptedCopy, accepted_world: CommitWorld
) -> None:
    done, reader = accepted_copy.change, accepted_world.conn
    assert done.acceptance.members == (("A", 2), ("B", 2)) and not done.acceptance.replayed
    by_id = {a.identity: a for a in done.assertions}
    assert set(by_id) == {STATUS_ID, RELATION_ID}
    status, relation = by_id[STATUS_ID].envelope(), by_id[RELATION_ID].envelope()
    assert status["knowledge_commit"] == {"scope_id": "A", "sequence": 2}
    assert relation["knowledge_commit"] == {"scope_id": "B", "sequence": 2}
    assert status["proposal"]["knowledge_commit"] is None
    assert status["acceptance_group_id"] == done.acceptance.group_id == "G2"
    assert status["retention_ref"]["id"] == "scenario-retention"
    assert read_accepted(reader, TENANT, "G2") == done.assertions
    assert read_accepted_assertion(reader, TENANT, STATUS_ID) == by_id[STATUS_ID]
    row = accepted_world.value(
        "SELECT value_state, projection_status, valid_extent_id IS NOT NULL,"
        " split_part(projection_receipt_ref, ':', 2), lineage_ref, support_state, temporal_role,"
        " unknown_reason FROM engine_p2.assertion_index WHERE assertion_id = 'fixture-assertion-1'"
    )
    assert row == ("present", "native_only", True, "assertion-index/2",
                   "lineage-acceptance-content", "supported", "source_effective",
                   "literal only; no canonical meaning asserted")  # fmt: skip


# The parents of D201 examples 10 and 11 that have no version (test_dependencies says it offline).
VERSIONLESS = {"C201.NativeAcceptedBatchV2", "C201.NativeObservationV2",
               "D201.SourceRecordHandleV2", "F1.UseEvaluation", "projection"}  # fmt: skip


def test_each_dependency_is_one_row_and_its_parent_is_found_by_it(
    accepted_copy: AcceptedCopy, accepted_world: CommitWorld
) -> None:
    stated = {(a.identity.assertion_id, *astuple(d))
              for a in accepted_copy.change.assertions for d in a.dependencies}  # fmt: skip
    rows = accepted_world.conn.execute(
        "SELECT assertion_id, parent_kind, parent_id, parent_version, parent_scope, role,"
        " dependency_kind, field_selector FROM engine_p2.assertion_dependency"
    ).fetchall()
    assert len(rows) == len(stated) and set(rows) == stated
    assert {r[1] for r in rows if r[3] == ""} == VERSIONLESS
    bound = accepted_world.conn.execute(
        "SELECT DISTINCT assertion_id FROM engine_p2.assertion_dependency"
        " WHERE parent_kind = 'ActivationBinding' AND parent_id = 'activation-1'"
    ).fetchall()
    assert {b for (b,) in bound} == {STATUS_ID.assertion_id, RELATION_ID.assertion_id}


def test_an_accepted_assertion_of_another_tenant_is_absent(accepted_world: CommitWorld) -> None:
    conn = accepted_world.conn
    assert read_accepted(conn, "t2", "G2") is None is read_accepted(conn, TENANT, "G-none")
    assert read_accepted_assertion(conn, "t2", STATUS_ID) is None
    assert read_accepted_assertion(conn, TENANT, AssertionIdentity("none", "1")) is None


NOT_WHOLE = [
    (("DELETE FROM engine_p2.source_link_index",
      "DELETE FROM engine_p2.assertion_index WHERE assertion_id = 'fixture-assertion-2'",
      "DELETE FROM engine_p2.assertion_dependency WHERE assertion_id = 'fixture-assertion-2'",
      "DELETE FROM engine_p2.assertion_version WHERE assertion_id = 'fixture-assertion-2'"),
     "accepted_rows_differ"),
    (("DELETE FROM engine_p2.assertion_index",), "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET support_state = 'unresolved'",),
     "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET value_state = 'unknown'",), "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET unit_id = 'm2'",), "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET conflict_group = 'g'",), "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET valid_extent_id = NULL",), "accepted_index_differs"),
    (("UPDATE engine_p2.temporal_extent SET bounds = '[)'",), "accepted_index_differs"),
    # the relation's link, its receipt and the version that decides how both are read
    (("DELETE FROM engine_p2.source_link_index",), "accepted_index_differs"),
    (("UPDATE engine_p2.source_link_index SET target_record_id = source_record_id,"
      " target_type = subject_type",),
     "accepted_index_differs"),
    (("UPDATE engine_p2.source_link_index SET projection_receipt_ref = 'other'",),
     "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET projection_receipt_ref = 'other'",),
     "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET unknown_reason = 'other'",), "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/1'",),
     "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/3'",),
     "accepted_index_differs"),
    (("UPDATE engine_p2.assertion_version SET retention_ref = 'other'",),
     "accepted_retention_differs"),
    ((f"UPDATE engine_p2.assertion_index SET semantic_digest = '{'0' * 64}'",),
     "accepted_index_differs"),
    ((f"UPDATE engine_p2.assertion_version SET semantic_digest = '{'0' * 64}'",),
     "accepted_digest_differs"),
    ((f"UPDATE engine_p2.artifact_version SET digest = '{'0' * 64}'"
      " WHERE kind = 'retention_policy'",), "retention_artifact_differs"),
    (("UPDATE engine_p2.artifact_version SET body = body || '{\"complete\": false}'"
      " WHERE artifact_id = 'acceptance-content'",), "content_digest_differs"),
    (("DELETE FROM engine_p2.change_set WHERE scope_id = 'B'",), "accepted_change_missing"),
    (("DELETE FROM engine_p2.assertion_dependency WHERE parent_kind = 'ActivationBinding'",),
     "accepted_dependencies_differ"),
    (("UPDATE engine_p2.assertion_dependency SET dependency_kind = 'evidence'"
      " WHERE parent_kind = 'ActivationBinding'",), "accepted_dependencies_differ"),
]  # fmt: skip


@pytest.mark.parametrize(("statements", "code"), NOT_WHOLE)
def test_a_reading_is_complete_or_refused(
    accepted_world: CommitWorld, statements: tuple[str, ...], code: str
) -> None:
    for statement in statements:
        accepted_world.x(statement)
    with pytest.raises(CommitRefusal) as caught:
        read_accepted(accepted_world.conn, TENANT, "G2")
    assert (caught.value.disposition, caught.value.code) == ("unavailable", code)


def test_a_repeated_request_answers_what_it_accepted(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    first = commit(conn, assertions, proposal)
    written = rows_written(conn)
    again = commit(acceptance_scopes(), assertions, proposal)
    assert again.acceptance.replayed and again.assertions == first.assertions
    assert again.acceptance.receipt_ref == first.acceptance.receipt_ref
    assert rows_written(conn) == written


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ({"may_promote": False}, ("forbidden", "authority_denied")),
        ({"active": None}, ("unavailable", "active_head_unknown")),
        ({"generation": 4}, ("stale", "control_generation_changed")),
    ],
)
def test_a_receipt_is_never_returned_once_the_activation_is_not_eligible(
    acceptance_scopes: Connect, assertions: AssertionWorld, answers: Any, expected: Any
) -> None:
    """D-SEM04E-3: the same request, first after its activation lost its standing."""
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    commit(conn, assertions, proposal)
    assertions.chain.answers = answers
    assert refused(conn, assertions, proposal) == expected
    assertions.chain.answers = {}
    assert commit(conn, assertions, proposal).acceptance.replayed


def test_a_repeat_under_other_identities_conflicts(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    commit(conn, assertions, proposal)
    others = IDENTITIES | {"expected-status": AssertionIdentity("another", "1")}
    expected = ("conflict", "accepted_identities_differ")
    assert refused(conn, assertions, proposal, identities=others) == expected


def test_a_lost_acknowledgement_is_unknown_and_the_same_request_settles_it(
    acceptance_scopes: Connect, assertions: AssertionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    commits = conn.commit

    def lost() -> None:
        commits()
        raise psycopg.OperationalError("the connection was lost")

    monkeypatch.setattr(conn, "commit", lost)
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, assertions, proposal)
    settled = commit(acceptance_scopes(), assertions, proposal)
    assert settled.acceptance.replayed and len(settled.assertions) == 2


def test_a_refusal_after_a_lost_answer_does_not_say_nothing_was_accepted(
    acceptance_scopes: Connect, assertions: AssertionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its activation is withdrawn before the request is sent again: the check withholds the
    receipt without looking the effect up. The group settles what was accepted."""
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    commits = conn.commit

    def lost() -> None:
        commits()
        raise psycopg.OperationalError("the connection was lost")

    monkeypatch.setattr(conn, "commit", lost)
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, assertions, proposal)
    assertions.chain.answers = {"may_promote": False}
    again = acceptance_scopes()
    with pytest.raises(CommitRefusal, match=NOT_LOOKED_UP):
        commit(again, assertions, proposal)
    assert len(read_accepted(again, TENANT, "G2") or ()) == 2


def test_authority_lost_while_the_rows_are_written_accepts_nothing(
    acceptance_scopes: Connect, assertions: AssertionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    conn, write = acceptance_scopes(), accepted_rows.write_assertion
    proposal = staged(conn, assertions)

    def then_withdrawn(*given: Any) -> None:
        write(*given)
        assertions.chain.answers = {"may_promote": False}

    monkeypatch.setattr(act_module, "write_assertion", then_withdrawn)
    assert refused(conn, assertions, proposal) == ("forbidden", "authority_denied")


def test_a_transaction_that_runs_again_is_judged_again(
    acceptance_scopes: Connect, assertions: AssertionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first answer is good for the first transaction only."""
    conn, write = acceptance_scopes(), accepted_rows.write_assertion
    tried: list[Any] = []
    proposal = staged(conn, assertions)

    def once(*given: Any) -> None:
        tried.append(given)
        if len(tried) == 1:
            raise psycopg.errors.SerializationFailure("synthetic")
        write(*given)

    monkeypatch.setattr(act_module, "write_assertion", once)
    assert len(commit(conn, assertions, proposal).assertions) == 2
    assert len(tried) == 3


def test_a_first_step_that_ends_its_transaction_is_refused(
    refusing_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn, act = refusing_scopes(), acceptance(assertions)
    proposal = staged_apart(conn, assertions)
    before = rows_written(conn)
    for ends in ((b"COMMIT",), (b"ROLLBACK",), (b"COMMIT", b"BEGIN ISOLATION LEVEL SERIALIZABLE")):

        def first(conn: Any, ends: tuple[bytes, ...] = ends) -> None:
            for statement in ends:
                conn.execute(statement)

        with pytest.raises(CommitRefusal, match="transaction_left"):
            commit_change(
                conn, proposal, tenant_id=TENANT, validators=act._validators, gates=act._gates,
                retention_ref="scenario-retention", first=first,
            )  # fmt: skip
        assert rows_written(conn) == before


def at_once(*acts: Callable[[], Any]) -> list[Any]:
    start, found = threading.Barrier(len(acts)), [None] * len(acts)

    def run(i: int, act: Callable[[], Any]) -> None:
        start.wait(30)
        try:
            found[i] = act()
        except BaseException as failed:
            found[i] = failed  # type: ignore[call-overload]

    threads = [threading.Thread(target=run, args=(i, a)) for i, a in enumerate(acts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(90)
    assert not any(t.is_alive() for t in threads)
    return found


def test_two_callers_of_one_request_accept_it_once(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    left, right = acceptance_scopes(), acceptance_scopes()
    proposal = staged(left, assertions)
    found = at_once(*(lambda c=c: commit(c, assertions, proposal) for c in (left, right)))
    assert sorted(f.acceptance.replayed for f in found) == [False, True]
    assert found[0].assertions == found[1].assertions


def test_two_changes_of_one_head_and_identity_accept_one(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    left, right = acceptance_scopes(), acceptance_scopes()
    one = staged(left, assertions)
    two = staged(left, assertions, edit=other_effect, name="other-content")
    found = at_once(lambda: commit(left, assertions, one), lambda: commit(right, assertions, two))
    failed = [f for f in found if isinstance(f, BaseException)]
    assert [(type(f), getattr(f, "code", None)) for f in failed] == [(CommitRefusal, "stale_head")]
    counts = rows_written(acceptance_scopes())
    assert (counts["assertion_version"], counts["assertion_index"]) == (2, 2)


def test_an_identity_in_use_is_never_taken_again(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    """A later change on the current heads, whatever version it names."""
    conn = acceptance_scopes()
    commit(conn, assertions, staged(conn, assertions))
    heads = {s: CommitWorld(conn).head(s) for s in "AB"}
    proposal = staged(conn, assertions, edit=on_heads(heads), name="later-content", base=2)
    identities = IDENTITIES | {"expected-status": AssertionIdentity("fixture-assertion-1", "2")}
    expected = ("conflict", "identifier_conflict")
    assert refused(conn, assertions, proposal, identities=identities) == expected
    fresh = {e: AssertionIdentity(f"later-{e}", "1") for e in IDENTITIES}
    assert commit(conn, assertions, proposal, identities=fresh).acceptance.group_id == "G3"


def test_a_failure_after_the_kernels_writes_rolls_everything_back(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    CommitWorld(conn).x(
        "DELETE FROM engine_p2.predicate_domain WHERE predicate_id ="
        " 'predicate.source_declared_shared_site'"
    )
    conn.commit()
    assert refused(conn, assertions, proposal) == ("invalid", "predicate_endpoint_differs")


def test_a_control_row_held_too_long_accepts_nothing(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn, holder = acceptance_scopes(), acceptance_scopes()
    proposal = staged(conn, assertions)
    conn.execute("SET lock_timeout = '300ms'")
    conn.commit()
    holder.execute("SELECT 1 FROM g2_contract.control_scope WHERE scope_id = 'A' FOR UPDATE")
    assert refused(conn, assertions, proposal)[0] == "unavailable"
    holder.rollback()
    assert not commit(conn, assertions, proposal).acceptance.replayed


@pytest.mark.parametrize(("edit", "expected"), STALE_OR_INCOMPLETE)
def test_a_stale_or_incomplete_request_is_refused(
    refusing_scopes: Connect, assertions: AssertionWorld, edit: Any, expected: Any
) -> None:
    conn = refusing_scopes()
    assert refused(conn, assertions, staged_apart(conn, assertions, edit=edit)) == expected


def test_a_replacement_waits_for_the_owner_of_closures(
    refusing_scopes: Connect, assertions: AssertionWorld
) -> None:
    """Every fact of the replaced assertion is given, so only the missing owner refuses."""
    conn = refusing_scopes()
    proposal = staged_apart(conn, assertions, contents=supersede)
    assert refused(conn, assertions, proposal) == ("unavailable", "closure_unowned")


def test_an_activation_no_assertion_cites_is_refused(
    refusing_scopes: Connect, assertions: AssertionWorld
) -> None:
    """The check refuses it before the act compares the two sets."""
    conn = refusing_scopes()
    proposal = staged_apart(conn, assertions, edit=another_activation)
    assert refused(conn, assertions, proposal)[0] == "absent"


@pytest.mark.parametrize(
    ("use", "expected"),
    [
        (FixtureUse(denied={"correction-fixture-use-store"}), ("forbidden", "use_denied")),
        (FixtureUse(unknown={"correction-fixture-use-derive"}),
         ("unavailable", "current_use_unknown")),
    ],
)  # fmt: skip
def test_a_denied_or_unknown_use_accepts_nothing(
    refusing_scopes: Connect, assertions: AssertionWorld, use: FixtureUse, expected: Any
) -> None:
    conn = refusing_scopes()
    assert refused(conn, assertions, staged_apart(conn, assertions), use=use) == expected


@pytest.mark.parametrize(
    ("identities", "code"),
    [
        ({"expected-status": STATUS_ID}, "identity_set_differs"),
        (dict.fromkeys(IDENTITIES, STATUS_ID), "identity_repeated"),
        (IDENTITIES | {"expected-status": ("fixture-assertion-1", "1")}, "identities_malformed"),
        (IDENTITIES | {"expected-status": AssertionIdentity("é" * 257, "1")},
         "identities_malformed"),
        (IDENTITIES | {"expected-status": AssertionIdentity("a\x00", "1")},
         "identities_malformed"),
        (IDENTITIES | {"expected-status": AssertionIdentity("a", "")}, "identities_malformed"),
        ([], "identities_malformed"),
    ],
)  # fmt: skip
def test_each_effect_needs_one_storable_identity(
    refusing_scopes: Connect, assertions: AssertionWorld, identities: Any, code: str
) -> None:
    conn = refusing_scopes()
    found = refused(conn, assertions, staged_apart(conn, assertions), identities=identities)
    assert found == ("invalid", code)


def bound_change(conn: Any, assertions: AssertionWorld, uses: BoundUses, **changes: Any) -> Any:
    """The change with every use binding recorded in ``uses``."""
    bound = {act: uses.record(act) for act in ACTS}
    world = CommitWorld(conn)
    world.stage_sealed("retention_policy", "keep-forever", {"keep": "forever"})
    at_epoch(world, assertions, bound["store"]["current_policy_epoch_at_gate"])
    return staged(conn, assertions, edit=rebind(bound, **changes))


def test_the_real_gate_decides_inside_the_transaction(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    """D-DATA02A-2: the bound derive and store uses, evaluated again by the one policy evaluator
    while the change holds its rows. A hold installed after the permit writes nothing."""
    conn, uses = acceptance_scopes(), BoundUses(until=UNTIL)
    proposal = bound_change(conn, assertions, uses)
    assert len(commit(conn, assertions, proposal, use=uses.gate()).assertions) == 2
    resources = frozenset(uses.request("store").scope.resource_versions)
    hold = SourceHold("hold-1", resources, frozenset(), "synthetic", False, "collector", JUDGED)
    uses.registry.install_hold(hold, now=JUDGED)
    found = refused(conn, assertions, proposal, use=uses.gate())
    assert found == ("forbidden", "use_denied")


def test_the_real_gate_refuses_another_retention_policy(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    """The bindings name a registered policy that no decision names."""
    conn, uses = acceptance_scopes(), BoundUses(until=UNTIL)
    another = {"id": "keep-forever", "version": "1"}
    proposal = bound_change(conn, assertions, uses, retention_ref=another)
    found = refused(conn, assertions, proposal, use=uses.gate())
    assert found == ("forbidden", "use_denied")


def test_the_stored_owners_answer_from_what_was_accepted(
    accepted_copy: AcceptedCopy, accepted_world: CommitWorld
) -> None:
    """D-SEM04E-4: an accepted assertion by its record digest, at the snapshot."""
    conn = accepted_world.conn
    status = next(a for a in accepted_copy.change.assertions if a.identity == STATUS_ID)
    ref = {"kind": "AssertionVersion", "id": "fixture-assertion-1", "version": "1",
           "digest": status.envelope()["record_digest"]}  # fmt: skip

    def at(cut: int = 2, tenant: str = TENANT) -> Any:
        union = SimpleNamespace(base_snapshot=(("A", cut), ("B", cut)))
        return SimpleNamespace(tenant_id=tenant, union=union)

    def replaced(ref: Any, context: Any) -> Any:
        return StoredEvidence().replaced(conn, ref, {}, {}, context)

    old = status.envelope()["proposal"]
    assert replaced(ref, at()) == Replaced(old["subject"], old["predicate"], "A", True)
    assert replaced(ref | {"digest": "0" * 64}, at()) is None
    assert replaced(ref, at(1)) is None and replaced(ref, at(tenant="t2")) is None
    absent = {"kind": "C201.NativeObservationV2", "id": "none"}
    assert StoredEvidence().clock(conn, absent, at()) is None


def test_no_handle_is_registered_for_a_stranger(acceptance_world: CommitWorld) -> None:
    """D-DATA02C-5: the query runs. What resolves is shown without a database."""
    handles = StoredHandles(VersionRef("NativeReferences", "native-handles", "1", "a" * 64))
    refs = tuple(NativeRef(kind, "nobody") for kind in ("source_record", "entity"))
    found = handles.resolve(acceptance_world.conn, refs, scopes=("A",),
                            base_snapshot=(("A", 1),), tenant_id=TENANT)  # fmt: skip
    assert found == frozenset()
