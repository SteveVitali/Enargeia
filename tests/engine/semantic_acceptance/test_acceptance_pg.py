"""The one act on PostgreSQL (AC1, AC2): accepted, replayed, refused, lost and raced. Every
activation, subject, predicate and policy row is synthetic fixture state."""

from __future__ import annotations

import copy
import threading
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitOutcomeUnknown, CommitRefusal
from engine.canonical_content import NativeRef
from engine.codec import VersionRef
from engine.semantic_acceptance import (
    AssertionIdentity,
    StoredEvidence,
    StoredHandles,
    read_accepted,
    read_accepted_assertion,
)
from engine.semantic_eligibility import Replaced
from engine.use_policy import SourceHold
from tests.support.bound_uses import ACTS, JUDGED, BoundUses
from tests.support.canonical_commits import TENANT, CommitWorld, FixtureUse
from tests.support.semantic_acceptance import (
    IDENTITIES,
    RELATION_ID,
    STATUS_ID,
    UNTIL,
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
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = acceptance_scopes()
    proposal = staged(conn, assertions)
    done = commit(conn, assertions, proposal)
    assert done.acceptance.members == (("A", 2), ("B", 2)) and not done.acceptance.replayed
    by_id = {a.identity: a for a in done.assertions}
    assert set(by_id) == {STATUS_ID, RELATION_ID}
    status, relation = by_id[STATUS_ID].envelope(), by_id[RELATION_ID].envelope()
    assert status["knowledge_commit"] == {"scope_id": "A", "sequence": 2}
    assert relation["knowledge_commit"] == {"scope_id": "B", "sequence": 2}
    assert status["proposal"]["knowledge_commit"] is None
    assert status["acceptance_group_id"] == done.acceptance.group_id == "G2"
    assert status["retention_ref"]["id"] == "scenario-retention"
    reader = acceptance_scopes()
    assert read_accepted(reader, TENANT, "G2") == done.assertions
    assert read_accepted_assertion(reader, TENANT, STATUS_ID) == by_id[STATUS_ID]
    stored = CommitWorld(reader)
    row = stored.value(
        "SELECT value_state, projection_status, valid_extent_id IS NOT NULL,"
        " projection_receipt_ref, lineage_ref, support_state, temporal_role,"
        " unknown_reason FROM engine_p2.assertion_index WHERE assertion_id = 'fixture-assertion-1'"
    )
    assert row == ("present", "native_only", True, done.acceptance.receipt_ref.id, "lineage-AB",
                   "supported", "source_effective",
                   "literal only; no canonical meaning asserted")  # fmt: skip


def test_an_accepted_assertion_of_another_tenant_is_absent(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = acceptance_scopes()
    commit(conn, assertions, staged(conn, assertions))
    assert read_accepted(conn, "t2", "G2") is None is read_accepted(conn, TENANT, "G-none")
    assert read_accepted_assertion(conn, "t2", STATUS_ID) is None
    assert read_accepted_assertion(conn, TENANT, AssertionIdentity("none", "1")) is None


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
    expected = ("conflict", "accepted_rows_differ")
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


def other_effect(body: Any) -> None:
    body["effect"].update(group_id="G3", effect_key="accept-other")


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

    def later(body: Any) -> None:
        other_effect(body)
        for cut in body["effect"]["input_vector"]:
            cut["sequence"] = 2
        for head in body["effect"]["expected_heads"]:
            head["version"], head["revision"] = heads[head["scope_id"]]

    proposal = staged(conn, assertions, edit=later, name="later-content", base=2)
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


def fence(body: Any) -> None:
    body["attempt"]["participants"][0]["fence"] = 9


def head(body: Any) -> None:
    body["effect"]["expected_heads"][0]["revision"] = 7


def epoch(body: Any) -> None:
    for participant in body["attempt"]["participants"]:
        for binding in participant["current_policy_bindings"]:
            binding["current_policy_epoch_at_gate"] = 2


def no_activation(body: Any) -> None:
    body["effect"]["activation_refs"] = []


def retention(body: Any) -> None:
    for participant in body["attempt"]["participants"]:
        for binding in participant["current_policy_bindings"]:
            binding["retention_ref"]["version"] = "2"


def two_retentions(body: Any) -> None:
    for binding in body["attempt"]["participants"][1]["current_policy_bindings"]:
        binding["retention_ref"]["id"] = "another-retention"


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        (fence, ("stale", "stale_fence")),
        (head, ("stale", "stale_head")),
        (epoch, ("stale", "policy_epoch_changed")),
        (no_activation, ("invalid", "activation_missing")),
        (retention, ("unavailable", "retention_unregistered")),
        (two_retentions, ("invalid", "retention_not_one")),
    ],
)
def test_a_stale_or_incomplete_request_is_refused(
    acceptance_scopes: Connect, assertions: AssertionWorld, edit: Any, expected: Any
) -> None:
    conn = acceptance_scopes()
    assert refused(conn, assertions, staged(conn, assertions, edit=edit)) == expected


