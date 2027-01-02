"""The closed native-handle documents against the pinned D201 schema examples (schema-only cases)
and the one validator over an extended registry (the plan, seed and attachment definitions are
not in the production registry, D-DATA02B-2)."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import (
    CommitRefusal,
    PendingChange,
    SubtypeValidators,
    decode_proposal,
)
from engine.codec import D201_CONTRACTS_SHA256, D201_SCHEMA_ID, VersionRef
from engine.native_handles import decode_plan, handle_body, handle_digest
from engine.native_handles.documents import BatchRef, attachment, subject_binding
from engine.native_handles.validator import _ACTIVE, _Slot
from engine.schemas import schema_validator
from tests.support.canonical_commits import accepted_proposal, d201_registry
from tests.support.native_handles import (
    d201_example,
    journey,
    native_trace,
    oracle_valid,
    registration_proposal,
    validator,
)

HANDLE, ATTACH = "SourceRecordHandleV2", "NativeHandleAttachment"
EXAMPLES = {0: HANDLE, 1: HANDLE, 2: "NativeHandlePlan", 3: "CanonicalChangeProposal",
            4: "CommitGroupReceipt", 5: ATTACH, 6: ATTACH, 19: HANDLE, 20: HANDLE}  # fmt: skip
STRICTER = {"native_key_fields=[]", "native_key_values=[]"}
REGISTERED = {"SourceRecordHandleV2", "CanonicalChangeProposal", "CommitGroupReceipt"}


def plan_ref() -> VersionRef:
    return VersionRef.from_json(d201_registry(1)["artifact"])


def derive_binding() -> dict[str, Any]:
    binding: dict[str, Any] = d201_example(0)["instance"]["policy_binding"]
    return binding


@pytest.mark.parametrize("index", sorted(EXAMPLES))
def test_each_schema_example_has_its_declared_validity(index: int) -> None:
    """schema_examples/0-6, 19, 20 (schema-only): the oracle agrees with each example's declared
    ``schema_valid``; the production validator does too for the registered definitions."""
    example = d201_example(index)
    assert example["definition"] == EXAMPLES[index]
    assert oracle_valid(example["instance"], example["definition"]) is example["schema_valid"]
    if example["definition"] in REGISTERED:
        result = schema_validator().validate(
            example["instance"], D201_SCHEMA_ID, f"/$defs/{example['definition']}", version="1",
            digest=D201_CONTRACTS_SHA256,
        )  # fmt: skip
        assert result.valid is example["schema_valid"]


def test_the_final_handle_bodies_are_schema_examples_0_and_1() -> None:
    """The writer's body of each plan seed at its cut, with the trace's clock and derive binding, is
    exactly schema example 0/1, and its native-handle/1 digest is the trace's body hash."""
    plan = decode_plan(d201_registry(1), plan_ref())
    trace = native_trace()["validated_record_rows"]
    for seed, cut, index, row in zip(plan.seeds, (("A", 1), ("B", 1)), (0, 1), trace, strict=True):
        body = handle_body(seed, cut, "2026-11-12T12:14:45Z", derive_binding())
        assert body == d201_example(index)["instance"] == row["body"]
        assert handle_digest(body) == row["body_sha256"]


def test_the_plan_decodes_schema_example_2() -> None:
    example = d201_example(2)["instance"]
    plan = decode_plan(example, VersionRef.from_json(example["artifact"]))
    assert [s.handle_id for s in plan.seeds] == [
        "source-record-permit-0007", "source-record-licence-L001",
    ]  # fmt: skip
    assert [s.body() for s in plan.seeds] == example["seeds"]
    assert plan.seeds[0].occurrence == (
        "synthetic-resource", "epoch-a", "synthetic-publisher:permits", "Permit", ["record_id"],
        ["0007"], "documented-native-frame-1",
    )  # fmt: skip


