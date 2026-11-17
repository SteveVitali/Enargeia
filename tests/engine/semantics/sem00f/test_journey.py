"""Static journey integrity: the full original recipe plus typed checks (AC1, AC2).

Every rejection is checked two ways: the library reports the named guard (all problems are
collected, so the guard is shown to fire on its own, not only behind an earlier digest
failure), and the original recipe executed from the pinned source agrees whenever it covers the
case. Mutations are made on fresh copies; the adopted fixture is never edited.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from engine.foundation.fund02.producers import fixture_python_json_ascii_sha256
from engine.semantics.sem00f import FixtureIntegrityError, journey_problems, validate_journey

Recipe = Callable[[Any], dict[str, Any]]
Mutation = Callable[[Any], None]


def art(j: Any, ident: str) -> Any:
    return next(row["instance"] for row in j["artifacts"] if row["id"] == ident)


def reg(j: Any, ident: str) -> Any:
    return next(record for record in j["scenario_registry"] if record["id"] == ident)


def reseal(j: Any, ident: str) -> None:
    """Recompute one artifact's own digest after a body change (its referrers keep the old)."""
    instance = art(j, ident)
    subject = copy.deepcopy(instance)
    del subject["artifact"]["digest"]
    instance["artifact"]["digest"] = fixture_python_json_ascii_sha256(subject)


def codes(j: Any) -> set[str]:
    return {p.code for p in journey_problems(j)[0]}


def test_adopted_journey_passes_and_agrees_with_the_original_recipe(
    journey: Any, recipe: Recipe
) -> None:
    report = validate_journey(journey)
    assert report.recipe_result() == recipe(journey)
    # The source's own recorded deep-walk readout (consistency_check.deep_walk) is reproduced.
    assert report.recipe_result() == journey["consistency_check"]["deep_walk"]
    assert sum(report.ref_forms.values()) == report.versioned_ref_occurrences
    assert set(report.ref_forms) == {
        "C202.ArtifactRef",
        "C201.Ref",
        "Port_D201_VersionRef",
        "registry-envelope",
    }
    assert report.native_ref_occurrences and report.evidence_ref_occurrences


def _locator_conflict(j: Any) -> None:
    j["expected_emission"]["proposals"][1]["support"][0]["locator_ref"]["id"] = (
        "native-v2-1-locator-status"
    )


def _packet_before_capture(j: Any) -> None:
    j["native_ready_packet"]["envelope"]["recorded_at"] = "2026-11-12T11:59:00Z"


def _capture_after_acceptance(j: Any) -> None:
    j["primary_native_observation"]["observation_clock"]["lower"] = "2026-11-12T12:01:30Z"


def _unsupported_claim(j: Any) -> None:
    art(j, "permit-profile-1")["claims"][0]["support"][0]["locator"] = "/content/absent"


def _derive_denied(j: Any) -> None:
    j["execution_request"]["current_policy_binding"]["f1_evaluation"]["result"] = "deny"


def _stale_generation(j: Any) -> None:
    j["execution_request"]["current_control_generation"] -= 1


def _changed_program(j: Any) -> None:
    body = art(j, "program-1")
    key = next(k for k, v in body.items() if isinstance(v, str) and k != "artifact")
    body[key] = body[key] + " (changed after compile)"
    reseal(j, "program-1")


# The seven mutation readouts recorded in the source (/x_review_journey/consistency_check).
SOURCE_READOUTS: list[tuple[str, Mutation, str]] = [
    ("locator_identity_conflict", _locator_conflict, "ref-digest"),
    ("packet_before_capture", _packet_before_capture, "clock-order"),
    ("capture_after_acceptance", _capture_after_acceptance, "clock-order"),
    ("unsupported_claim_evidence", _unsupported_claim, "empty-source-definition"),
    ("current_derive_denied", _derive_denied, "act-scope"),
    ("stale_control_generation", _stale_generation, "control-generation"),
    ("changed_interpreted_program", _changed_program, "ref-digest"),
]


@pytest.mark.parametrize(("name", "mutate", "code"), SOURCE_READOUTS, ids=lambda x: x)
def test_source_mutation_readouts_are_rejected(
    name: str, mutate: Mutation, code: str, journey: Any, recipe: Recipe
) -> None:
    assert {r["id"] for r in journey["consistency_check"]["mutation_readouts"]} == {
        n for n, _, _ in SOURCE_READOUTS
    }
    mutate(journey)
    assert code in codes(journey)
    with pytest.raises(FixtureIntegrityError):
        validate_journey(journey)
    with pytest.raises((AssertionError, KeyError)):
        recipe(journey)


def _corrupt_artifact(j: Any) -> None:
    art(j, "preserve-native")["artifact"]["version"] = "1"
    j["artifacts"][5]["instance"]["purpose"] = "tampered"


def _corrupt_registry(j: Any) -> None:
    reg(j, "permit-row-capture")["body"]["resource"] = "other-resource"


def _ref(j: Any) -> Any:
    return j["execution_request"]["activation_ref"]


