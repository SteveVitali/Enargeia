"""A change reads exactly its owning and read scopes, each under its own lock, current control,
barrier and read policy: no other scope's cut is consumed, no other scope's frontier or high-water
mark is disclosed, every read binding is judged per read scope at that scope's epoch, and every
referenced artifact resolves only in those scopes (ADR-164 §§1, 2, 6)."""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any

import pytest

from engine.canonical_commits import (
    CommitRefusal,
    CurrentGates,
    HeadChange,
    ValidatedChange,
    accept_change,
    group_dependencies,
    read_group,
    stored_frontier,
)
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    FixtureUse,
    available_witness,
    decoded,
    gates,
    only_a,
    single_owner_proposal,
    trusted_handler,
    validators,
    with_vector,
)
from tests.support.execution import AvailableWitness

pytestmark = pytest.mark.pg

DERIVE = "correction-fixture-use-derive"


def accept(world: CommitWorld, body: dict[str, Any], **options: Any) -> Any:
    return accept_change(
        world.conn,
        decoded(body),
        tenant_id=TENANT,
        validators=options.get("validators") or validators(trusted_handler(shape=only_a)),
        gates=options.get("gates") or gates(),
        retention_ref=RETENTION,
    )


def refused(world: CommitWorld, body: dict[str, Any], **options: Any) -> CommitRefusal:
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(world, body, **options)
    assert world.written() == before
    return caught.value


def other_history(world: CommitWorld) -> None:
    """Scopes Y (high-water 4) and Z (Z:1 requires Y:4) the change neither owns nor reads, left at
    the installation default: control unavailable, barrier installed."""
    world.scope("Y", available=False)
    for sequence in (2, 3, 4):
        world.base_commit("Y", sequence)
    world.scope("Z", available=False)
    world.x("INSERT INTO engine_p2.commit_requirement VALUES ('Z', 1, 'Y', 4)")


# --- §1: the input vector names exactly the owning and read scopes --------------------------


@pytest.mark.parametrize(
    "cuts",
    [
        pytest.param([("A", 1), ("Z", 1)], id="a-cut-of-a-scope-not-read"),
        pytest.param([("A", 1), ("Y", 4), ("Z", 1)], id="a-coherent-closure-not-read"),
        pytest.param([("A", 1), ("Y", 5)], id="a-high-water-probe"),
    ],
)
def test_a_cut_of_a_scope_the_change_does_not_read_is_refused_before_any_lookup(
    commit_world: CommitWorld, cuts: list[tuple[str, int]]
) -> None:
    """Audit F1: without the exactness rule the first cut disclosed Y:4, the second was accepted
    with a barriered unavailable Z in its frontier and the third answered Y's high-water mark."""
    other_history(commit_world)
    body = with_vector(single_owner_proposal(commit_world, []), cuts)
    refusal = refused(commit_world, body)
    assert (refusal.code, refusal.cuts) == ("input_vector_scope", ())
    assert refusal.pointers == ("/effect/input_vector",)


def test_a_requirement_outside_the_read_scopes_is_withheld_from_the_diagnostics(
    commit_world: CommitWorld,
) -> None:
    """A read scope's cut that requires another scope's commit is inconsistent, but the refusal
    names neither that scope nor its sequence: only that another scope must be read."""
    other_history(commit_world)
    commit_world.x("INSERT INTO engine_p2.commit_requirement VALUES ('B', 1, 'Z', 1)")
    body = single_owner_proposal(commit_world, ["B"])
    refusal = refused(commit_world, body)
    assert refusal.code == "inconsistent_knowledge_vector"
    assert refusal.cuts == () and refusal.pointers == ("/effect/read_scope_ids",)
    assert "Z" not in str(refusal) and "Y" not in str(refusal)


def test_a_requirement_inside_the_read_scopes_is_named(commit_world: CommitWorld) -> None:
    commit_world.base_commit("B", 2)
    commit_world.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'B', 2)")
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]))
    assert (refusal.code, refusal.cuts, refusal.pointers) == (
        "inconsistent_knowledge_vector",
        (("B", 2),),
        (),
    )


def test_the_read_scopes_frontier_is_consumed_and_nothing_else(commit_world: CommitWorld) -> None:
    accept(commit_world, single_owner_proposal(commit_world, ["B"]))
    assert stored_frontier(commit_world.conn, ("A", 2)) == {"A": 2, "B": 1}


