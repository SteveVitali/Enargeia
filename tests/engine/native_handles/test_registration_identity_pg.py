"""One native identity per accepted observation and per native tuple, refusals that name their
actual cause, observation reads bounded to the change's scopes, the exclusive installation, the
attachments' producer provenance, the replay's plan order and the single-field validator rules
(ADR-168). Every refusal leaves nothing behind. Synthetic fixture state only."""

from __future__ import annotations

import copy
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal, SubtypeValidators, ValidatorIdentity
from engine.codec import D201_SCHEMA_ID, VersionRef
from engine.native_handles import OPERATION, install_validator, registration, registry
from engine.native_handles.documents import attachment_id
from tests.support.canonical_commits import TrustedHandler, d201_registry
from tests.support.native_handles import (
    NativeWorld,
    accept,
    legacy_handle,
    native_proposal,
    permit_observation,
    registration_proposal,
    sealed,
    seeds,
    validator,
)

pytestmark = pytest.mark.pg

PERMIT = "source-record-permit-0007"
LATER_HEAD = {"scope_id": "A", "kind": "scope_manifest", "object_id": "A",
              "version": "native-registration-1"}  # fmt: skip


def refused(world: NativeWorld, proposal: dict[str, Any] | None = None) -> CommitRefusal:
    before = world.native_counts()
    with pytest.raises(CommitRefusal) as error:
        accept(world, proposal)
    assert world.native_counts() == before
    return error.value


def later(world: NativeWorld, seed: dict[str, Any], name: str, revision: int) -> dict[str, Any]:
    """A registration owning ``A`` after ``revision`` earlier registrations (reading ``B`` at 1)."""
    return native_proposal(
        world, [seed], name=name, owning=["A"], read=["A", "B"],
        vector=[("A", revision), ("B", 1)], heads=[{**LATER_HEAD, "revision": revision}],
        new_handles=[seed["id"]],
    )  # fmt: skip


# --- R4: an accepted observation is the subject of one native identity -----------------------


@pytest.mark.parametrize(
    ("member", "value"),
    [("occurrence_discriminator", "another-frame"), ("record_kind", "License")],
)
def test_an_observation_registered_under_one_identity_is_refused_for_another(
    native_world: NativeWorld, member: str, value: str
) -> None:
    """The permit observation is the first handle's subject; a later plan that cites it for a
    second identity (another discriminator, another record kind) is refused, never forked."""
    accept(native_world)
    fork = seeds()[0]
    fork["id"], fork[member] = "forked-identity", value
    error = refused(native_world, later(native_world, fork, "fork", 1))
    assert (error.code, error.disposition) == ("observation_registered", "conflict")
    assert "native-v2-1" in str(error) and PERMIT not in str(error)


def test_one_plan_citing_one_observation_for_two_identities_is_refused(
    native_world: NativeWorld,
) -> None:
    fork = seeds()[0]
    fork["id"], fork["occurrence_discriminator"] = "fork-in-plan", "another-frame"
    body = native_proposal(
        native_world, [seeds()[0], fork], name="fork-plan", owning=["A"], read=["A"],
        vector=[("A", 0)],
        batches=[{"contract_owner": "C201.NativeAcceptedBatchV2", "id": "native-batch-v2-1",
                  "evidence_locator": "synthetic://native-batch-v2-1"}],
    )  # fmt: skip
    assert refused(native_world, body).code == "observation_repeated"


def test_an_observation_bound_only_as_a_subject_is_also_held(native_world: NativeWorld) -> None:
    """An observation subject-bound to a legacy handle (no attachment row) holds it too."""
    legacy_handle(native_world, "legacy-holder", {**seeds()[0], "occurrence_discriminator": "x"})
    native_world.x(
        "INSERT INTO engine_p2.source_subject VALUES ('legacy-holder', 'Permit', '1', 'x')"
    )
    native_world.x(
        "INSERT INTO engine_p2.observation_subject VALUES ('native-v2-1', 'legacy-holder',"
        " %s::jsonb)",
        '{"observation_id": "native-v2-1", "basis": "source_described_only",'
        ' "source_subject": {"kind": "source_record", "id": "legacy-holder"}}',
    )
    body = native_proposal(
        native_world, seeds(), name="subject-held", owning=["A", "B"], vector=[("A", 1), ("B", 0)]
    )
    assert refused(native_world, body).code == "observation_registered"