def _wrong_kind(j: Any) -> None:
    _ref(j)["kind"] = "PromotionDecision"


def _wrong_version(j: Any) -> None:
    _ref(j)["version"] = "2"


def _wrong_digest(j: Any) -> None:
    _ref(j)["digest"] = "0" * 64


def _wrong_schema_version(j: Any) -> None:
    _ref(j)["schema_version"] = "2"


def _unresolved(j: Any) -> None:
    _ref(j)["id"] = "activation-9"


def _duplicate_artifact(j: Any) -> None:
    j["artifacts"].append(copy.deepcopy(j["artifacts"][3]))


def _id_in_both(j: Any) -> None:
    j["scenario_registry"][0]["id"] = j["artifacts"][0]["id"]


def _missing_node(j: Any) -> None:
    del j["primary_native_batch"]


def _missing_artifact(j: Any) -> None:
    j["artifacts"] = [row for row in j["artifacts"] if row["id"] != "activation-1"]


def _placeholder(j: Any) -> None:
    j["execution_request"]["mode"] = "synthetic_fixture"


def _bad_c201_subject(j: Any) -> None:
    j["native_ready_packet"]["envelope"]["retention_ref"]["digest"]["subject"] = "bytes"


def _split_c201_subject(j: Any) -> None:
    j["native_ready_packet"]["envelope"]["retention_ref"]["digest"]["subject"] = "schema"


def _uppercase_hex(j: Any) -> None:
    _ref(j)["digest"] = _ref(j)["digest"].upper()


def _native_kind(j: Any) -> None:
    j["expected_emission"]["proposals"][0]["support"][0]["observation_ref"]["kind"] = (
        "C201.NativeAcceptedBatchV2"
    )


def _native_owner(j: Any) -> None:
    j["execution_request"]["native_batch_refs"][0]["contract_owner"] = "F1.UseEvaluation"


def _evidence_ref(j: Any) -> None:
    j["native_ready_packet"]["envelope"]["input_refs"][0]["id"] = "unadmitted-capture"


def _registered_copy(j: Any) -> None:
    j["primary_native_batch"]["run_id"] = "another-run"


def _sidecar(j: Any) -> None:
    j["native_acceptance_sidecars"][0]["acceptance_decision_ref"] = "licence-native-accept-1"


def _authority_in_manifest(j: Any) -> None:
    manifest = art(j, "dependency-closure-1")
    manifest["entries"].append({"ref": {"id": "semantic-execution-use"}})


def _clock_format(j: Any) -> None:
    j["scenario_events"][0]["at"] = "2026-11-12 11:50:00"


def _event_order(j: Any) -> None:
    j["scenario_events"][0]["at"] = "2026-11-12T12:30:00Z"


def _truth_class(j: Any) -> None:
    j["artifacts"][0]["evidence_class"] = "observed_production"


def _runtime_authority(j: Any) -> None:
    descriptor = next(r for r in j["artifacts"] if r["schema_def"] == "ArtifactDescriptor")
    descriptor["instance"]["runtime_authority"] = True


def _policy_epoch(j: Any) -> None:
    reg(j, "semantic-author-use-binding")["body"]["current_policy_epoch_at_gate"] = 4


def _f1_act(j: Any) -> None:
    j["execution_request"]["current_policy_binding"]["gate_act"] = "extract"


def _replay_time(j: Any) -> None:
    j["primary_native_observation"]["observation_clock"]["lower"] = "2026-11-12T14:00:00Z"


def _preload(j: Any) -> None:
    j["execution_request"]["program_ref"] = {
        "id": "preserve-permit",
        "version": "1",
        "kind": "NativePreservationProfile",
        "schema_version": "1",
        "digest": reg(j, "preserve-permit")["digest"],
    }


def _rule_body(j: Any) -> None:
    art(j, "preserve-native")["body"]["changed_under_activation"] = True
    reseal(j, "preserve-native")


def _manifest_entry(j: Any) -> None:
    entry = next(e for e in art(j, "dependency-closure-1")["entries"] if "digest" in e["ref"])
    entry["ref"]["digest"] = "1" * 64


def _activation_epoch(j: Any) -> None:
    art(j, "activation-1")["policy_epoch"] = 4
    reseal(j, "activation-1")


def _knowledge_commit(j: Any) -> None:
    j["expected_emission"]["proposals"][0]["knowledge_commit"] = "commit-1"


def _support_selector(j: Any) -> None:
    j["expected_emission"]["proposals"][0]["support"][0]["selector"] = "/fields/record_id"


def _outside_view(j: Any) -> None:
    support = art(j, "permit-profile-1")["claims"][0]["support"][0]
    support["capture_ref"]["id"] = "licence-codebook-capture"


def _receipt(j: Any) -> None:
    reg(j, "permit-semantic-receipt")["body"]["packet_id"] = "native-ready-licence-packet-1"


def _packet_body(j: Any) -> None:
    j["native_ready_packet"]["policy_epoch"] = 4


def _validity(j: Any) -> None:
    reg(j, "semantic-author-use-binding")["body"]["f1_evaluation"]["evaluated_at"] = (
        "2026-11-14T00:00:00Z"
    )


