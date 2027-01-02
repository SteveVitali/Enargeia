"""The four commands on generations and releases (ADR-328 §§1-4): what each admits, what is never
used in place of what the owner finds, and the cases of a command that is sent twice, late, or
without anybody who answers."""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.execution import ExecutionRefusal
from engine.schemas import D201
from engine.workbench.commands import CommandRefusal, command_fingerprint, read_body
from engine.workbench.generation_releases import ReleaseOperationReconciler
from engine.workbench.resources import E201
from tests.support.generation_releases import resealed
from tests.support.paths import REPO_ROOT
from tests.support.release_routes import command_target, context_body
from tests.support.semantic_knowledge import REALM

from .support import COMPARE, CREATE, GENERATIONS, PUBLISH, RELEASES, VALIDATE, approval, entries

JOBS = (VALIDATE, PUBLISH, CREATE)


def ready(routes: Any, operation: str) -> None:
    """What the command needs is there."""
    if operation == PUBLISH:
        routes.done(VALIDATE)
    if operation == COMPARE:
        routes.publish()
        routes.publish_next()


def admitted(routes: Any, operation: str) -> int:
    records = routes.records
    return {CREATE: len(records.created), COMPARE: len(records.compared)}.get(
        operation, sum(one.action == ("publish" if operation == PUBLISH else "validate")
                       for one in records.asked),
    )  # fmt: skip


@pytest.mark.parametrize("operation", JOBS)
def test_a_receipt_names_the_job_and_says_nothing_was_done(routes, operation: str) -> None:
    ready(routes, operation)
    response, _, _ = routes.send(operation)
    receipt = json.loads(response.content)
    assert response.status_code == 202 and receipt["job_id"]
    assert receipt["progress"]["completed"] == 0
    assert routes.records.published == []
    assert receipt["result_refs"]
    assert all("digest" not in ref for ref in receipt["result_refs"])


def test_the_sent_candidate_is_published_with_its_review_word_for_word(routes) -> None:
    routes.done(VALIDATE)
    body = routes.body(PUBLISH)
    routes.send(PUBLISH, body)
    asked = routes.records.asked[-1]
    assert asked.validation == routes.records.validations[-1].ref
    assert asked.review == body["review"]
    assert asked.root_id == "fixture-root"


def _manifest(change: Any) -> Any:
    def changed(body: Any) -> Any:
        manifest = change(body["release_manifest"])
        return {"release_manifest": manifest, "review": approval(manifest)}

    return changed


DIFFERENT = {
    "a release of its own": {"release_id": "release-mine"},
    "another prior head": {"expected_prior_release": "release-mine"},
    "another root": {"root_budget_id": "mine"},
    "another compiler": {"compiler_ref": {"kind": "QueryCompiler", "id": "mine", "version": "1",
                                          "digest": "a" * 64}},
}  # fmt: skip


@pytest.mark.parametrize("case", DIFFERENT)
def test_a_manifest_that_differs_in_anything_is_not_published(routes, case: str) -> None:
    """Also one whose digests its sender computed again."""
    routes.done(VALIDATE)
    change = _manifest(lambda m: resealed(m, **DIFFERENT[case]))
    response, _, _ = routes.send(PUBLISH, change(routes.body(PUBLISH)))
    assert routes.problem(response) == (409, "conflict")
    assert admitted(routes, PUBLISH) == 0


def _review(**changes: Any) -> Any:
    return lambda b: b | {"review": b["review"] | changes}


OTHER = {"schema_uri": D201.uri, "kind": "EngineReleaseManifest", "id": "release-1",
         "version": "1", "digest": "a" * 64}  # fmt: skip
NOTHING = {"schema_uri": E201, "kind": "Readout", "id": "r", "version": "1", "digest": "0" * 64}
WRONG = {
    "a broken digest": (lambda b: b | {"release_manifest": b["release_manifest"]
                                       | {"manifest_digest": "0" * 64}}, "/input/release_manifest"),
    "no manifest": (lambda b: b | {"release_manifest": {}}, "/input/release_manifest"),
    "another generation": (_manifest(lambda m: resealed(m, generation_id="generation-9")),
                           "/input/release_manifest/generation_id"),
    "a rejection": (_review(decision="reject"), "/input/review/decision"),
    "an abstention": (_review(decision="abstain"), "/input/review/decision"),
    "a review of another": (_review(candidate_ref=OTHER), "/input/review/candidate_ref"),
    "a rubric of nothing": (_review(rubric_ref=NOTHING), "/input/review/rubric_ref"),
    "a readout of nothing": (_review(readout_refs=[NOTHING]), "/input/review/readout_refs"),
    "an impact of nothing": (_review(impact_ref=NOTHING), "/input/review/impact_ref"),
    "a duty of nothing": (_review(remaining_obligation_refs=[NOTHING]),
                          "/input/review/remaining_obligation_refs"),
}  # fmt: skip


