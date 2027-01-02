"""The C201-UI13 routes are the capability bindings, fail closed, and run every operation through
the one shared command protocol with the owner's own guards (AC-UI, direct HTTP leg).

Shipped runtime: every route is a typed 503. Connected (fixture provider, in-process intake, the
real kernel bridge and batch store over a committed throwaway PostgreSQL installation): an empty
first use; a coverage assessment read with its proposal action and history; a proposal admitted
as a ``ready`` kernel job, decided by the scheduler's handler, then the acceptance decision and
the native batch read; a missing required partition decided ``reject``; a wrong or missing
sidecar (400/422), another act (422), a stale epoch (412), a batch no longer staged (409),
another tenant's records (404), denied (403), unknown authority (503), a lost answer (outcome
unknown, looked up, never replayed as new) and the rebaseline proposal's immutable read.
ADR-170.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.acquisition import SCHEMA_OF as ACQUISITION_SCHEMA_OF
from engine.native_acceptance.documents import content_digest
from engine.native_contracts import STREAM_KIND, STREAM_SCHEMA
from engine.workbench.commands import command_fingerprint, read_body
from engine.workbench.native_acceptance import COMMANDS, READS
from engine.workbench.routes import BINDINGS, NATIVE_ACCEPTANCE_ROUTES
from tests.engine.workbench.native_acceptance.support import (
    BATCHES,
    COVERAGE,
    DECISIONS,
    AcceptanceRouteWorld,
    command_target,
    context_body,
)
from tests.support.acquisition import ok, page
from tests.support.native_acceptance import permits, rows_page
from tests.support.release_holds import FixtureHolds
from tests.support.use_policy import FP_R2, R2, resource_json

pytestmark = pytest.mark.pg


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _coverage_id(staged: Any) -> str:
    return str(staged.coverage["envelope"]["id"])


def test_the_routes_are_the_capability_bindings() -> None:
    """Exactly the nine C201-UI13 operations, at their E201 routes and methods."""
    assert {op for _, _, op in NATIVE_ACCEPTANCE_ROUTES} == {*READS, *COMMANDS}
    assert len(NATIVE_ACCEPTANCE_ROUTES) == 9
    for path, method, operation_id in NATIVE_ACCEPTANCE_ROUTES:
        assert BINDINGS[path, method].operations == (operation_id,)


def test_the_shipped_runtime_refuses_every_route(acceptance_routes: AcceptanceRouteWorld) -> None:
    world = acceptance_routes
    world.mount.command_provider = None
    world.mount.native_acceptance = None
    session, signed = world.sessions["author"]
    seen = {}
    for path, method, operation_id in NATIVE_ACCEPTANCE_ROUTES:
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            response = session.post(concrete, {"context": context_body(signed.tenant_id),
                                               "input": {}}, HTTP_IDEMPOTENCY_KEY="k",
                                    HTTP_IF_MATCH="m")  # fmt: skip
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_a_first_use_lists_nothing_and_unknown_authority_is_a_typed_503(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    world = acceptance_routes
    assert world.json(COVERAGE)["items"] == []
    assert world.json(DECISIONS)["items"] == []
    world.provider.unknown = True
    assert world.get(COVERAGE).status_code == 503
    world.provider.unknown = False
    world.mount.native_acceptance = None
    response = world.get(COVERAGE)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def test_a_proposal_is_decided_by_its_job_and_the_batch_reads_back(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """Coverage reads with its proposal action; the proposal is a ``ready`` kernel job (never a
    success from queue acceptance); the scheduler's handler decides it; the decision, the
    coverage history and the native batch then read back with their exact documents."""
    world = acceptance_routes
    staged = world.staged()
    coverage = world.json(f"{COVERAGE}/{_coverage_id(staged)}")
    assert coverage["document"] == staged.coverage
    (action,) = coverage["state"]["actions"]
    assert (action["operation_id"], action["state"]) == ("c201_ui13_7", "available")
    assert action["prerequisite_refs"] == [staged.extraction_ref()]
    links = {link["rel"]: link["resource_id"] for link in coverage["state"]["links"]}
    assert links["staged_batch"] == staged.batch_id
    response, _, _, _ = world.command("c201_ui13_7", world.request_body(staged))
    assert response.status_code == 202, response.content
    receipt = _body(response)
    assert receipt["state"] == "waiting" and receipt["job_id"]
    assert world.get(f"{BATCHES}/{staged.batch_id}").status_code == 404
    outcome = world.decide(receipt["job_id"])
    assert outcome.effect_state == "committed"
    decision = world.json(f"{DECISIONS}/{staged.decision_id}")
    assert decision["document"]["decision"] == "accept_comparable"
    assert decision["state"]["lifecycle"] == "accept_comparable"
    batch = world.json(f"{BATCHES}/{staged.batch_id}")
    assert batch["document"]["completeness"] == "complete_in_frame"
    assert [o["id"] for o in batch["document"]["observations"]] == [
        o["id"] for o in staged.observations
    ]
    assert batch["document"]["store_binding"]["policy_binding"]["gate_act"] == "store"
    history = world.json(f"{COVERAGE}/{_coverage_id(staged)}/history")["items"]
    assert [e["action"] for e in history] == ["assessed", "decided:accept_comparable"]
    assert world.json(f"{DECISIONS}/{staged.decision_id}/history")["items"][0]["action"] == (
        "decided:accept_comparable"
    )
    listed = world.json(DECISIONS)["items"]
    assert [d["id"] for d in listed] == [staged.decision_id]
    again = world.json(f"{COVERAGE}/{_coverage_id(staged)}")
    assert again["state"]["actions"][0]["state"] == "blocked"
    path = f"{BATCHES}/{staged.batch_id}"
    batch_node = ("C201.NativeAcceptedBatchV2", staged.batch_id, "")
    observed = ("C201.NativeObservationV2", staged.observations[-1]["id"], "")
    for named in (batch_node, observed):  # an open repair names it, or one of its observations
        world.owner.holds = FixtureHolds(
            lambda node: False, lambda node, scope, named=named: node == named
        )
        assert world.get(path).status_code == 404
    world.owner.holds = None
    assert world.get(path).status_code == 503


def test_a_missing_required_partition_is_decided_reject_over_http(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """AC1 through the routes: the run's required partition is partial, the decision is
    ``reject`` with comparison blocked, and no native batch exists."""
    world = acceptance_routes
    exchange = world.world.acquisition.exchange
    exchange.script["/api/permits?offset=2"] = [ok(page(0, more=True, start=2))]
    run = world.world.run(ok(rows_page(permits(1, 2), more=True)))
    staged = world.world.stage(run)
    assert (
        world.json(f"{COVERAGE}/{_coverage_id(staged)}")["document"]["comparison"]["status"]
        == "blocked"
    )
    response, _, _, _ = world.command("c201_ui13_7", world.request_body(staged))
    world.decide(_body(response)["job_id"])
    decision = world.json(f"{DECISIONS}/{staged.decision_id}")["document"]
    assert (decision["decision"], decision["accepted_batch_id"]) == ("reject", None)
    assert world.get(f"{BATCHES}/{staged.batch_id}").status_code == 404


def _without_sidecar(world: AcceptanceRouteWorld, staged: Any) -> dict[str, Any]:
    body = world.request_body(staged)
    del body["acceptance_policy_binding"]
    return body


def _extract_as_store(world: AcceptanceRouteWorld, staged: Any) -> dict[str, Any]:
    binding = world.world.binding(staged, evaluation_id=world.world.extract_review)
    return world.request_body(staged, acceptance_policy_binding=binding)


def _other_batch(world: AcceptanceRouteWorld, staged: Any) -> dict[str, Any]:
    body = world.request_body(staged)
    body["batch_ref"]["id"] = "native-batch-unknown"
    return body


def _wrong_head_kind(world: AcceptanceRouteWorld, staged: Any) -> dict[str, Any]:
    head = {"schema_uri": "urn:x", "kind": "RunPlan", "id": "r"}
    return world.request_body(staged, expected_native_head_ref=head)


def _store_of_another_resource(world: AcceptanceRouteWorld, staged: Any) -> dict[str, Any]:
    other = world.world.use_review((R2,), (FP_R2,), act="store")
    binding = world.world.binding(staged, evaluation_id=other)
    return world.request_body(staged, acceptance_policy_binding=binding)


@pytest.mark.parametrize(
    ("make", "status", "code"),
    [
        pytest.param(_without_sidecar, 400, "invalid_request", id="sidecar-missing"),
        pytest.param(
            _store_of_another_resource, 422, "invalid_semantics", id="store-of-another-resource"
        ),
        pytest.param(_extract_as_store, 422, "invalid_semantics", id="extract-as-store"),
        pytest.param(_other_batch, 404, "absent", id="unknown-batch"),
        pytest.param(_wrong_head_kind, 422, "invalid_semantics", id="head-not-a-batch"),
    ],
)
def test_a_wrong_proposal_is_refused_before_any_job_is_admitted(
    acceptance_routes: AcceptanceRouteWorld, make: Any, status: int, code: str
) -> None:
    """AC2 through the routes: a missing sidecar, another act's evaluation, an unknown batch or
    an expected head that is not a native batch is refused with its typed status, and no
    proposal or job is recorded."""
    world = acceptance_routes
    staged = world.staged()
    response, _, _, _ = world.command("c201_ui13_7", make(world, staged))
    assert (response.status_code, _body(response)["code"]) == (status, code)
    assert world.world.intake.proposals_of("synthetic", staged.batch_id) == ()


def test_a_stale_epoch_and_a_batch_no_longer_staged_are_refused(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """A second proposal of a proposed batch is 409; a sidecar captured before the policy epoch
    moved is 412 (its store evaluation is then stale for good: a new review is needed)."""
    world = acceptance_routes
    fresh = world.staged()
    first, _, _, _ = world.command("c201_ui13_7", world.request_body(fresh))
    assert first.status_code == 202
    second, _, _, _ = world.command("c201_ui13_7", world.request_body(fresh))
    assert (second.status_code, _body(second)["code"]) == (409, "conflict")
    staged = world.staged()
    body = world.request_body(staged)
    world.world.acquisition.contracts.desk.policy.record_resource(
        resource_json("R-later"), actor="agent", now=world.world.tick()
    )
    response, _, _, _ = world.command("c201_ui13_7", body)
    assert (response.status_code, _body(response)["code"]) == (412, "stale_version")


def test_denied_and_other_tenant_reads(acceptance_routes: AcceptanceRouteWorld) -> None:
    """Another tenant's coverage, decision and batch are absent (404) with the body of an unknown
    identifier; without the read permission the read is 403."""
    world = acceptance_routes
    staged = world.staged()
    response, _, _, _ = world.command("c201_ui13_7", world.request_body(staged))
    world.decide(_body(response)["job_id"])
    for path in (
        f"{COVERAGE}/{_coverage_id(staged)}",
        f"{DECISIONS}/{staged.decision_id}",
        f"{BATCHES}/{staged.batch_id}",
    ):
        other = world.get(path, "other")
        assert (other.status_code, _body(other)["code"]) == (404, "absent")
    assert world.json(COVERAGE, "other")["items"] == []
    world.provider.removed = frozenset({"engine.catalog.read"})
    assert world.get(f"{COVERAGE}/{_coverage_id(staged)}").status_code == 403


def test_a_lost_answer_is_outcome_unknown_and_never_replayed_as_new(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """The proposal is recorded and its answer lost: the command is outcome unknown, a lookup
    says unknown, the same key stays unknown, and exactly one proposal exists."""
    world = acceptance_routes
    staged = world.staged()
    world.world.intake.lose_next = True  # type: ignore[attr-defined]
    response, if_match, key, sent = world.command("c201_ui13_7", world.request_body(staged))
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprint = command_fingerprint(
        principal_id=signed.principal_id, tenant_id=signed.tenant_id, realm="synthetic",
        method="POST", operation_id="c201_ui13_7", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    target = command_target(signed.tenant_id, "c201_ui13_7")
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprint}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post("/v1/engine/acceptance-proposals", sent, HTTP_IDEMPOTENCY_KEY=key,
                         HTTP_IF_MATCH=if_match)  # fmt: skip
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.world.intake.proposals_of("synthetic", staged.batch_id)) == 1


def test_a_rebaseline_proposal_is_recorded_and_read_immutably(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """A ``RebaselineDraft`` of the exact current stream version and a recorded checkpoint is
    an immutable authored version read through the authoring route; a stale stream version is
    412 and a malformed draft 400 with its pointers."""
    world = acceptance_routes
    run = world.world.staged_run(permits(1))
    stream = world.world.acquisition.stream_ref()
    checkpoint = run.checkpoints[-1]

    body = {
        "name": "rebaseline permits", "version": "1", "expected_previous": None,
        "stream_ref": {"schema_uri": STREAM_SCHEMA, "kind": STREAM_KIND, **stream},
        "previous_checkpoint_ref": {"schema_uri": ACQUISITION_SCHEMA_OF["Checkpoint"],
                                    "kind": "Checkpoint", "id": checkpoint["envelope"]["id"],
                                    "version": "1",
                                    "digest": content_digest(dict(checkpoint))},
        "new_frame": {
            "id": "frame-new", "kind": "full_snapshot",
            "selection_ref": {"kind": "RunPlan", "id": run.run_id, "version": "1",
                              "digest": {"algorithm": "sha256", "hex": run.digest,
                                         "subject": "manifest"}},
            "required_partition_ids": [], "optional_partition_ids": [], "expected_count": None,
            "count_basis_refs": [], "source_snapshot_token_ref": None,
            "observation_start": None, "observation_end": None,
        },
        "reason": "the publisher migrated the dataset", "reconciliation_keys": ["PERMIT_NUM"],
        "expected_missingness": "unknown", "source_change_evidence": [], "max_partitions": 4,
        "max_bytes": 100000,
    }  # fmt: skip
    response, _, _, _ = world.command("c201_ui13_8", body)
    assert response.status_code == 202, response.content
    (result,) = _body(response)["result_refs"]
    assert result["kind"] == "RebaselineDraft"
    read = world.json(f"/v1/engine/authoring-artifacts/{result['id']}")
    assert read["document"]["kind"] == "RebaselineDraft"
    assert read["document"]["body"] == body
    assert read["document"]["previous_ref"] is None
    stale = body | {"stream_ref": body["stream_ref"] | {"version": "0"}}
    response, _, _, _ = world.command("c201_ui13_8", stale)
    assert response.status_code == 412
    response, _, _, _ = world.command("c201_ui13_8", body | {"max_bytes": 0})
    assert response.status_code == 400
    assert {"pointer": "/input/max_bytes", "code": "minimum"} in _body(response)["field_errors"]


def test_a_conflicting_frame_is_accepted_partial_and_reads_back_partial(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """A key seen with different content is accepted as positive observations only: the native
    batch reads ``partial`` (positive observations only), never complete in its frame."""
    world = acceptance_routes
    staged = world.world.stage(world.world.staged_run([*permits(8), *permits(8, status="X")]))
    coverage = world.json(f"{COVERAGE}/{_coverage_id(staged)}")
    assert "decision:accept_observation" in coverage["state"]["omissions"]
    assert "blocked:comparable_frame" in coverage["state"]["omissions"]
    response, _, _, _ = world.command("c201_ui13_7", world.request_body(staged))
    world.decide(_body(response)["job_id"])
    batch = world.json(f"{BATCHES}/{staged.batch_id}")
    assert batch["document"]["completeness"] == "partial"
    assert batch["state"]["availability"] == "partial"
    assert batch["state"]["omissions"] == ["positive_observation_only"]
    assert [o["key_status"] for o in batch["document"]["observations"]] == ["conflicting"] * 2


def test_a_changed_head_refuses_the_decision_and_the_intake_is_proposable_again(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """A proposal that expected no comparable head after one was accepted is refused by its job
    (stale head, nothing written); the coverage offers the proposal again, and a proposal naming
    the current head is accepted with it as its prior head."""
    world = acceptance_routes
    first = world.staged()
    response, _, _, _ = world.command("c201_ui13_7", world.request_body(first))
    world.decide(_body(response)["job_id"])
    second = world.staged()
    response, _, _, _ = world.command("c201_ui13_7", world.request_body(second))
    outcome = world.decide(_body(response)["job_id"])
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "stale_head")
    assert world.get(f"{DECISIONS}/{second.decision_id}").status_code == 404
    again = world.json(f"{COVERAGE}/{_coverage_id(second)}")
    assert again["state"]["actions"][0]["state"] == "available"
    head = {"schema_uri": "urn:enargeia:phase2:c201:candidate:1#/$defs/NativeAcceptedBatchV2",
            "kind": "NativeAcceptedBatchV2", "id": first.batch_id}  # fmt: skip
    response, _, _, _ = world.command(
        "c201_ui13_7", world.request_body(second, expected_native_head_ref=head)
    )
    world.decide(_body(response)["job_id"])
    batch = world.json(f"{BATCHES}/{second.batch_id}")
    assert batch["document"]["batch"]["prior_head"] == first.batch_id


def test_a_receipt_of_another_digest_is_refused_before_any_job(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """The extraction receipt must be the staged parse manifest exactly: another digest is 422."""
    world = acceptance_routes
    staged = world.staged()
    receipt = staged.extraction_ref() | {"digest": "0" * 64}
    response, _, _, _ = world.command(
        "c201_ui13_7", world.request_body(staged, extraction_receipt_refs=[receipt])
    )
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    assert world.world.intake.proposals_of("synthetic", staged.batch_id) == ()


def test_a_grant_without_a_tenant_is_refused_by_the_owner(
    acceptance_routes: AcceptanceRouteWorld,
) -> None:
    """A grant naming no tenant would act platform-wide: the owner refuses its reads and both
    commands 403 ``platform_scope_required`` before anything is looked up (D-OPS03-10; review
    MINOR-4, mutant A16)."""
    from types import SimpleNamespace

    from engine.workbench.commands import CommandRefusal
    from engine.workbench.native_acceptance import NATIVE_ACCEPTANCE_PURPOSE
    from tests.engine.workbench.support import T0
    from tests.support.native_acceptance import acceptance_grant

    world = acceptance_routes
    staged = world.staged()
    grant = acceptance_grant("principal", None, "scope", T0, NATIVE_ACCEPTANCE_PURPOSE)
    for operation in ("c201_ui13_1", "e201_native_intake_inspect"):
        with pytest.raises(CommandRefusal) as caught:
            world.owner.read(operation, grant, staged.batch_id, {}, T0)
        assert (caught.value.status, caught.value.guard) == (403, "platform_scope_required")
    for command, body in (
        (world.owner.propose, world.request_body(staged)),
        (world.owner.rebaseline, {"name": "rebaseline"}),
    ):
        invocation = SimpleNamespace(
            tenant_id=None, input=body, realm="synthetic", principal_id="principal",
            command_id="command-1", now=T0,
        )  # fmt: skip
        with pytest.raises(CommandRefusal) as caught:
            command(invocation)  # type: ignore[arg-type]
        assert (caught.value.status, caught.value.guard) == (403, "platform_scope_required")
    assert world.world.intake.proposals_of("synthetic", staged.batch_id) == ()
