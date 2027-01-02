"""The ``MilestoneProtocolV1`` closed decoder, MP-AUTHOR and the role inputs (PROOF03A, ADR-238).

The decoder accepts exactly what the effective O207 + O208 schema accepts on the cases here (the
oracle is the one validator over a test registry extended with the effective definitions). A
protocol is authored over three role chains the registry holds (a frame frozen by an appointed
independent freezer, its metric policy and rubric, study A's protocol over it): it records the
whole body under its O207 ref, whose digest is the SHA-256 of the body's engine-cjson bytes. A
wrong role study, frame, metric policy, rubric, threshold or outside reference is refused at its
pointer and nothing is recorded; an undecided threshold or an unconfirmed outside reference keeps
it a draft and names it. ``milestone_inputs`` answers a run's present role inputs from the stored
task kind only; another role's pending decision never blocks it.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import timedelta
from typing import Any

import pytest

from engine.codec import encode, parse
from engine.evaluation_design import (
    E201,
    MILESTONE_KIND,
    O207,
    decode_milestone_protocol,
)
from tests.engine.evaluation_design.support import milestone_valid, refusal
from tests.support import evaluation_design as s
from tests.support import milestone as m

REALM = s.REALM


@pytest.fixture
def milestone() -> m.MilestoneWorld:
    return m.milestone_world()


def _refused(world: m.MilestoneWorld, body: Any) -> tuple[str, str, str | None]:
    found = refusal(lambda: world.author(body))
    assert world.designs.records(REALM, MILESTONE_KIND, tenant_id=world.world.tenant) == ()
    return found.kind, found.code, found.pointer


def _cjson_digest(body: Any) -> str:
    """The SHA-256 of the body's engine-cjson bytes, computed apart from the package."""
    return hashlib.sha256(encode(parse(json.dumps(body).encode()))).hexdigest()


# --- the closed decoder against the oracle ------------------------------------------------------


def _mutants() -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []

    def mutant(pointer: str, change: Any) -> None:
        body = copy.deepcopy(m.fixture_protocol())
        change(body)
        out.append((pointer, body))

    mutant("/business_protocol", lambda b: b.pop("business_protocol"))
    mutant("/extra", lambda b: b.__setitem__("extra", 1))
    mutant("/thresholds/0/duty", lambda b: b["thresholds"][0].__setitem__("duty", "claim"))
    mutant("/thresholds/0/value", lambda b: b["thresholds"][0].__setitem__("value", -1))
    mutant("/thresholds/0/value", lambda b: b["thresholds"][0].__setitem__("value", "0.5"))
    mutant(
        "/thresholds/0/metric_policy_index",
        lambda b: b["thresholds"][0].__setitem__("metric_policy_index", 0.5),
    )
    mutant(
        "/business_protocol/frame_ref/kind",
        lambda b: b["business_protocol"]["frame_ref"].__setitem__("kind", "StudyProtocolV1"),
    )
    mutant(
        "/draft_study_ref/schema_uri",
        lambda b: b["draft_study_ref"].__setitem__("schema_uri", O207),
    )
    mutant(
        "/identity_scope/identity_claim",
        lambda b: b["identity_scope"].__setitem__("identity_claim", "same_record"),
    )
    mutant(
        "/identity_scope/population_ids",
        lambda b: b["identity_scope"].__setitem__("population_ids", ["popA"]),
    )
    mutant(
        "/input_exclusion_policy/applies_to",
        lambda b: b["input_exclusion_policy"].__setitem__("applies_to", ["retrieval"]),
    )
    mutant(
        "/source_populations/0/role",
        lambda b: b["source_populations"][0].__setitem__("role", "primary"),
    )
    mutant(
        "/business_protocol/required_cost_stages",
        lambda b: b["business_protocol"]["required_cost_stages"].pop(),
    )
    mutant("/current_dependency_refs", lambda b: b.__setitem__("current_dependency_refs", []))
    mutant(
        "/expected_previous/kind",
        lambda b: b.__setitem__(
            "expected_previous",
            {"schema_uri": O207, "kind": "MilestoneReadoutV1", "id": "x", "version": "1",
             "digest": "a" * 64},
        ),
    )  # fmt: skip
    return out