@pytest.mark.parametrize("case", WRONG)
def test_what_does_not_approve_exactly_this_candidate_is_named(routes, case: str) -> None:
    routes.done(VALIDATE)
    change, pointer = WRONG[case]
    response, _, _ = routes.send(PUBLISH, change(routes.body(PUBLISH)))
    assert routes.problem(response) == (422, "invalid_semantics")
    assert routes.pointers(response) == [pointer]
    assert admitted(routes, PUBLISH) == 0


def test_a_generation_that_was_not_validated_is_not_published(routes) -> None:
    routes.done(VALIDATE)
    body = routes.body(PUBLISH)
    routes.records.validations.clear()
    response, _, _ = routes.send(PUBLISH, body)
    assert routes.problem(response) == (409, "conflict")
    assert json.loads(response.content)["detail"] == "Validate the generation first."


def test_a_candidate_that_may_not_be_told_is_as_none(routes) -> None:
    """And while nobody can say, nobody is told that there is one or none (ADR-330 §5)."""
    routes.done(VALIDATE)
    body = routes.body(PUBLISH)
    routes.records.withheld = {body["release_manifest"]["release_id"]}
    response, _, _ = routes.send(PUBLISH, body)
    assert routes.problem(response) == (409, "conflict")
    assert json.loads(response.content)["detail"] == "Validate the generation first."
    routes.records.silent = True
    for validations in (routes.records.validations, []):
        routes.records.validations = validations
        response, _, _ = routes.send(PUBLISH, body)
        assert routes.problem(response) == (503, "dependency_unavailable")
    assert admitted(routes, PUBLISH) == 0


def test_a_manifest_of_two_scopes_fits_the_transport_and_a_large_one_does_not(routes) -> None:
    """Above 16,384 bytes the shared transport refuses before the owner (D-SEM01B-8)."""
    routes.done(VALIDATE)
    body = routes.body(PUBLISH)
    size = len(json.dumps(body).encode())
    assert 9_000 < size < 13_000
    large = copy.deepcopy(body)
    large["release_manifest"]["scope_vector"] *= 8
    response, _, _ = routes.send(PUBLISH, large)
    assert response.status_code == 400 and admitted(routes, PUBLISH) == 0


@pytest.mark.parametrize("answer", [RuntimeError("secret"), CommandRefusal("conflict", 409, "x")])
def test_the_milestone_guard_is_asked_before_anything_else(routes, answer: Exception) -> None:
    routes.done(VALIDATE)
    asked = []

    def admit(invocation: Any, **stored: Any) -> None:
        asked.append((invocation.phase, stored["stored_protocol_ref"]))
        raise answer

    routes.owner.milestones = SimpleNamespace(admit=admit)
    response, _, _ = routes.send(PUBLISH)
    expected = 409 if isinstance(answer, CommandRefusal) else 503
    assert response.status_code == expected and b"secret" not in response.content
    assert asked == [("ordinary_constituent", None)] and admitted(routes, PUBLISH) == 0


def _claims() -> list[dict[str, Any]]:
    """The O208 cases of a publication: the two claims, and not the phases of another act."""
    path = REPO_ROOT / "docs/design/engine-phase2/O208-fixtures.json"
    found = json.loads(path.read_bytes())["phase_cases"]
    return [c for c in found if c["operation"] in ("sem_c09_4", "sem_c09_5")]


def test_a_publication_has_both_claim_cases() -> None:
    assert {c["expected"] for c in _claims()} == {
        "reject_complete_claim", "allow_individual_gate_only"
    }  # fmt: skip