def _membership(j: Any) -> None:
    j["primary_native_batch"]["observation_refs"] = ["native-licence-v2-1"]


def _extract_act(j: Any) -> None:
    j["primary_native_observation"]["policy_binding"]["gate_act"] = "derive"


def _missing_binding(j: Any) -> None:
    del j["execution_request"]["current_policy_binding"]


# (case, mutation, expected guard code, whether the original recipe also rejects it)
CASES: list[tuple[str, Mutation, str, bool]] = [
    ("corrupted artifact body", _corrupt_artifact, "artifact-digest", True),
    ("corrupted registry body", _corrupt_registry, "registry-digest", True),
    ("wrong ref kind", _wrong_kind, "ref-type-version", True),
    ("wrong ref version", _wrong_version, "ref-type-version", True),
    ("wrong ref digest", _wrong_digest, "ref-digest", True),
    ("wrong ref schema_version", _wrong_schema_version, "ref-schema-version", False),
    ("unresolved ref", _unresolved, "unresolved-ref", True),
    ("duplicated artifact id (recipe dict collapses it)", _duplicate_artifact,
     "duplicate-identity", False),
    ("id names an artifact and a registry body", _id_in_both, "duplicate-identity", True),
    ("missing fixture node", _missing_node, "missing-node", True),
    ("missing artifact", _missing_artifact, "unresolved-ref", True),
    ("misplaced placeholder", _placeholder, "placeholder", True),
    ("C201 digest subject outside enum", _bad_c201_subject, "typed-ref", False),
    ("one C201 identity with two subjects", _split_c201_subject, "c201-subject", False),
    ("uppercase hex digest", _uppercase_hex, "typed-ref", True),
    ("native ref of the wrong kind", _native_kind, "native-ref", False),
    ("native batch ref of the wrong owner", _native_owner, "native-ref", False),
    ("evidence ref to an unregistered capture", _evidence_ref, "evidence-ref", False),
    ("journey copy differs from registered body", _registered_copy, "registered-copy", False),
    ("sidecar binds another decision", _sidecar, "sidecar-binding", False),
    ("current authority as compiled dependency", _authority_in_manifest,
     "current-authority-in-manifest", True),
    ("non-RFC3339 instant", _clock_format, "clock-format", False),
    ("events out of order", _event_order, "event-order", True),
    ("artifact claims a non-synthetic evidence class", _truth_class, "evidence-class", False),
    ("descriptor claims runtime authority", _runtime_authority, "runtime-authority", True),
    ("binding epoch differs", _policy_epoch, "policy-epoch", True),
    ("R1-f1act gate act differs from F1 act", _f1_act, "act-scope", True),
    ("R1-time replay rewrites capture time", _replay_time, "clock-order", True),
    ("R1-preload preservation profile as program", _preload, "program-chain", True),
    ("R1-rule rule body changed under activation", _rule_body, "ref-digest", True),
    ("R1-dependency manifest entry changed", _manifest_entry, "ref-digest", True),
    ("R1-authority activation epoch changed", _activation_epoch, "act-scope", True),
    ("emission invents a knowledge commit", _knowledge_commit, "emission-binding", True),
    ("support selector differs from locator", _support_selector, "support-locator", True),
    ("claim support outside the admitted view", _outside_view, "claim-outside-view", True),
    ("receipt binds another packet", _receipt, "receipt-binding", True),
    ("packet changed under its fingerprint", _packet_body, "packet-fingerprint", True),
    ("evaluation outside its validity", _validity, "validity-window", True),
    ("observation not in its batch", _membership, "native-membership", True),
    ("native capture bound to a non-extract act", _extract_act, "act-scope", True),
    ("missing nested node", _missing_binding, "missing-node", True),
]  # fmt: skip


@pytest.mark.parametrize(("case", "mutate", "code", "recipe_rejects"), CASES, ids=lambda x: x)
def test_each_guard_rejects_its_mutation(
    case: str, mutate: Mutation, code: str, recipe_rejects: bool, journey: Any, recipe: Recipe
) -> None:
    mutate(journey)
    found = codes(journey)
    assert code in found, (case, found)
    with pytest.raises(FixtureIntegrityError) as exc:
        validate_journey(journey)
    assert code in exc.value.codes
    if recipe_rejects:
        with pytest.raises((AssertionError, KeyError, StopIteration)):
            recipe(journey)


def test_duplicate_identity_is_invisible_to_the_recipe(journey: Any, recipe: Recipe) -> None:
    _duplicate_artifact(journey)
    assert recipe(journey)["status"] == "PASS"  # why the library adds its own guard
    assert "duplicate-identity" in codes(journey)


def test_problems_are_collected_not_first_only(journey: Any) -> None:
    _stale_generation(journey)
    _placeholder(journey)
    _receipt(journey)
    assert {"control-generation", "placeholder", "receipt-binding"} <= codes(journey)


def test_a_non_object_journey_is_a_missing_node() -> None:
    assert codes([]) == {"missing-node"}