def test_the_fixture_protocol_and_the_world_body_decode_as_the_oracle_accepts_them() -> None:
    fixture = m.fixture_protocol()
    assert milestone_valid(fixture)
    decoded = decode_milestone_protocol(copy.deepcopy(fixture))
    assert decoded == fixture  # exact: each Decimal equals the float it was read from
    world = m.milestone_world(references=False)
    body = world.body()
    assert milestone_valid(body)
    assert decode_milestone_protocol(copy.deepcopy(body)) == body


@pytest.mark.parametrize(("pointer", "body"), _mutants())
def test_a_schema_invalid_protocol_is_refused_by_the_decoder_and_the_oracle(
    pointer: str, body: Any
) -> None:
    assert not milestone_valid(body)
    found = refusal(lambda: decode_milestone_protocol(body))
    assert found.kind == "invalid"
    assert found.pointer is not None and found.pointer.startswith(pointer)


def test_the_decoder_asserts_date_time_where_the_oracle_only_annotates() -> None:
    """``format`` is annotation-only in the one validator (2020-12 default); the decoder asserts
    an RFC 3339 instant with an offset, as the package's other decoders do (ADR-238 §1)."""
    body = copy.deepcopy(m.fixture_protocol()) | {"freeze_at": "2026-01-02"}
    assert milestone_valid(body)
    found = refusal(lambda: decode_milestone_protocol(body))
    assert (found.code, found.pointer) == ("format", "/freeze_at")


# --- MP-AUTHOR: author and inspect ---------------------------------------------------------------


def test_a_protocol_is_recorded_whole_under_its_o207_ref(milestone: m.MilestoneWorld) -> None:
    body = milestone.body()
    state = milestone.author(body)
    assert state.lifecycle == "proposed"
    assert (state.derived or {})["pending"] == ()
    ref = dict(state.head.ref)
    assert (ref["schema_uri"], ref["kind"], ref["version"]) == (O207, MILESTONE_KIND, "2")
    assert ref["digest"] == _cjson_digest(body)
    assert state.head.body() == body
    found = milestone.designs.milestone_protocol(REALM, ref, tenant_id=milestone.world.tenant)
    assert found is not None and dict(found.ref) == ref
    for wrong in ({"digest": "0" * 64}, {"schema_uri": E201}, {"version": "1"}):
        assert (
            milestone.designs.milestone_protocol(
                REALM, ref | wrong, tenant_id=milestone.world.tenant
            )
            is None
        )
    assert milestone.designs.milestone_protocol(REALM, ref, tenant_id=s.OTHER) is None


def test_a_revision_is_compare_and_set_at_the_head(milestone: m.MilestoneWorld) -> None:
    first = milestone.author(milestone.body())
    head = dict(first.head.ref)
    revised = milestone.author(milestone.body(version="3", expected_previous=head))
    assert [v.version for v in revised.versions] == ["2", "3"]
    assert dict(revised.versions[1].previous or {}) == head
    stale = milestone.body(version="4", expected_previous=head)
    assert refusal(lambda: milestone.author(stale)).code == "expected_previous_stale"
    again = milestone.body(version="3", expected_previous=dict(revised.head.ref))
    assert refusal(lambda: milestone.author(again)).code == "version_exists"


def _swap(body: dict[str, Any], member: str, value: Any) -> dict[str, Any]:
    body[member] = copy.deepcopy(value)
    return body