@pytest.mark.parametrize("case", _claims(), ids=lambda c: c["id"])
def test_each_o208_claim_case_has_its_outcome_over_the_real_guard(routes, case: Any) -> None:
    """A complete claim is refused with and without somebody who judges readiness, for a release
    stores no protocol that it could claim (D-PROOF03A-3)."""
    routes.done(VALIDATE)
    reliance = case["stored_complete_reliance"]
    routes.provider.stored_claim_reliance = lambda *_: reliance
    if case["expected"] == "allow_individual_gate_only":
        routes.done(PUBLISH)
        return
    assert routes.problem(routes.send(PUBLISH)[0]) == (503, "dependency_unavailable")
    routes.provider.readiness = object()
    assert routes.problem(routes.send(PUBLISH)[0]) == (409, "conflict")
    assert admitted(routes, PUBLISH) == 0 and routes.records.published == []


VALIDATION_WRONG = {
    "another generation": ("target_ref", lambda b: b["target_ref"] | {"id": "generation-9"}),
    "another kind": ("target_ref", lambda b: b["target_ref"] | {"kind": "Generation"}),
    "a checkpoint": ("checkpoint_ref", lambda b: b["target_ref"]),
    "a basis": ("basis_refs", lambda b: [b["target_ref"]]),
}


@pytest.mark.parametrize("case", VALIDATION_WRONG)
def test_what_a_validation_has_no_use_for_is_refused(routes, case: str) -> None:
    member, change = VALIDATION_WRONG[case]
    body = routes.body(VALIDATE)
    response, _, _ = routes.send(VALIDATE, body | {member: change(body)})
    assert routes.problem(response) == (422, "invalid_semantics")
    assert routes.pointers(response) == [f"/input/{member}"]
    assert routes.records.asked == []


def test_a_generation_named_by_an_old_digest_is_stale(routes) -> None:
    body = routes.body(VALIDATE)
    old = body["target_ref"] | {"digest": "0" * 64}
    response, _, _ = routes.send(VALIDATE, body | {"target_ref": old})
    assert routes.problem(response) == (412, "stale_version") and routes.records.asked == []


def _head(**changes: Any) -> Any:
    return lambda b: [b["expected_heads"][0] | changes]


CREATION_WRONG = {
    "no scope": ("scope", lambda b: {}),
    "a component that is none": ("component_refs", lambda b: [{"kind": "key_index"}]),
    "no head": ("expected_heads", lambda b: []),
    "two heads": ("expected_heads", lambda b: b["expected_heads"] * 2),
    "the head of another scope": ("expected_heads", _head(scope_id="A")),
    "another kind of head": ("expected_heads", _head(kind="semantic_head")),
    "another plan": ("validation_plan_ref", lambda b: b["validation_plan_ref"] | {"id": "mine"}),
}


@pytest.mark.parametrize("case", CREATION_WRONG)
def test_a_build_names_each_member_that_it_cannot_compare(routes, case: str) -> None:
    member, change = CREATION_WRONG[case]
    body = routes.body(CREATE)
    response, _, _ = routes.send(CREATE, body | {member: change(body)})
    assert routes.problem(response) == (422, "invalid_semantics")
    assert routes.pointers(response) == [f"/input/{member}"]
    assert routes.records.created == []


def test_a_build_is_asked_with_the_head_that_the_caller_read(routes) -> None:
    routes.done(CREATE)
    assert routes.records.created[-1].asked.head == (None, 0)
    name = routes.publish()
    routes.done(CREATE)
    assert routes.records.created[-1].asked.head == (name, 1)
    assert routes.records.created[-1].home == "publication"


def _looked_up(routes: Any, operation: str, body: Any, key: str, if_match: str) -> Any:
    session, context = routes.sessions["author"]
    sent = json.dumps({"context": context_body(context.tenant_id), "input": body}).encode()
    asked = {
        "target": command_target(operation, routes.path(operation)[0], context.tenant_id),
        "idempotency_key": key,
        "request_fingerprint": command_fingerprint(
            principal_id=context.principal_id, tenant_id=context.tenant_id, realm=REALM,
            method="POST", operation_id=operation, if_match=if_match, path_parameters=(),
            input_body=read_body(sent).exact,
        ),
    }  # fmt: skip
    return json.loads(session.lookup(asked).content)