def test_a_false_f2_observation_and_a_cut_zero_are_refused() -> None:
    """schema_examples/19 (an F2 observation kind) and /20 (created_commit sequence 0)."""
    false_f2 = d201_example(19)["instance"]
    seed = {k: v for k, v in false_f2.items()
            if k not in ("kind", "created_commit", "created_at", "policy_binding")}  # fmt: skip
    with pytest.raises(CommitRefusal) as error:
        decode_plan({"seeds": [seed], "artifact": plan_ref().to_json()}, plan_ref())
    assert error.value.code == "plan_shape"
    plan = decode_plan(d201_registry(1), plan_ref())
    with pytest.raises(CommitRefusal) as zero:
        handle_body(plan.seeds[0], ("A", 0), "2026-11-12T12:14:45Z", derive_binding())
    assert zero.value.code == "handle_invalid"
    assert any(p.endswith("/created_commit/sequence") for p in zero.value.pointers)


def test_the_registration_command_and_its_receipt_decode() -> None:
    """schema_examples/3 decodes through the kernel as a native registration; /4 is its receipt."""
    proposal = decode_proposal(registration_proposal())
    assert proposal.requested_operation == "native_handle_registration"
    assert proposal.references["proposed_content_manifest"].kind == "NativeHandlePlan"
    assert [p.job_id for p in proposal.participants] == ["native-job-A", "native-job-B"]
    receipt = d201_example(4)["instance"]
    assert receipt == native_trace()["handle_group"]


def test_the_attachments_are_schema_examples_5_and_6() -> None:
    for index, cut in ((5, ("A", 1)), (6, ("B", 1))):
        example = d201_example(index)["instance"]
        batch = example["batch_ref"]
        built = attachment(
            handle_id=example["handle_id"], handle_owner=example["handle_owner"],
            observation_id=example["observation_ref"]["id"],
            batch=BatchRef(batch["id"], batch["evidence_locator"]), adapter_id=None, cut=cut,
            binding=derive_binding(),
        )  # fmt: skip
        assert {k: v for k, v in built.items() if k != "artifact"} == {
            k: v for k, v in example.items() if k != "artifact"
        }
        assert oracle_valid(built, "NativeHandleAttachment")


def test_the_observation_subject_bindings_are_the_traces() -> None:
    plan = decode_plan(d201_registry(1), plan_ref())
    rows = native_trace()["observation_subject_rows"]
    grains = (journey("primary_native_observation")["grain"],
              journey("complementary_native_observation")["grain"])  # fmt: skip
    for seed, row, grain in zip(plan.seeds, rows, grains, strict=True):
        assert subject_binding(seed.observations[0], seed, grain, seed.record_kind) == row
    missing = copy.deepcopy(d201_registry(1))
    seed0 = missing["seeds"][0]
    seed0.update(native_key_fields=[], native_key_values=[], continuity="missing_key")
    decoded = decode_plan(missing, plan_ref()).seeds[0]
    assert subject_binding("native-v2-1", decoded, "row", "Permit") is None


def _decoder_accepts(plan: dict[str, Any]) -> bool:
    try:
        decoded = decode_plan(plan, plan_ref())
        for seed in decoded.seeds:
            handle_body(seed, ("A", 1), "2026-11-12T12:14:45Z", derive_binding())
    except CommitRefusal:
        return False
    return True


def _mutations() -> list[tuple[str, dict[str, Any]]]:
    base = d201_registry(1)
    found: list[tuple[str, dict[str, Any]]] = []
    for member in list(base["seeds"][0]):
        dropped = copy.deepcopy(base)
        del dropped["seeds"][0][member]
        found.append((f"drop {member}", dropped))
        for value in (None, 7, "", [], {}):
            wrong = copy.deepcopy(base)
            wrong["seeds"][0][member] = value
            found.append((f"{member}={value!r}", wrong))
    extra = copy.deepcopy(base)
    extra["seeds"][0]["canonical_identity"] = "entity-1"
    found += [("extra member", extra), ("no seeds", {**copy.deepcopy(base), "seeds": []})]
    for name, value in (("continuity", "entity"), ("canonical_semantics", "mapping")):
        changed = copy.deepcopy(base)
        changed["seeds"][0][name] = value
        found.append((f"{name}={value}", changed))
    long_id = copy.deepcopy(base)
    long_id["seeds"][0]["namespace"] = "n" * 513
    found.append(("id over 512", long_id))
    return found


