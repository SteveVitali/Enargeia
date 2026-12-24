"""SEM01B repair round 1 (ADR-179) over direct HTTP: profile reads judge the view's use again;
an approval names the required unresolved claims it leaves; a retrieval unit never reads "0
contrary" while a counterexample was not returned; the owner guards the review found unpinned
(checkpoint, item-read query, pagination, installed state, the profile ETag)."""

from __future__ import annotations

import json
from typing import Any

from engine.semantic_knowledge import (
    C202_SCHEMA,
    CLAIM_KIND,
    CLAIM_SCHEMA_URI,
    E201_SCHEMA,
    MANIFEST_KIND,
)
from engine.workbench.semantic_knowledge import projection
from tests.engine.workbench.semantic_knowledge.support import (
    PACKAGES,
    PROFILES,
    KnowledgeRouteWorld,
    command_target,
)
from tests.support.semantic_knowledge import (
    claim,
    evidence_item,
    knowledge_world,
    manifest,
    manifest_entry,
    profile_body,
    unshared,
)

DOC = evidence_item("/title")
VIEW_SCHEMA_URI = f"{C202_SCHEMA}#/$defs/SemanticEvidenceView"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _control(target: dict[str, Any], basis: list[Any] | None = None, **changes: Any) -> Any:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": basis or []} | changes


def _profile(world: KnowledgeRouteWorld) -> tuple[dict[str, Any], dict[str, Any]]:
    view = world.world.evidence.add([DOC], tenant=world.tenant)
    body = profile_body(view, claims=[claim("grain"), claim("key", "documented", "key",
                                                            support=[DOC])])  # fmt: skip
    body["required_unresolved_claims"] = ["grain"]
    response, _, _, _ = world.command("sem_c02_4", unshared(body))
    assert response.status_code == 202, response.content
    return _body(response)["target_ref"], view