def test_each_role_binds_its_own_study_frame_policy_and_rubric(milestone: m.MilestoneWorld) -> None:
    chains = milestone.chains
    world = milestone
    assert _refused(world, _swap(world.body(), "draft_study_ref", chains["business"]["study"])) == (
        "invalid", "study_frame_differs", "/draft_study_ref",
    )  # fmt: skip
    assert _refused(
        world, _swap(world.body(), "resolution_frame_ref", chains["draft"]["frame"])
    ) == ("invalid", "frame_shared_by_roles", "/resolution_frame_ref")
    # A role policy that is not the one frozen with the role's frame (its thresholds follow it).
    wrong_policy = world.body()
    wrong_policy["draft_metric_policy_ref"] = copy.deepcopy(chains["resolution"]["metric"])
    wrong_policy["thresholds"][0]["metric_policy_ref"] = copy.deepcopy(
        chains["resolution"]["metric"]
    )
    assert _refused(world, wrong_policy) == (
        "invalid", "metric_policy_not_frozen_with_frame", "/draft_metric_policy_ref",
    )  # fmt: skip
    assert _refused(
        world, _swap(world.body(), "resolution_truth_rubric_ref", chains["draft"]["rubric"])
    ) == ("invalid", "rubric_not_frozen_with_frame", "/resolution_truth_rubric_ref")
    unresolved = world.body()
    unresolved["draft_study_ref"]["digest"] = "0" * 64
    assert _refused(world, unresolved) == ("invalid", "reference_unresolved", "/draft_study_ref")
    draft_frame = world.designs.record(
        REALM, chains["draft"]["frame"]["id"], tenant_id=world.world.tenant
    )
    assert draft_frame is not None
    unfrozen = _swap(world.body(), "draft_frame_ref", s.plain_ref(draft_frame.versions[0].ref))
    assert _refused(world, unfrozen) == ("invalid", "frame_not_frozen", "/draft_frame_ref")


def test_the_business_role_binds_its_own_frame_split_and_manifest(
    milestone: m.MilestoneWorld,
) -> None:
    chains, world = milestone.chains, milestone
    for member, other, code in (
        ("split_ref", chains["draft"]["split"], "split_not_frame_input"),
        ("opportunity_manifest_ref", chains["draft"]["manifest"],
         "opportunity_manifest_not_frame_input"),
    ):  # fmt: skip
        body = world.body()
        body["business_protocol"][member] = copy.deepcopy(other)
        assert _refused(world, body) == ("invalid", code, f"/business_protocol/{member}")
    body = world.body()
    body["business_protocol"]["study_ref"] = copy.deepcopy(chains["draft"]["study"])
    assert _refused(world, body) == (
        "invalid", "study_frame_differs", "/business_protocol/study_ref",
    )  # fmt: skip


@pytest.mark.parametrize(
    ("change", "code", "member"),
    [
        ({"value": 0.75}, "threshold_value_differs", "value"),
        ({"unit": "seconds"}, "threshold_unit_differs", "unit"),
        ({"direction": "at_most"}, "threshold_direction_differs", "direction"),
        ({"metric_policy_index": 1}, "threshold_entry_absent", "metric_policy_index"),
    ],
)
def test_a_threshold_equals_its_frozen_policy_entry(
    milestone: m.MilestoneWorld, change: dict[str, Any], code: str, member: str
) -> None:
    body = milestone.body()
    body["thresholds"][2] |= change
    assert _refused(milestone, body) == ("invalid", code, f"/thresholds/2/{member}")


def test_a_threshold_cannot_choose_another_role_policy_or_a_more_favourable_row(
    milestone: m.MilestoneWorld,
) -> None:
    chains, world = milestone.chains, milestone
    body = world.body()
    body["thresholds"][1]["metric_policy_ref"] = copy.deepcopy(chains["draft"]["metric"])
    assert _refused(world, body) == (
        "invalid", "threshold_policy_not_role_policy", "/thresholds/1/metric_policy_ref",
    )  # fmt: skip
    family = world.body()
    family["thresholds"].append(m.threshold(chains, "business", metric_policy_index=1))
    assert _refused(world, family) == ("invalid", "threshold_duplicated", "/thresholds/3/metric")
    entry = world.body()
    entry["thresholds"].append(m.threshold(chains, "business", metric="useful_yield"))
    assert _refused(world, entry) == (
        "invalid", "threshold_entry_reused", "/thresholds/3/metric_policy_index",
    )  # fmt: skip


