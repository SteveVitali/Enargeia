"""Every TX-A guard refuses with nothing written: current control and use, tenant scope, exact
references, the input vector and the validator's allocation (D201 x-semantic-rules/10, /30)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import (
    Allocation,
    CommitRefusal,
    CurrentGates,
    HeadChange,
    ValidatedChange,
    accept_change,
)
from engine.control import CONTROL_UNAVAILABLE
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    FixtureUse,
    accepted_proposal,
    available_witness,
    decoded,
    gates,
    only_a,
    refingerprint,
    single_owner_proposal,
    trusted_handler,
    validators,
    with_vector,
)

pytestmark = pytest.mark.pg


def refused(
    world: CommitWorld, body: dict[str, Any] | None = None, **options: Any
) -> CommitRefusal:
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            world.conn,
            decoded(body or accepted_proposal()),
            tenant_id=options.get("tenant_id", TENANT),
            validators=options.get("validators") or validators(),
            gates=options.get("gates") or gates(),
            retention_ref=RETENTION,
        )
    assert world.written() == before
    return caught.value


def test_the_shipped_witness_refuses_every_change(commit_world: CommitWorld) -> None:
    unavailable = CurrentGates(lambda conn, scope: CONTROL_UNAVAILABLE, FixtureUse())
    assert refused(commit_world, gates=unavailable).code == "control_unavailable"


def test_without_a_current_use_gate_every_change_is_refused(commit_world: CommitWorld) -> None:
    refusal = refused(commit_world, gates=CurrentGates(available_witness, None))
    assert (refusal.code, refusal.disposition) == ("current_use_unavailable", "unavailable")


def test_an_unknown_use_judgement_is_unknown_never_a_permit(commit_world: CommitWorld) -> None:
    use = FixtureUse(unknown={"correction-fixture-use-derive"})
    assert refused(commit_world, gates=gates(use)).code == "current_use_unknown"


def test_a_participant_without_a_required_act_binding_is_refused(commit_world: CommitWorld) -> None:
    body = accepted_proposal()
    body["attempt"]["participants"][1]["current_policy_bindings"].pop()  # B loses its store act
    assert refused(commit_world, body).code == "use_binding_missing"


def test_read_scopes_need_a_read_binding(commit_world: CommitWorld) -> None:
    body = accepted_proposal()
    body["attempt"]["read_policy_bindings"] = []
    assert refused(commit_world, body).code == "read_binding_missing"


def test_another_tenants_root_is_absent(commit_world: CommitWorld) -> None:
    commit_world.x("INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
    refusal = refused(commit_world, tenant_id="t2")
    assert (refusal.code, refusal.disposition) == ("budget_root_absent", "absent")


def test_a_participant_job_of_another_scope_is_absent(commit_world: CommitWorld) -> None:
    """A borrowed A job for B: a real child of the root in scope A is not a job of scope B."""
    commit_world.child("job-A2")
    body = accepted_proposal()
    body["attempt"]["participants"][1].update(job_id="job-A2")
    assert refused(commit_world, body).code == "participant_job_missing"


def test_a_participant_naming_another_cancellation_scope_is_refused(
    commit_world: CommitWorld,
) -> None:
    body = accepted_proposal()
    body["attempt"]["participants"][1]["cancellation_scope_id"] = "cancel-A"
    assert refused(commit_world, body).code == "participant_cancellation"


def test_a_participant_naming_another_generation_is_stale(commit_world: CommitWorld) -> None:
    body = accepted_proposal()
    body["attempt"]["participants"][0]["cancellation_generation"] = 2
    assert refused(commit_world, body).code == "cancellation_changed"


def test_the_d201_schema_revision_must_be_registered(commit_world: CommitWorld) -> None:
    commit_world.x(
        "UPDATE engine_p2.schema_revision SET schema_digest = %s WHERE schema_uri LIKE %s",
        "d" * 64,
        "%D201%",
    )
    assert refused(commit_world).code == "schema_revision_unregistered"


def test_a_reference_whose_digest_differs_is_unresolved(commit_world: CommitWorld) -> None:
    body = accepted_proposal()
    body["effect"]["impact_manifest"]["digest"] = "e" * 64
    refusal = refused(commit_world, refingerprint(body))
    assert (refusal.code, refusal.detail) == ("reference_unresolved", "impact_manifest")


def test_the_content_manifest_must_be_placed_in_an_owning_scope(commit_world: CommitWorld) -> None:
    """In a read-only scope C (locked, current, read under its own policy) the manifest resolves
    but is in no owning scope."""
    commit_world.scope("C")
    commit_world.move_artifact("ContentManifest", "C")
    body = with_vector(single_owner_proposal(commit_world, ["C"]), [("A", 1), ("C", 1)])
    vs = validators(trusted_handler(shape=only_a))
    assert refused(commit_world, body, validators=vs).code == "manifest_scope"


def test_a_manifest_in_a_scope_the_change_does_not_read_is_unresolved(
    commit_world: CommitWorld,
) -> None:
    """A scope the change neither owns nor reads is never searched: its artifact is answered as
    unresolved, not as existing elsewhere (ADR-164 §6)."""
    commit_world.scope("C")
    commit_world.move_artifact("ContentManifest", "C")
    refusal = refused(commit_world)
    assert (refusal.code, refusal.detail) == ("reference_unresolved", "proposed_content_manifest")


def test_an_inconsistent_input_vector_names_its_missing_requirement(
    commit_world: CommitWorld,
) -> None:
    """A:1 now requires B:2 (a retained frontier saying so): the input vector {A:1, B:1} is
    rejected before any output is computed."""
    commit_world.base_commit("B", 2)
    commit_world.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'B', 2)")
    refusal = refused(commit_world)
    assert (refusal.code, refusal.cuts) == ("inconsistent_knowledge_vector", (("B", 2),))


def test_an_input_cut_without_a_retained_frontier_is_unavailable(commit_world: CommitWorld) -> None:
    commit_world.x("DELETE FROM engine_p2.commit_requirement WHERE scope_id = 'B'")
    refusal = refused(commit_world)
    assert (refusal.code, refusal.cuts) == ("knowledge_vector_unavailable", (("B", 1),))


def shaped(change: Any) -> Any:
    return validators(trusted_handler(shape=change))


STATUS = '["assertion_effects","expected-status"]'
RELATION = '["assertion_effects","expected-scoped-relation"]'


@pytest.mark.parametrize(
    ("allocations", "code"),
    [
        pytest.param((), "allocation_incomplete", id="nothing-allocated"),
        pytest.param(((STATUS, "A"), (RELATION, "B")), "allocation_order", id="byte-order"),
        pytest.param(((RELATION, "B"), (RELATION, "B")), "allocation_order", id="repeated-key"),
        pytest.param(((RELATION, "A"), (STATUS, "A")), "allocation_owner", id="b-unallocated"),
        pytest.param(((RELATION, "C"), (STATUS, "A")), "allocation_owner", id="hidden-scope"),
        pytest.param((('["assertion_effects", "x"]', "B"),), "allocation_key", id="not-canonical"),
        pytest.param((("not json", "B"),), "allocation_key", id="not-json"),
        pytest.param(((RELATION, "B"), ('["x","y"]', "A")), "allocation_manifest", id="not-stored"),
    ],
)  # fmt: skip
def test_the_validators_allocation_is_checked_by_the_transaction(
    commit_world: CommitWorld, allocations: tuple[tuple[str, str], ...], code: str
) -> None:
    """D202 x_required_semantic_checks/22-23: exactly one owning scope per encoded key, unique,
    in key-byte order, owning scopes equal the allocation domains, equal to the stored inline
    allocation manifest."""
    rows = tuple(Allocation(key, owner) for key, owner in allocations)
    vs = shaped(lambda change, result: ValidatedChange(rows, result.head_changes))
    assert refused(commit_world, validators=vs).code == code


@pytest.mark.parametrize(
    "heads",
    [
        pytest.param((HeadChange("A", "scope_manifest", "other", "v"),), id="unexpected-object"),
        pytest.param(
            (
                HeadChange("A", "scope_manifest", "A", "v"),
                HeadChange("A", "scope_manifest", "A", "w"),
            ),
            id="moved-twice",
        ),
    ],
)
def test_every_head_change_is_expected_once(
    commit_world: CommitWorld, heads: tuple[Any, ...]
) -> None:
    vs = shaped(lambda change, result: ValidatedChange(result.allocations, heads))
    assert refused(commit_world, validators=vs).code in ("head_not_expected", "head_change")


def test_a_validator_returning_another_shape_is_unavailable(commit_world: CommitWorld) -> None:
    vs = shaped(lambda change, result: {"allocations": result.allocations})
    assert refused(commit_world, validators=vs).code == "validator_result"


def test_the_transaction_must_be_the_callers(commit_world: CommitWorld) -> None:
    commit_world.conn.rollback()
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            commit_world.conn, decoded(accepted_proposal()), tenant_id=TENANT,
            validators=validators(), gates=gates(), retention_ref=RETENTION,
        )  # fmt: skip
    assert caught.value.code == "transaction_required"