# --- §2: each read binding at its read scope's epoch, judged for that scope -----------------


def test_a_read_binding_at_no_read_scopes_epoch_is_stale(commit_world: CommitWorld) -> None:
    """Audit F2 / review MINOR-4: a read binding at epoch 999 against scopes at epoch 3."""
    body = single_owner_proposal(commit_world, ["A", "B"])
    for binding in body["attempt"]["read_policy_bindings"]:
        binding["current_policy_epoch_at_gate"] = 999
    refusal = refused(commit_world, body)
    assert (refusal.code, refusal.disposition) == ("policy_epoch_changed", "stale")


def test_a_stray_read_binding_beside_a_current_one_is_stale(commit_world: CommitWorld) -> None:
    """Every read binding stands for some read scope: a second binding at epoch 999 is refused
    even though the first one covers every read scope."""
    body = single_owner_proposal(commit_world, ["A", "B"])
    bindings = body["attempt"]["read_policy_bindings"]
    stray = copy.deepcopy(bindings[0])
    stray["current_policy_epoch_at_gate"] = 999
    bindings.append(stray)
    refusal = refused(commit_world, body)
    assert (refusal.code, refusal.detail) == (
        "policy_epoch_changed",
        "a read binding of no read scope",
    )


def test_a_read_scope_whose_policy_moved_is_stale(commit_world: CommitWorld) -> None:
    """B's policy epoch moved to 4: the one read binding (epoch 3) still stands for A, but B has
    no read binding at its current epoch."""
    commit_world.x("UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'")
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["A", "B"]))
    assert (refusal.code, refusal.detail) == ("policy_epoch_changed", "B")


def test_every_read_binding_is_judged_in_every_read_scope_it_stands_for(
    commit_world: CommitWorld,
) -> None:
    use = FixtureUse()
    accept(commit_world, single_owner_proposal(commit_world, ["A", "B"]), gates=gates(use))
    assert use.judged[-2:] == [(DERIVE, "A"), (DERIVE, "B")]
    assert all(scope is not None for _, scope in use.judged)


def test_a_read_binding_denied_in_one_read_scope_refuses_the_change(
    commit_world: CommitWorld,
) -> None:
    use = FixtureUse(denied_in={(DERIVE, "B")})
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), gates=gates(use))
    assert (refusal.code, refusal.detail) == ("use_denied", "B")


def test_a_read_binding_without_a_read_scope_is_refused(commit_world: CommitWorld) -> None:
    body = single_owner_proposal(commit_world, [])
    assert body["attempt"]["read_policy_bindings"]
    assert refused(commit_world, body).code == "read_binding_scope"


# --- current control of a read-only scope (review mutant R03) ------------------------------


class RefusingTenant(AvailableWitness):
    def available(self, tenant_id: str, now: datetime) -> bool:
        return False


def test_a_read_only_scope_whose_witness_refuses_the_tenant_is_unavailable(
    commit_world: CommitWorld,
) -> None:
    def witness(conn: object, scope_id: str) -> AvailableWitness:
        return RefusingTenant() if scope_id == "B" else available_witness(conn, scope_id)

    current = CurrentGates(witness, FixtureUse())
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]), gates=current)
    assert (refusal.code, refusal.detail) == ("control_unavailable", "B")


# --- heads of a read-only scope never move (review mutant R01) -----------------------------


def test_a_head_of_a_read_only_scope_never_moves(commit_world: CommitWorld) -> None:
    body = single_owner_proposal(commit_world, ["B"])
    body["effect"]["expected_heads"].append(
        {"scope_id": "B", "kind": "scope_manifest", "object_id": "B",
         "version": "native-registration-1", "revision": 1}
    )  # fmt: skip
    body = with_vector(body, [("A", 1), ("B", 1)])

    def move_b(change: Any, result: ValidatedChange) -> ValidatedChange:
        moved = HeadChange("B", "scope_manifest", "B", "moved")
        return ValidatedChange(only_a(change, result).allocations, (*result.head_changes, moved))

    refusal = refused(commit_world, body, validators=validators(trusted_handler(shape=move_b)))
    assert (refusal.code, refusal.detail) == ("head_not_expected", "B/scope_manifest/B")


# --- §6: references resolve only in the readable scopes ------------------------------------