@pytest.mark.parametrize(("name", "plan"), _mutations(), ids=lambda v: v if type(v) is str else "")
def test_the_closed_decoder_agrees_with_the_one_validator(name: str, plan: dict[str, Any]) -> None:
    """Every single mutation of the registry plan is refused by the decoder exactly when the
    oracle refuses it, except where the decoder is stricter on a semantic rule the schema cannot
    state (one value per key field), which the oracle accepts and the decoder refuses."""
    if name in STRICTER:
        assert oracle_valid(plan, "NativeHandlePlan") and not _decoder_accepts(plan), name
        return
    assert _decoder_accepts(plan) is oracle_valid(plan, "NativeHandlePlan"), name


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda s: s.update(native_key_values=[]), "native_key_arity"),
        (lambda s: s.update(native_key_fields=[], native_key_values=[]), "native_key_missing"),
        (lambda s: s["observation_refs"].append(copy.deepcopy(s["observation_refs"][0])),
         "observation_repeated"),
        (lambda s: s["accepted_batch_refs"].append(copy.deepcopy(s["accepted_batch_refs"][0])),
         "batch_repeated"),
    ],
)  # fmt: skip
def test_the_decoder_keeps_the_semantic_rules_the_schema_cannot(change: Any, code: str) -> None:
    plan = d201_registry(1)
    change(plan["seeds"][0])
    with pytest.raises(CommitRefusal) as error:
        decode_plan(plan, plan_ref())
    assert error.value.code == code


def test_two_seeds_of_one_tuple_or_one_id_are_refused() -> None:
    plan = d201_registry(1)
    twin = copy.deepcopy(plan["seeds"][0])
    twin["id"] = "permit-twin"
    with pytest.raises(CommitRefusal) as tuple_error:
        decode_plan({**plan, "seeds": [plan["seeds"][0], twin]}, plan_ref())
    assert tuple_error.value.code == "tuple_collision"
    same = copy.deepcopy(plan["seeds"][1])
    same["id"] = plan["seeds"][0]["id"]
    with pytest.raises(CommitRefusal) as id_error:
        decode_plan({**plan, "seeds": [plan["seeds"][0], same]}, plan_ref())
    assert id_error.value.code == "handle_repeated"


def test_a_plan_whose_own_artifact_is_not_its_reference_is_refused() -> None:
    plan = d201_registry(1)
    other = VersionRef("NativeHandlePlan", "handle-plan-1", "2", plan["artifact"]["digest"])
    with pytest.raises(CommitRefusal):
        decode_plan(plan, other)
    with pytest.raises(CommitRefusal) as error:
        decode_plan(None, plan_ref())
    assert error.value.code == "plan_unavailable"


def test_the_validator_refuses_outside_the_native_owners_registration() -> None:
    proposal = decode_proposal(registration_proposal())
    change = PendingChange(proposal, {}, (), "t1", datetime.now(UTC))
    with pytest.raises(CommitRefusal) as outside:
        validator().validate(None, change)
    assert outside.value.code == "native_registration_owner_required"
    token = _ACTIVE.set(_Slot("0" * 64))  # another proposal's registration
    try:
        with pytest.raises(CommitRefusal) as other:
            validator().validate(None, change)
    finally:
        _ACTIVE.reset(token)
    assert other.value.code == "native_registration_owner_required"


def test_the_subtype_is_dispatched_for_native_handle_plans_only() -> None:
    registry = SubtypeValidators().with_validator(validator())
    identity = registry.dispatch(decode_proposal(registration_proposal())).identity
    assert identity.manifest_kinds == {"NativeHandlePlan"}
    assert identity.operations == {"native_handle_registration"}
    assert identity.required_acts == {"derive", "store"}
    semantic = accepted_proposal()  # a ContentManifest initial acceptance, same validator ref
    with pytest.raises(CommitRefusal) as error:
        registry.dispatch(decode_proposal(semantic))
    assert error.value.code == "subtype_unsupported"