def supersede(effects: list[Any]) -> None:
    named = {"kind": "AssertionVersion", "id": "earlier", "version": "1", "digest": "a" * 64}
    effects[0].update(operation="supersede", cause="correction", replaces=[named])


def test_a_replacement_waits_for_the_owner_of_closures(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    conn = acceptance_scopes()
    proposal = staged(conn, assertions, contents=supersede)
    assert refused(conn, assertions, proposal) == ("unavailable", "closure_unowned")


@pytest.mark.parametrize(
    ("use", "expected"),
    [
        (FixtureUse(denied={"correction-fixture-use-store"}), ("forbidden", "use_denied")),
        (FixtureUse(unknown={"correction-fixture-use-derive"}),
         ("unavailable", "current_use_unknown")),
    ],
)  # fmt: skip
def test_a_denied_or_unknown_use_accepts_nothing(
    acceptance_scopes: Connect, assertions: AssertionWorld, use: FixtureUse, expected: Any
) -> None:
    conn = acceptance_scopes()
    assert refused(conn, assertions, staged(conn, assertions), use=use) == expected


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
    acceptance_scopes: Connect, assertions: AssertionWorld, identities: Any, code: str
) -> None:
    conn = acceptance_scopes()
    found = refused(conn, assertions, staged(conn, assertions), identities=identities)
    assert found == ("invalid", code)


@pytest.mark.parametrize("withdrawn", [False, True])
def test_the_real_gate_decides_inside_the_transaction(
    acceptance_scopes: Connect, assertions: AssertionWorld, withdrawn: bool
) -> None:
    """D-DATA02A-2: the bound derive and store uses, evaluated again by the one policy evaluator
    while the change holds its rows. A hold installed after the permit writes nothing."""
    conn, uses = acceptance_scopes(), BoundUses(until=UNTIL)
    bound = {act: uses.record(act) for act in ACTS}
    at_epoch(CommitWorld(conn), assertions, bound["store"]["current_policy_epoch_at_gate"])

    def rebind(body: Any) -> None:
        for participant in body["attempt"]["participants"]:
            participant["current_policy_bindings"] = [
                copy.deepcopy(bound[b["gate_act"]]) for b in participant["current_policy_bindings"]
            ]

    proposal = staged(conn, assertions, edit=rebind)
    if withdrawn:
        resources = frozenset(uses.request("store").scope.resource_versions)
        hold = SourceHold("hold-1", resources, frozenset(), "synthetic", False, "collector", JUDGED)
        uses.registry.install_hold(hold, now=JUDGED)
        found = refused(conn, assertions, proposal, use=uses.gate())
        assert found == ("forbidden", "use_denied")
    else:
        done = commit(conn, assertions, proposal, use=uses.gate())
        assert len(done.assertions) == 2


def test_the_stored_owners_answer_from_what_was_accepted(
    acceptance_scopes: Connect, assertions: AssertionWorld
) -> None:
    """D-SEM04E-4, D-DATA02C-5: an accepted assertion by its record digest, at the snapshot."""
    conn = acceptance_scopes()
    done = commit(conn, assertions, staged(conn, assertions))
    status = next(a for a in done.assertions if a.identity == STATUS_ID)
    ref = {"kind": "AssertionVersion", "id": "fixture-assertion-1", "version": "1",
           "digest": status.envelope()["record_digest"]}  # fmt: skip

    def replaced(ref: Any, cut: int = 2, tenant: str = TENANT) -> Any:
        union = SimpleNamespace(base_snapshot=(("A", cut), ("B", cut)))
        context: Any = SimpleNamespace(tenant_id=tenant, union=union)
        return StoredEvidence().replaced(conn, ref, {}, {}, context)

    old = status.envelope()["proposal"]
    assert replaced(ref) == Replaced(old["subject"], old["predicate"], "A", True)
    assert replaced(ref | {"digest": "0" * 64}) is None
    assert replaced(ref, cut=1) is None and replaced(ref, tenant="t2") is None
    assert StoredEvidence().clock(conn, {"kind": "C201.NativeObservationV2", "id": "none"},
                                  SimpleNamespace(tenant_id=TENANT)) is None  # type: ignore[arg-type]  # fmt: skip


def test_only_a_source_record_resolves_and_only_a_verified_one(
    acceptance_scopes: Connect,
) -> None:
    handles = StoredHandles(VersionRef("native-handles", "1", "a" * 64))
    refs = tuple(NativeRef(kind, "nobody") for kind in ("source_record", "entity"))
    found = handles.resolve(acceptance_scopes(), refs, scopes=("A",), base_snapshot=(("A", 1),),
                            tenant_id=TENANT)  # fmt: skip
    assert found == frozenset()