def test_profile_reads_are_403_once_the_views_use_is_withdrawn(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    kept, _ = _profile(world)
    ref, view = _profile(world)
    assert world.get(f"{PROFILES}/{ref['id']}").status_code == 200
    world.world.evidence.set(view, tenant=world.tenant, current=False)
    for path in (f"{PROFILES}/{ref['id']}", f"{PROFILES}/{ref['id']}/history"):
        response = world.get(path)
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path
    listed = world.json(PROFILES)
    assert [i["artifact"]["id"] for i in listed["items"]] == [kept["id"]]
    assert (listed["completeness"], listed["omission_codes"]) == ("partial", ["use_not_current"])


def test_a_withdrawn_profiles_precondition_read_is_403_not_its_head(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    """ADR-180 §3: the precondition read judges the view's use again, as the item read does."""
    world = knowledge_routes
    ref, view = _profile(world)
    session, signed = world.sessions["author"]
    for operation_id in ("sem_c02_5", "sem_c02_6"):
        pre = session.precondition(command_target(signed.tenant_id, operation_id, ref["id"]))
        assert pre.status_code == 200, pre.content
    world.world.evidence.set(view, tenant=world.tenant, current=False)
    for operation_id in ("sem_c02_5", "sem_c02_6"):
        pre = session.precondition(command_target(signed.tenant_id, operation_id, ref["id"]))
        assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden"), pre.content
        assert ref["digest"] not in pre.content.decode()


def test_an_item_read_takes_no_query(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    ref, _ = _profile(world)
    response = world.get(f"{PROFILES}/{ref['id']}?limit=5")
    assert (response.status_code, _body(response)["code"]) == (400, "invalid_request")


def test_a_list_pages_through_every_profile_once(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    made = {_profile(world)[0]["id"] for _ in range(3)}
    seen: list[str] = []
    page = world.json(f"{PROFILES}?limit=1")
    for _ in range(5):  # bounded: a cursor that repeats an item never ends the walk
        seen += [i["artifact"]["id"] for i in page["items"]]
        if page["next_cursor"] is None:
            break
        page = world.json(f"{PROFILES}?limit=1&cursor={page['next_cursor']}")
    assert sorted(seen) == sorted(made) and len(seen) == 3


def test_a_transition_takes_no_checkpoint(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    ref, _ = _profile(world)
    checkpoint = {"schema_uri": E201_SCHEMA, "kind": "Checkpoint", "id": "c-1"}
    response, _, _, _ = world.command(
        "sem_c02_6", _control(ref, checkpoint_ref=checkpoint), ref["id"]
    )
    assert response.status_code == 422, response.content
    assert _body(response)["field_errors"][0]["code"] == "not_null"


def test_the_commands_are_installed_only_with_the_owner(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    assert world.mount.installed("sem_c03_8") and world.mount.installed("sem_c02_4")
    world.mount.semantic_knowledge = None
    assert not world.mount.installed("sem_c03_8") and not world.mount.installed("sem_c02_4")


def test_an_approval_without_the_required_unresolved_claims_is_refused(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref, view = _profile(world)
    proposed, _, _, _ = world.command("sem_c02_6", _control(ref), ref["id"])
    assert proposed.status_code == 202, proposed.content
    document = world.json(f"{PROFILES}/{ref['id']}")["document"]
    members = ("kind", "id", "version", "digest")
    review = {
        "candidate_ref": ref,
        "decision": "approve",
        "rubric_ref": {"schema_uri": C202_SCHEMA}
        | {k: document["assurance_policy_ref"][k] for k in members},
        "readout_refs": [{"schema_uri": VIEW_SCHEMA_URI} | {k: view[k] for k in members}],
        "impact_ref": ref,
        "remaining_obligation_refs": [],
    }
    response, _, _, _ = world.command("sem_review_decisions_create", review, who="reviewer")
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    owed = {"schema_uri": CLAIM_SCHEMA_URI, "kind": CLAIM_KIND, "id": "grain"}
    review["remaining_obligation_refs"] = [owed | {k: ref[k] for k in ("version", "digest")}]
    response, _, _, _ = world.command("sem_review_decisions_create", review, who="reviewer")
    assert response.status_code == 202, response.content


def test_a_retrieval_unit_names_an_incomplete_contrary_space(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    knowledge = world.world
    body = knowledge.package_body()
    second = knowledge.artifacts.add("CounterExample", {"text": "two"}, tenant=world.tenant)
    entries = [
        manifest_entry(r, ["permits/permit"]) for r in (*body["counterexample_refs"], second)
    ]
    listed = knowledge.artifacts.add(
        MANIFEST_KIND, manifest(entries, max_entries=1), tenant=world.tenant
    )
    body |= {"counterexample_refs": [*body["counterexample_refs"], second],
             "retrieval_manifest_ref": listed}  # fmt: skip
    response, _, _, _ = world.command("sem_c03_4", unshared(body))
    assert response.status_code == 202, response.content
    ref = _body(response)["target_ref"]
    query = [{"schema_uri": E201_SCHEMA, "kind": "OntologyType", "id": "permits/permit"}]
    response, _, _, _ = world.command("sem_c03_8", _control(ref, query), ref["id"])
    assert response.status_code == 202, response.content
    unit = _body(response)["progress"]["unit"]
    assert unit == "retrieval 1 hits, 1 contrary, contrary incomplete: 1 not returned"
    omissions = world.json(f"{PACKAGES}/{ref['id']}")["state"]["omissions"]
    assert "contrary_incomplete" in omissions
    assert f"truncated_contrary:{second['id']}@1" in omissions


def test_the_profile_etag_changes_with_a_decision() -> None:
    knowledge = knowledge_world()
    view = knowledge.evidence.add([DOC])
    state = knowledge.propose(knowledge.create_profile(profile_body(view)))
    before = projection.profile_etag(state)
    knowledge.review(state, "reject")
    after = knowledge.profiles.profile("synthetic", state.profile_id, tenant_id="tenant-a")
    assert after is not None and len(after.events) == len(state.events)
    assert projection.profile_etag(after) != before