def test_a_comparison_answers_at_once_and_its_receipt_is_judged_again(routes) -> None:
    """The receipt repeats what its own sender named; that it was restricted since is said."""
    ready(routes, COMPARE)
    response, if_match, key = routes.send(COMPARE, body := routes.body(COMPARE))
    receipt = json.loads(response.content)
    assert receipt["job_id"] is None and receipt["state"] == "succeeded"
    assert receipt["progress"]["completed"] == receipt["progress"]["total"] > 0
    assert [ref["kind"] for ref in receipt["result_refs"]][-1] == "ReleaseComparison"
    again, _, _ = routes.send(COMPARE, body, key=key, if_match=if_match)
    assert again.status_code == 202 and len(routes.records.compared) == 1
    assert _looked_up(routes, COMPARE, body, key, if_match)["result_visibility"] == "available"
    routes.records.withheld = {routes.records.published[0].release_id}
    assert _looked_up(routes, COMPARE, body, key, if_match)["result_visibility"] == "restricted"
    routes.records.silent = True
    assert _looked_up(routes, COMPARE, body, key, if_match)["result_visibility"] == "unavailable"


COMPARISON_WRONG = {
    "a question": ("query_ref", {"schema_uri": "x", "kind": "Query", "id": "q"}, 503),
    "another time": ("temporal_mode", "as_known_now", 422),
    "no rows": ("max_rows", 0, 400),
    "too many rows": ("max_rows", 501, 400),
}  # fmt: skip


@pytest.mark.parametrize("case", COMPARISON_WRONG)
def test_a_comparison_answers_no_question_from_the_rows(routes, case: str) -> None:
    ready(routes, COMPARE)
    member, value, status = COMPARISON_WRONG[case]
    response, _, _ = routes.send(COMPARE, routes.body(COMPARE) | {member: value})
    assert response.status_code == status
    assert routes.pointers(response) == [f"/input/{member}"] and routes.records.compared == []


@pytest.mark.parametrize("member", ["before_ref", "after_ref"])
def test_a_release_that_may_not_be_told_is_not_compared(routes, member: str) -> None:
    ready(routes, COMPARE)
    body = routes.body(COMPARE)
    for change in ({"id": "release-never"}, {"digest": "0" * 64}):
        response, _, _ = routes.send(COMPARE, body | {member: body[member] | change})
        assert routes.problem(response) == (404, "absent")
    routes.records.withheld = {body[member]["id"]}
    response, _, _ = routes.send(COMPARE, body)
    assert routes.problem(response) == (404, "absent") and routes.records.compared == []
    routes.records.silent = True
    for sent in (body, body | {member: body[member] | {"id": "release-never"}}):
        response, _, _ = routes.send(COMPARE, sent)
        assert routes.problem(response) == (503, "dependency_unavailable")


@pytest.mark.parametrize("operation", [VALIDATE, PUBLISH, COMPARE])
def test_the_same_key_has_one_effect_and_another_body_conflicts(routes, operation: str) -> None:
    ready(routes, operation)
    before = admitted(routes, operation)
    body = routes.body(operation)
    first, if_match, key = routes.send(operation, body)
    again, _, _ = routes.send(operation, body, key=key, if_match=if_match)
    assert json.loads(first.content)["job_id"] == json.loads(again.content)["job_id"]
    other = copy.deepcopy(body)
    if operation == PUBLISH:
        other["review"]["readout_refs"] = []
    elif operation == COMPARE:
        other["max_rows"] = 1
    else:
        other["target_ref"]["digest"] = "0" * 64
    conflict, _, _ = routes.send(operation, other, key=key, if_match=if_match)
    assert routes.problem(conflict) == (409, "conflict")
    assert admitted(routes, operation) == before + 1


@pytest.mark.parametrize("kept", [True, False])
@pytest.mark.parametrize("operation", [VALIDATE, PUBLISH, COMPARE])
def test_a_commit_that_did_not_answer_is_an_unknown_outcome(
    routes, operation: str, kept: bool
) -> None:
    ready(routes, operation)
    body = routes.body(operation)
    routes.mounted.commits.append((kept, False))
    first, if_match, key = routes.send(operation, body)
    again, _, _ = routes.send(operation, body, key=key, if_match=if_match)
    assert [routes.problem(r) for r in (first, again)] == [(503, "outcome_unknown")] * 2


@pytest.mark.parametrize("operation", [VALIDATE, PUBLISH])
def test_an_admission_from_before_another_operation_is_stale(routes, operation: str) -> None:
    ready(routes, operation)
    body = routes.body(operation)
    old = json.loads(routes.admission(operation).content)["admission_etag"]
    routes.done(VALIDATE)
    before = admitted(routes, operation)
    response, _, _ = routes.send(operation, body, if_match=old)
    assert routes.problem(response) == (412, "stale_version")
    assert admitted(routes, operation) == before