# --- R6: only the unique tuple is a tuple collision ------------------------------------------


@pytest.mark.parametrize("scope", ["A", "B"])
def test_a_held_attachment_identity_is_refused_as_what_it_is(
    native_world: NativeWorld, scope: str
) -> None:
    """A pre-staged artifact holding the attachment identity (the key is global: any scope) is
    ``attachment_identity_held``, not a tuple collision: no tuple is held."""
    ident = attachment_id(PERMIT, "native-v2-1", "native-batch-v2-1")
    native_world.stage(sealed("NativeHandleAttachment", ident, {"squat": True}), scope,
                       D201_SCHEMA_ID)  # fmt: skip
    assert native_world.count("g2_contract.native_occurrence") == 0
    error = refused(native_world)
    assert (error.code, error.disposition) == ("attachment_identity_held", "conflict")


def test_a_held_attachment_identity_at_the_write_is_the_database_error_it_is(
    native_world: NativeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Taken between the validator's read and the write, the artifact key's unique violation
    propagates as itself (never typed as a tuple collision) and the savepoint leaves nothing."""
    ident = attachment_id(PERMIT, "native-v2-1", "native-batch-v2-1")
    native_world.stage(sealed("NativeHandleAttachment", ident, {"squat": True}), "B",
                       D201_SCHEMA_ID)  # fmt: skip
    monkeypatch.setattr(registry, "artifact_held", lambda *args: False)
    before = native_world.native_counts()
    with pytest.raises(psycopg.errors.UniqueViolation) as error:
        accept(native_world)
    assert error.value.diag.table_name == "artifact_version"
    assert native_world.native_counts() == before


def test_a_held_handle_storage_id_is_refused_as_what_it_is(
    native_world: NativeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    native_world.x(
        "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id, version_key,"
        " storage_revision, tenant_id, scope_id, knowledge_sequence, body, body_sha256,"
        " validator_contract_sha256, validated_at, retention_disposition_ref)"
        " SELECT 'source-record-handle:' || %s, record_type, 'squat', version_key, 0, tenant_id,"
        " scope_id, knowledge_sequence, body, body_sha256, validator_contract_sha256,"
        " validated_at, retention_disposition_ref FROM g2_contract.validated_record"
        " WHERE storage_id = 'vr-retention'",
        PERMIT,
    )
    assert refused(native_world).code == "handle_storage_held"
    monkeypatch.setattr(registry, "storage_held", lambda *args: False)
    with pytest.raises(psycopg.errors.UniqueViolation) as error:
        accept(native_world)
    assert error.value.diag.table_name == "validated_record"


def test_an_identity_taken_at_the_write_is_a_handle_id_collision(
    native_world: NativeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A competing registration took the handle id (with another tuple) between the read and the
    write: the occurrence's primary key, typed as the identity collision it is."""
    legacy_handle(native_world, PERMIT, {**seeds()[0], "occurrence_discriminator": "elsewhere"})
    monkeypatch.setattr(registry, "occurrence_of_id", lambda conn, handle: None)
    error = refused(native_world)
    assert (error.code, error.disposition) == ("handle_id_collision", "conflict")


# --- R7: observation reads bounded to the change's scopes -------------------------------------


def test_an_observation_stored_outside_the_readable_scopes_answers_as_absent(
    native_world: NativeWorld,
) -> None:
    native_world.x(
        "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
        " review_at) VALUES ('Z', 0, 'basis', now())"
    )
    native_world.x(
        "UPDATE engine_p2.object_representation SET scope_id = 'Z'"
        " WHERE object_id = 'object-native-v2-1'"
    )
    native_world.x(
        "UPDATE engine_p2.native_observation SET scope_id = 'Z'"
        " WHERE observation_id = 'native-v2-1'"
    )
    assert refused(native_world).code == "native_member_absent"


# --- R2: the operation is reserved to the native validator -----------------------------------


def rogue() -> TrustedHandler:
    record = {k: v for k, v in d201_registry(4).items() if k != "artifact"}
    ref = VersionRef.from_json(sealed("Validator", "validator-rogue", record)["artifact"])
    identity = ValidatorIdentity(
        ref, frozenset({"NativeHandlePlan"}), frozenset({OPERATION}), frozenset({"derive", "store"})
    )
    return TrustedHandler(identity=identity)


def test_a_second_validator_declaring_the_operation_is_refused_at_installation() -> None:
    installed = install_validator(SubtypeValidators(), validator())
    assert dict(installed.reserved) == {
        OPERATION: (validator().identity.validator.kind, validator().identity.validator.id)
    }
    with pytest.raises(ValueError, match="reserved"):
        installed.with_validator(rogue())
    with pytest.raises(ValueError, match="already declared"):
        install_validator(SubtypeValidators().with_validator(rogue()), validator())


def test_the_registration_installs_its_validator_exclusively(
    native_world: NativeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    used: list[SubtypeValidators] = []
    real = registration.install_validator

    def spy(validators: SubtypeValidators, chosen: Any) -> SubtypeValidators:
        used.append(real(validators, chosen))
        return used[-1]

    monkeypatch.setattr(registration, "install_validator", spy)
    accept(native_world)
    assert [OPERATION in u.reserved for u in used] == [True]


# --- R3: attachments through the kernel's artifact store, with provenance ---------------------


def test_attachment_artifacts_record_the_native_owner_and_its_validator(
    native_world: NativeWorld,
) -> None:
    accept(native_world)
    rows = native_world.conn.execute(
        b"SELECT v.producer, v.producer_ref, v.schema_uri, v.schema_version"
        b" FROM engine_p2.native_handle_attachment a JOIN engine_p2.artifact_version v"
        b" ON v.scope_id = a.scope_id AND v.kind = a.artifact_kind"
        b" AND v.artifact_id = a.attachment_id AND v.version = a.version ORDER BY a.scope_id"
    ).fetchall()
    expected = validator().identity.validator.to_json()
    assert [tuple(r) for r in rows] == [("native handles", expected, D201_SCHEMA_ID, "1")] * 2


# --- R8: a replay answers in the plan's order ------------------------------------------------


def test_a_replay_returns_the_handles_in_the_original_plan_order(
    native_world: NativeWorld,
) -> None:
    zed = permit_observation(native_world, "native-v2-9", "native-batch-v2-9", "0009")
    zed["id"] = "zzz-handle"
    aaa = seeds()[0]
    aaa["id"] = "aaa-handle"
    body = native_proposal(native_world, [zed, aaa], name="order", owning=["A"], read=["A"],
                           vector=[("A", 0)])  # fmt: skip
    first = accept(native_world, copy.deepcopy(body))
    again = accept(native_world, copy.deepcopy(body))
    assert again.acceptance.replayed and not first.acceptance.replayed
    assert first.handles == (("zzz-handle", "A", 1, "new"), ("aaa-handle", "A", 1, "new"))
    assert again.handles == first.handles


# --- R9: two matching legacy intake adapters are ambiguous -----------------------------------


def adapter(world: NativeWorld, adapter_id: str, storage: str) -> None:
    world.x(
        "INSERT INTO engine_p2.native_intake_adapter VALUES (%s, 'native-v2-1', %s, %s::jsonb,"
        " %s, %s)",
        adapter_id, storage,
        f'{{"id": "{adapter_id}", "target_native_observation_id": "native-v2-1",'
        ' "changes_canonical_authority": "false"}',
        "0" * 63 + "9", "0" * 63 + "a",
    )  # fmt: skip


def legacy_proposal(world: NativeWorld, name: str) -> dict[str, Any]:
    return native_proposal(
        world, seeds(), name=name, owning=["A", "B"], vector=[("A", 1), ("B", 0)],
        new_handles=["source-record-licence-L001"],
    )  # fmt: skip


def test_two_matching_legacy_intake_adapters_are_refused(native_world: NativeWorld) -> None:
    storage = legacy_handle(native_world, PERMIT, seeds()[0])
    adapter(native_world, "adapter-one", storage)
    adapter(native_world, "adapter-two", storage)
    error = refused(native_world, legacy_proposal(native_world, "two-adapters"))
    assert (error.code, error.disposition) == ("legacy_adapter_ambiguous", "unavailable")


def test_a_legacy_attachment_without_an_adapter_records_none(native_world: NativeWorld) -> None:
    legacy_handle(native_world, PERMIT, seeds()[0])
    accept(native_world, legacy_proposal(native_world, "no-adapter"))
    assert native_world.value(
        "SELECT v.body->'adapter_ref' FROM engine_p2.native_handle_attachment a"
        " JOIN engine_p2.artifact_version v ON v.artifact_id = a.attachment_id"
        " WHERE a.source_record_id = %s", PERMIT,
    ) is None  # fmt: skip


# --- R10: single-field validator rules -------------------------------------------------------


def test_a_lineage_whose_observations_alone_differ_is_refused(native_world: NativeWorld) -> None:
    body = native_proposal(
        native_world, seeds(), name="lineage-observations", owning=["A", "B"],
        observation_ids=["native-v2-1"],
    )  # fmt: skip
    assert refused(native_world, body).code == "lineage_incomplete"


def test_a_store_binding_alone_not_naming_the_resource_is_refused(
    native_world: NativeWorld,
) -> None:
    body = registration_proposal()
    for binding in body["attempt"]["participants"][0]["current_policy_bindings"]:
        if binding["gate_act"] == "store":
            binding["f1_evaluation"]["request_scope"]["resource_versions"] = [
                {"id": "another-resource", "version": "1"}
            ]
    assert refused(native_world, body).code == "use_binding_scope"


@pytest.mark.parametrize("differs", ["registered_type", "identity_scope"])
def test_a_known_source_subject_that_differs_is_refused(
    native_world: NativeWorld, differs: str
) -> None:
    seed = seeds()[0]
    legacy_handle(native_world, PERMIT, seed)
    subject = {
        "registered_type": seed["record_kind"], "type_version": "1",
        "identity_scope": f"{seed['resource_ref']['id']}:{seed['resource_epoch']}",
    }  # fmt: skip
    subject[differs] = "License" if differs == "registered_type" else "another-resource:epoch"
    native_world.x(
        "INSERT INTO engine_p2.source_subject VALUES (%s, %s, %s, %s)", PERMIT,
        subject["registered_type"], subject["type_version"], subject["identity_scope"],
    )  # fmt: skip
    error = refused(native_world, legacy_proposal(native_world, "subject"))
    assert (error.code, error.disposition) == ("source_subject_differs", "conflict")


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("{namespace}", '"another-namespace"'),
        ("{resource_ref}", '{"id": "another-resource", "version": "1"}'),
        ("{resource_epoch}", '"another-epoch"'),
        ("{native_key_fields}", '["another_field"]'),
    ],
)
def test_one_observation_member_that_differs_from_the_seed_is_refused(
    native_world: NativeWorld, path: str, value: str
) -> None:
    native_world.x(
        "UPDATE engine_p2.native_observation SET body = jsonb_set(body, %s, %s::jsonb)"
        " WHERE observation_id = 'native-v2-1'",
        path, value,
    )  # fmt: skip
    assert refused(native_world).code == "observation_tuple"