def test_identity_populations_are_declared_contributing_and_once(
    milestone: m.MilestoneWorld,
) -> None:
    world = milestone
    undeclared = world.body()
    undeclared["identity_scope"]["population_ids"][1] = "popZ"
    assert _refused(world, undeclared) == (
        "invalid", "population_not_declared", "/identity_scope/population_ids/1",
    )  # fmt: skip
    truth_only = world.body()
    truth_only["source_populations"][1]["role"] = "truth_only"
    assert _refused(world, truth_only)[1:] == (
        "population_not_contributing", "/identity_scope/population_ids/1",
    )  # fmt: skip
    twice = world.body()
    twice["source_populations"][1]["population_id"] = "popA"
    assert _refused(world, twice)[1:] == ("population_duplicated", "/source_populations/1")


def test_lineage_evidence_must_be_readable_by_the_author(milestone: m.MilestoneWorld) -> None:
    world = milestone
    body = world.body()
    item = body["source_populations"][0]["lineage_evidence_refs"][0]
    world.world.evidence.inaccessible.add(item["id"])
    pointer = "/source_populations/0/lineage_evidence_refs/0"
    assert _refused(world, body) == ("invalid", "evidence_inaccessible", pointer)
    world.world.evidence.unknown = True
    assert _refused(world, body) == ("unavailable", "evidence_access_unknown", pointer)


def test_an_outside_reference_is_its_owners_exact_current_version(
    milestone: m.MilestoneWorld,
) -> None:
    world, references = milestone, milestone.references
    assert references is not None
    references.refused.add("/scope/source_refs/0")
    body = world.body()
    assert _refused(world, body) == ("invalid", "reference_unresolved", "/scope/source_refs/0")
    references.refused.clear()
    references.unknown = True
    assert _refused(world, body) == (
        "unavailable",
        "reference_owner_unknown",
        "/scope/source_refs/0",
    )
    references.unknown = False
    state = world.author(body)
    assert state.lifecycle == "proposed"
    assert "/business_protocol/budget_profile_refs/0" in references.calls


def test_undecided_and_unchecked_inputs_keep_a_named_draft() -> None:
    world = m.milestone_world(references=False)
    body = world.body()
    body["thresholds"][0]["value"] = None
    state = world.author(body)
    assert state.lifecycle == "draft"
    pending = (state.derived or {})["pending"]
    assert pending[0] == "threshold_undefined:/thresholds/0/value"
    assert "reference_unchecked:/scope/population_ref" in pending
    assert "reference_unchecked:/business_protocol/baseline_ref" in pending
    assert state.head.body()["thresholds"][0]["value"] is None


# --- the role inputs a run binds ----------------------------------------------------------------


def _inputs(world: m.MilestoneWorld, ref: Any, role: str, **kw: Any) -> Any:
    args: dict[str, Any] = {
        "tenant_id": world.world.tenant,
        "principal_id": s.AUTHOR,
        "task_kind": m.TASK_KINDS[role],
        "submitted_role": role,
        "now": world.world.clock,
    } | kw
    return world.designs.milestone_inputs(REALM, ref, **args)


def test_the_stored_task_kind_selects_the_role_and_its_exact_inputs(
    milestone: m.MilestoneWorld,
) -> None:
    ref = dict(milestone.author(milestone.body()).head.ref)
    for role in m.ROLES:
        chain = milestone.chains[role]
        inputs = _inputs(milestone, ref, role)
        assert (inputs.role, inputs.task_kind) == (role, m.TASK_KINDS[role])
        assert dict(inputs.protocol_ref) == ref
        assert dict(inputs.study_ref) == chain["study"]
        assert dict(inputs.frame_ref) == chain["frame"]
        assert dict(inputs.split_ref) == chain["split"]
        assert dict(inputs.opportunity_manifest_ref) == chain["manifest"]
        assert dict(inputs.rubric_ref) == chain["rubric"]
        assert dict(inputs.metric_policy_ref) == chain["metric"]
        assert [t["duty"] for t in inputs.thresholds] == [role]