@pytest.mark.parametrize(
    "kind",
    ["DependencyManifest", "ImpactManifest", "Validator"],
)
def test_a_reference_staged_in_a_scope_the_change_does_not_read_is_unresolved(
    commit_world: CommitWorld, kind: str
) -> None:
    """Audit F6: a lineage, impact or validator body in the barriered, unavailable scope Z."""
    other_history(commit_world)
    kinds = {
        r[0] for r in commit_world.conn.execute(
            "SELECT DISTINCT kind FROM engine_p2.artifact_version"
        ).fetchall()
    }  # fmt: skip
    assert kind in kinds, kinds
    commit_world.move_artifact(kind, "Z")
    refusal = refused(commit_world, single_owner_proposal(commit_world, ["B"]))
    assert refusal.code == "reference_unresolved"


def test_an_allocation_in_a_scope_the_change_does_not_read_is_unresolved(
    commit_world: CommitWorld,
) -> None:
    other_history(commit_world)
    body = single_owner_proposal(commit_world, ["B"])
    commit_world.x(
        "UPDATE engine_p2.artifact_version SET scope_id = 'Z' WHERE artifact_id = 'allocation-A'"
    )
    refusal = refused(commit_world, body)
    assert (refusal.code, refusal.detail) == ("reference_unresolved", "allocation_manifest_ref")


def test_dependencies_are_read_only_in_the_effects_own_scopes(commit_world: CommitWorld) -> None:
    """After acceptance, the lineage moved to another scope is no longer the group's lineage."""
    accept(commit_world, single_owner_proposal(commit_world, ["B"]))
    view = read_group(commit_world.conn, TENANT, "G-A")
    assert view is not None and group_dependencies(commit_world.conn, view)
    other_history(commit_world)
    commit_world.move_artifact("DependencyManifest", "Z")
    assert group_dependencies(commit_world.conn, view) is None


# --- ADR-165 §3: no unread scope reaches a member frontier through an owned prefix ------------


def test_a_prefix_requiring_a_scope_the_change_does_not_read_is_refused(
    commit_world: CommitWorld,
) -> None:
    """Re-review MINOR-A (probe Q1): A:1 (an earlier change that read Z) requires Z:1, and Z is
    neither owned nor read. The coherent empty prefix A:0 was accepted and the new member A:2 and
    the receipt named Z:1; now the change must read Z itself."""
    commit_world.scope("Z", available=False)
    commit_world.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'Z', 1)")
    body = single_owner_proposal(commit_world, [])
    body["attempt"]["read_policy_bindings"] = []
    refusal = refused(commit_world, with_vector(body, [("A", 0)]))
    assert (refusal.code, refusal.cuts, refusal.pointers) == (
        "inconsistent_knowledge_vector",
        (),
        ("/effect/read_scope_ids",),
    )
    assert "Z" not in str(refusal)


def test_a_prefix_requirement_in_a_declared_read_scope_is_kept(commit_world: CommitWorld) -> None:
    commit_world.scope("Z")
    commit_world.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'Z', 1)")
    accepted = accept(commit_world, single_owner_proposal(commit_world, ["Z"]))
    assert accepted.receipt["dependency_frontier"] == [
        {"scope_id": "A", "sequence": 2},
        {"scope_id": "Z", "sequence": 1},
    ]


# --- ADR-165 §6 (re-review NIT-2): a denied read scope never reveals its policy epoch ---------


@pytest.mark.parametrize(
    "reading",
    [
        pytest.param(["B"], id="a-binding-of-no-read-scope"),
        pytest.param(["A", "B"], id="a-read-scope-without-a-binding-at-its-epoch"),
    ],
)
def test_a_denied_read_scope_never_reveals_its_policy_epoch(
    commit_world: CommitWorld, reading: list[str]
) -> None:
    """B's epoch moved to 4 and the read binding (epoch 3) is denied in B: the answer is the
    denial, the same as at the right epoch, never ``policy_epoch_changed``."""
    commit_world.x("UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'")
    use = FixtureUse(denied_in={(DERIVE, "B")})
    refusal = refused(commit_world, single_owner_proposal(commit_world, reading), gates=gates(use))
    assert (refusal.code, refusal.detail) == ("use_denied", "B")
    permitted = refused(commit_world, single_owner_proposal(commit_world, reading))
    assert permitted.code == "policy_epoch_changed"  # a permitted reader learns the epoch moved