def test_while_an_operation_is_open_both_actions_say_so(routes) -> None:
    routes.done(VALIDATE)
    routes.send(VALIDATE)
    shown = routes.json(f"{GENERATIONS}/{routes.generation}", "arch_c04_2")["state"]["actions"]
    assert {(a["state"], a["reason_code"]) for a in shown} == {
        ("blocked", "release_operation_open")
    }  # fmt: skip


REFUSED = [
    (CommitRefusal("release_operation_open", "conflict", "secret"), 409, "conflict"),
    (CommitRefusal("candidate_superseded", "stale", "secret"), 412, "stale_version"),
    (CommitRefusal("stale_head", "stale", "secret"), 412, "stale_version"),
    (CommitRefusal("knowledge_vector_unavailable", "unavailable", "secret"), 503,
     "dependency_unavailable"),
    (ExecutionRefusal("budget_exhausted", "secret"), 429, "budget_exhausted"),
    (ExecutionRefusal("policy_epoch_changed", "secret"), 412, "stale_version"),
    (ExecutionRefusal("control_unavailable", "secret"), 503, "current_authority_unknown"),
]  # fmt: skip


@pytest.mark.parametrize("operation", JOBS)
@pytest.mark.parametrize(("error", "status", "code"), REFUSED)
def test_each_refusal_is_its_closed_problem(
    routes, operation: str, error: Exception, status: int, code: str
) -> None:
    ready(routes, operation)
    routes.records.refuses = error
    response, _, _ = routes.send(operation)
    assert routes.problem(response) == (status, code)
    assert b"secret" not in response.content


@pytest.mark.parametrize("operation", [*JOBS, COMPARE])
@pytest.mark.parametrize(("root", "expected"), [("exhausted", 429), ("absent", 422), (None, 503)])
def test_no_command_is_paid_by_an_unusable_root(
    routes, operation: str, root: Any, expected: int
) -> None:
    ready(routes, operation)
    before = admitted(routes, operation)
    routes.provider.root = root
    assert routes.problem(routes.send(operation)[0])[0] == expected
    assert admitted(routes, operation) == before


@pytest.mark.parametrize("operation", [*JOBS, COMPARE])
def test_a_changed_epoch_or_a_missing_permission_refuses(routes, operation: str) -> None:
    ready(routes, operation)
    before = admitted(routes, operation)
    response, _, _ = routes.send(operation, expected_policy_epoch="4")
    assert routes.problem(response) == (412, "stale_version")
    routes.provider.operations -= {operation}
    assert routes.problem(routes.admission(operation)) == (403, "forbidden")
    assert admitted(routes, operation) == before


def test_a_scope_without_current_control_admits_nothing(routes) -> None:
    routes.mounted.no_scope = True
    for operation in (VALIDATE, CREATE):
        assert routes.problem(routes.send(operation)[0]) == (503, "current_authority_unknown")
    assert routes.records.asked == [] and routes.records.created == []


def test_another_tenant_cannot_act_on_the_generation(routes) -> None:
    for operation in (VALIDATE, PUBLISH):
        assert routes.problem(routes.admission(operation, "other")) == (404, "absent")


def test_two_tenants_never_publish_in_one_scope(routes) -> None:
    owner = routes.owner
    with pytest.raises(ValueError, match="one control scope"):
        type(owner)(owner.store, owner.records, {"t1": "P", "t2": "P"}, owner.catalog,
                    owner.milestones)  # fmt: skip


def test_an_unsure_attempt_is_settled_from_what_was_recorded() -> None:
    """Only a finding gives the reservation back; nobody says what an unreadable one used."""
    job: Any = object()
    for finding in ("absent", "completed", "unknown"):
        handler: Any = SimpleNamespace(recorded=lambda asked, said=finding: said)
        found = ReleaseOperationReconciler(handler).lookup(job)
        assert found.finding == finding
        assert (found.actual is None) == (finding == "unknown")


def test_a_failed_publication_leaves_the_last_release_served(routes) -> None:
    name = routes.publish()
    routes.generation = routes.records.build().generation_id
    routes.done(VALIDATE)
    routes.done(PUBLISH, "stale_head")
    found = routes.json(f"{GENERATIONS}/{routes.generation}/history", "arch_c04_3")
    assert entries(found)[-1] == "publish failed: stale_head"
    assert routes.json(f"{RELEASES}/{name}", "arch_c05_2")["state"]["lifecycle"].startswith(
        "serving"
    )