def test_a_submitted_role_never_chooses_the_role(milestone: m.MilestoneWorld) -> None:
    ref = dict(milestone.author(milestone.body()).head.ref)
    differs = refusal(lambda: _inputs(milestone, ref, "business", submitted_role="resolution"))
    assert (differs.kind, differs.code) == ("conflict", "milestone_role_differs")
    for missing in (None, "", "Business"):
        assert (
            refusal(
                lambda missing=missing: _inputs(milestone, ref, "business", submitted_role=missing)
            ).code
            == "milestone_role_differs"
        )
    unselected = refusal(lambda: _inputs(milestone, ref, "draft", task_kind="semantic_mapping"))
    assert (unselected.kind, unselected.code) == ("invalid", "milestone_role_unselected")


def test_a_role_with_an_undecided_threshold_is_not_run_while_another_role_is(
    milestone: m.MilestoneWorld,
) -> None:
    body = milestone.body()
    body["thresholds"][0]["value"] = None
    state = milestone.author(body)
    assert state.lifecycle == "draft"
    ref = dict(state.head.ref)
    blocked = refusal(lambda: _inputs(milestone, ref, "draft"))
    assert (blocked.kind, blocked.code, blocked.pointer) == (
        "conflict", "milestone_blocked:threshold_undefined", "/thresholds/0/value",
    )  # fmt: skip
    # The first business evaluation needs no other role's result or decision.
    assert _inputs(milestone, ref, "business").role == "business"


def test_unconfirmed_outside_references_block_every_role_run() -> None:
    world = m.milestone_world(references=False)
    ref = dict(world.author(world.body()).head.ref)
    for role in m.ROLES:
        found = refusal(lambda role=role: _inputs(world, ref, role))
        assert (found.kind, found.code, found.pointer) == (
            "conflict", "milestone_blocked:reference_unchecked", "/scope/source_refs/0",
        )  # fmt: skip


def test_only_the_exact_current_protocol_is_run(milestone: m.MilestoneWorld) -> None:
    first = dict(milestone.author(milestone.body()).head.ref)
    milestone.author(milestone.body(version="3", expected_previous=first))
    superseded = refusal(lambda: _inputs(milestone, first, "draft"))
    assert (superseded.kind, superseded.code) == ("conflict", "milestone_protocol_superseded")
    absent = refusal(lambda: _inputs(milestone, first | {"digest": "0" * 64}, "draft"))
    assert (absent.kind, absent.code) == ("absent", "milestone_protocol_unresolved")
    other = refusal(lambda: _inputs(milestone, first, "draft", tenant_id=s.OTHER))
    assert other.code == "milestone_protocol_unresolved"


def test_the_role_study_must_still_be_runnable(milestone: m.MilestoneWorld) -> None:
    """The role study's own currentness (``runnable_protocol``) is checked at the run."""
    chain = milestone.chains["draft"]
    expiring = s.fixture_protocol("A", chain)
    expiring["expires_at"] = (milestone.world.clock + timedelta(days=1)).isoformat()
    study = milestone.world.protocol(expiring)
    body = milestone.body()
    body["draft_study_ref"] = milestone.world.ref_of(study)
    ref = dict(milestone.author(body).head.ref)
    assert _inputs(milestone, ref, "draft").study_ref == study.head.ref
    late = milestone.world.clock + timedelta(days=2)
    found = refusal(lambda: _inputs(milestone, ref, "draft", now=late))
    assert (found.kind, found.code) == ("conflict", "protocol_expired")
