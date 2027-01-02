"""Registration refusals and the explicit legacy and subsequent-observation attachments.

Every refusal leaves nothing behind (the registration's own savepoint): no commit, handle,
occurrence, attachment, subject, outbox or artifact. Current authority (fence, cancellation,
policy epoch, use gate, expected heads) is the kernel's, judged again inside each registration.
Synthetic fixture state only.
"""

from __future__ import annotations

import copy
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import (
    CommitRefusal,
    HeadState,
    PendingChange,
    SubtypeValidators,
    accept_change,
    decode_proposal,
    resolve,
)
from engine.native_handles import HANDLE_RECORD_TYPE, LEGACY_RECORD_TYPE
from engine.native_handles.validator import _ACTIVE, _Slot
from tests.support.canonical_commits import RETENTION, TENANT, FixtureUse, gates
from tests.support.native_handles import (
    NativeWorld,
    accept,
    current_use_binding,
    journey,
    legacy_handle,
    native_proposal,
    refingerprint,
    registration_proposal,
    seeds,
    validator,
)

pytestmark = pytest.mark.pg


def refused(world: NativeWorld, proposal: dict[str, Any] | None = None, **options: Any) -> str:
    """The refusal code of a registration that must leave nothing behind."""
    before = world.native_counts()
    with pytest.raises(CommitRefusal) as error:
        accept(world, proposal, **options)
    assert world.native_counts() == before
    return error.value.code


def test_the_generic_commit_path_cannot_run_the_native_subtype(native_world: NativeWorld) -> None:
    """Installed in the one validator registry, the native subtype still refuses any caller but
    the native owner's registration: the generic path has no phase to write its handle rows."""
    before = native_world.native_counts()
    with pytest.raises(CommitRefusal) as error, native_world.conn.transaction():
        accept_change(
            native_world.conn, decode_proposal(registration_proposal()), tenant_id=TENANT,
            validators=SubtypeValidators().with_validator(validator()), gates=gates(),
            retention_ref=RETENTION,
        )  # fmt: skip
    assert error.value.code == "native_registration_owner_required"
    assert native_world.native_counts() == before


def test_native_only_registration_takes_no_semantic_activation(native_world: NativeWorld) -> None:
    body = registration_proposal()
    body["effect"]["activation_refs"] = [
        {"id": "activation-1", "version": "1", "kind": "ActivationBinding",
         "schema_version": "1", "digest": "c" * 64}
    ]  # fmt: skip
    assert refused(native_world, refingerprint(body)) == "activation_not_applicable"


@pytest.mark.parametrize(
    ("use", "code"),
    [
        (FixtureUse(denied={"native-handle-store"}), "use_denied"),
        (FixtureUse(denied={"native-handle-use"}), "use_denied"),
        (FixtureUse(unknown={"native-handle-store"}), "current_use_unknown"),
    ],
)
def test_current_derive_and_store_use_is_judged_at_the_act(
    native_world: NativeWorld, use: FixtureUse, code: str
) -> None:
    assert refused(native_world, use=use) == code


def test_both_current_derive_and_store_bindings_are_required(native_world: NativeWorld) -> None:
    body = registration_proposal()  # the attempt is outside the fingerprint
    for participant in body["attempt"]["participants"]:
        participant["current_policy_bindings"] = participant["current_policy_bindings"][:1]
    assert refused(native_world, body) == "use_binding_missing"


def test_the_current_use_binding_fixtures_register_and_bind_the_handle(
    native_world: NativeWorld,
) -> None:
    """current_use_bindings/derive and /store: the participants' current derive and store
    bindings at the act; the handle and its attachments carry the derive binding."""
    derive, store = current_use_binding("derive"), current_use_binding("store")
    assert (derive["gate_act"], store["gate_act"]) == ("derive", "store")
    body = registration_proposal()
    for participant in body["attempt"]["participants"]:
        participant["current_policy_bindings"] = copy.deepcopy([derive, store])
    use = FixtureUse()
    accept(native_world, body, use=use)
    judged = {evaluation for evaluation, _ in use.judged}
    assert {"correction-fixture-use-derive", "correction-fixture-use-store"} <= judged
    stored = native_world.value(
        "SELECT body->'policy_binding' FROM g2_contract.validated_record WHERE object_id = %s",
        "source-record-permit-0007",
    )
    assert stored == derive


def test_a_binding_not_naming_the_resource_is_refused(native_world: NativeWorld) -> None:
    body = registration_proposal()
    for binding in body["attempt"]["participants"][0]["current_policy_bindings"]:
        binding["f1_evaluation"]["request_scope"]["resource_versions"] = [
            {"id": "another-resource", "version": "1"}
        ]
    assert refused(native_world, body) == "use_binding_scope"


def test_a_competing_identical_tuple_with_another_id_conflicts(native_world: NativeWorld) -> None:
    legacy_handle(native_world, "legacy-other", seeds()[0])
    assert refused(native_world) == "tuple_collision"


def test_an_identity_holding_another_tuple_conflicts(native_world: NativeWorld) -> None:
    other = seeds()[0]
    other["occurrence_discriminator"] = "another-frame"
    legacy_handle(native_world, "source-record-permit-0007", other)
    assert refused(native_world) == "handle_id_collision"


def test_a_registered_tuple_with_other_continuity_conflicts(native_world: NativeWorld) -> None:
    other = seeds()[0]
    other["continuity"] = "conflicting"
    legacy_handle(native_world, "source-record-permit-0007", other)
    assert refused(native_world) == "continuity_differs"


def test_a_legacy_f3_handle_keeps_its_identity_and_gains_a_v2_attachment(
    native_world: NativeWorld,
) -> None:
    """A genuine legacy F3 handle already holds the permit tuple: its ID, storage row, body and
    original created commit are kept; the V2 observation is attached at the registration's actual
    cut with the real intake adapter; only the licence is a new V2 handle."""
    storage = legacy_handle(native_world, "source-record-permit-0007", seeds()[0])
    legacy_body = native_world.value(
        "SELECT body FROM g2_contract.validated_record WHERE storage_id = %s", storage
    )
    native_world.x(
        "INSERT INTO engine_p2.native_intake_adapter VALUES ('adapter-permit', 'native-v2-1', %s,"
        " %s::jsonb, %s, %s)",
        storage,
        '{"id": "adapter-permit", "target_native_observation_id": "native-v2-1",'
        ' "changes_canonical_authority": "false"}',
        "0" * 63 + "9", "0" * 63 + "a",
    )  # fmt: skip
    body = native_proposal(
        native_world, seeds(), name="legacy", owning=["A", "B"], vector=[("A", 1), ("B", 0)],
        new_handles=["source-record-licence-L001"],
    )  # fmt: skip
    registration = accept(native_world, body)
    assert registration.handles == (
        ("source-record-permit-0007", "A", 2, "legacy"),
        ("source-record-licence-L001", "B", 1, "new"),
    )
    kept = native_world.conn.execute(
        b"SELECT record_type, body, scope_id, knowledge_sequence FROM g2_contract.validated_record"
        b" WHERE storage_id = %s", (storage,),
    ).fetchone()  # fmt: skip
    assert tuple(kept or ()) == (LEGACY_RECORD_TYPE, legacy_body, "A", 1)
    assert native_world.value(
        "SELECT count(*) FROM engine_p2.native_handle_v2 WHERE source_record_id = %s",
        "source-record-permit-0007",
    ) == 0  # fmt: skip
    attachment = native_world.value(
        "SELECT v.body FROM engine_p2.native_handle_attachment a JOIN engine_p2.artifact_version v"
        " ON v.artifact_id = a.attachment_id AND v.kind = a.artifact_kind"
        " WHERE a.source_record_id = %s", "source-record-permit-0007",
    )  # fmt: skip
    assert attachment["handle_owner"] == LEGACY_RECORD_TYPE
    assert attachment["adapter_ref"] == "adapter-permit"
    assert attachment["accepted_at_commit"] == {"scope_id": "A", "sequence": 2}
    assert attachment["observation_ref"] == {
        "kind": "C201.NativeObservationV2",
        "id": "native-v2-1",
    }
    assert native_world.value(
        "SELECT count(*) FROM engine_p2.observation_subject WHERE source_record_id = %s",
        "source-record-permit-0007",
    ) == 1  # fmt: skip


def test_the_impact_must_name_exactly_the_new_handles(native_world: NativeWorld) -> None:
    legacy_handle(native_world, "source-record-permit-0007", seeds()[0])
    body = native_proposal(
        native_world, seeds(), name="stale-impact", owning=["A", "B"], vector=[("A", 1), ("B", 0)]
    )  # the impact still calls the legacy handle new
    assert refused(native_world, body) == "impact_incomplete"


def test_a_subsequent_observation_appends_an_attachment_to_the_v2_handle(
    native_world: NativeWorld,
) -> None:
    """After registration, a second accepted batch of the permit row attaches its observation to
    the same handle at A:2; the handle body, storage row and created commit stay unchanged."""
    accept(native_world)
    query = b"SELECT body::text, body_sha256 FROM g2_contract.validated_record WHERE object_id = %s"
    permit = ("source-record-permit-0007",)
    before = tuple(native_world.conn.execute(query, permit).fetchone() or ())
    observation = journey("primary_native_observation")
    observation["id"] = "native-v2-2"
    batch = journey("primary_native_batch")
    batch.update(id="native-batch-v2-2", observation_refs=["native-v2-2"],
                 publication_idempotency_key="native-intake:sample-run-2")  # fmt: skip
    native_world.observation(observation, "A")
    native_world.native_batch(batch, "A")
    seed = seeds()[0]
    seed["observation_refs"] = [{"kind": "C201.NativeObservationV2", "id": "native-v2-2"}]
    seed["accepted_batch_refs"] = [
        {"contract_owner": "C201.NativeAcceptedBatchV2", "id": "native-batch-v2-2",
         "evidence_locator": "synthetic://native-batch-v2-2"}
    ]  # fmt: skip
    head = {"scope_id": "A", "kind": "scope_manifest", "object_id": "A",
            "version": "native-registration-1", "revision": 1}  # fmt: skip
    body = native_proposal(
        native_world, [seed], name="second", owning=["A"], read=["A", "B"],
        vector=[("A", 1), ("B", 1)],
        heads=[head],
        new_handles=[],
    )  # fmt: skip
    registration = accept(native_world, body)
    assert registration.handles == (("source-record-permit-0007", "A", 2, "attached"),)
    assert (
        native_world.value(
            "SELECT (body, body_sha256) FROM g2_contract.validated_record WHERE object_id = %s",
            "source-record-permit-0007",
        )
        == before
    )
    attached = native_world.conn.execute(
        b"SELECT observation_id, accepted_sequence FROM engine_p2.native_handle_attachment"
        b" WHERE source_record_id = 'source-record-permit-0007' ORDER BY accepted_sequence"
    ).fetchall()
    assert [tuple(a) for a in attached] == [("native-v2-1", 1), ("native-v2-2", 2)]


def test_the_same_attachment_twice_conflicts(native_world: NativeWorld) -> None:
    accept(native_world)
    head = {"scope_id": "A", "kind": "scope_manifest", "object_id": "A",
            "version": "native-registration-1", "revision": 1}  # fmt: skip
    body = native_proposal(
        native_world, seeds()[:1], name="again", owning=["A"], read=["A", "B"],
        vector=[("A", 1), ("B", 1)],
        heads=[head],
        new_handles=[],
    )  # fmt: skip
    assert refused(native_world, body) == "attachment_exists"


def test_an_observation_whose_native_key_differs_is_refused(native_world: NativeWorld) -> None:
    native_world.x(
        "UPDATE engine_p2.native_observation SET body = jsonb_set(body, '{native_key_values}',"
        " '[\"0008\"]') WHERE observation_id = 'native-v2-1'"
    )
    assert refused(native_world) == "observation_tuple"


def test_a_batch_outside_the_readable_scopes_answers_as_absent(native_world: NativeWorld) -> None:
    native_world.x(
        "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
        " review_at) VALUES ('Z', 0, 'basis', now())"
    )
    native_world.x(
        "UPDATE engine_p2.native_batch SET scope_id = 'Z'"
        " WHERE batch_id = 'native-licence-batch-v2-1'"
    )
    assert refused(native_world) == "native_member_absent"


def test_an_unregistered_source_record_type_is_refused(native_world: NativeWorld) -> None:
    native_world.x(
        "UPDATE engine_p2.entity_type SET type_class = 'entity' WHERE type_id = 'License'"
    )
    assert refused(native_world) == "source_type_unregistered"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda w: w.refence("native-job-A"), "stale_fence"),
        (lambda w: w.x("UPDATE g2_contract.control_scope SET policy_epoch = 4"
                       " WHERE scope_id = 'B'"),
         "policy_epoch_changed"),
        (lambda w: w.x("UPDATE j1_contract.cancellation_scope SET generation = 4"
                       " WHERE cancellation_scope_id = 'cancel-B'"), "cancelled"),
        (lambda w: w.x("INSERT INTO engine_p2.canonical_head VALUES ('A', 'scope_manifest', 'A',"
                       " 'other', 1, 1)"), "stale_head"),
    ],
)  # fmt: skip
def test_changed_current_state_refuses_the_whole_registration(
    native_world: NativeWorld, change: Any, code: str
) -> None:
    if code == "stale_head":
        native_world.base_commit("A", 1)  # the competing head names a real commit
        body = registration_proposal()
        body["effect"]["input_vector"][0]["sequence"] = 1
        change(native_world)
        assert refused(native_world, refingerprint(body)) == code
        return
    change(native_world)
    assert refused(native_world) == code


def test_a_changed_plan_digest_is_unresolved(native_world: NativeWorld) -> None:
    body = registration_proposal()
    body["effect"]["proposed_content_manifest"]["digest"] = "f" * 64
    assert refused(native_world, refingerprint(body)) == "reference_unresolved"


def test_a_false_f2_observation_in_a_seed_is_refused(native_world: NativeWorld) -> None:
    """schema_examples/19's false legacy observation kind, as a seed: the plan is refused."""
    seed = seeds()[0]
    seed["observation_refs"][0]["kind"] = "F2.NativeObservation"
    body = native_proposal(native_world, [seed], name="false-f2", owning=["A"])
    assert refused(native_world, body) == "plan_shape"


def test_a_changed_lineage_is_refused(native_world: NativeWorld) -> None:
    body = native_proposal(
        native_world, seeds(), name="bad-lineage", owning=["A", "B"],
        lineage={"seeds": {"kind": "NativeHandlePlan", "id": "x", "version": "1",
                           "digest": "0" * 64},
                 "native_batches": [], "complete": True, "observation_ids": []},
    )  # fmt: skip
    assert refused(native_world, body) == "lineage_incomplete"


def test_the_storage_refuses_a_handle_whose_scope_is_not_its_created_commit(
    native_world: NativeWorld,
) -> None:
    """native_trace wrong_scope_case: storage scope B with body created_commit A:1 is rejected by
    the installed typed check; no row is inserted. Cut zero is rejected too."""
    accept(native_world)
    body = native_world.value(
        "SELECT body FROM g2_contract.validated_record WHERE object_id = %s",
        "source-record-permit-0007",
    )
    for scope, sequence, created in (("B", 1, body["created_commit"]), ("A", 0, None)):
        record = copy.deepcopy(body)
        record["id"] = "source-record-wrong"
        if created is None:
            record["created_commit"] = {"scope_id": "A", "sequence": 0}
        with pytest.raises(psycopg.errors.CheckViolation), native_world.conn.transaction():
            native_world.x(
                "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
                " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
                " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
                " VALUES ('wrong', %s, 'source-record-wrong', '', 0, NULL, %s, %s, %s::jsonb, %s,"
                " %s, now(), 'r')",
                HANDLE_RECORD_TYPE, scope, sequence, psycopg.types.json.Jsonb(record),
                "0" * 64, "0" * 64,
            )  # fmt: skip
            if created is None:
                native_world.x(
                    "INSERT INTO engine_p2.native_handle_v2 VALUES ('source-record-wrong', 'wrong',"
                    " %s, '', 'A', 0)",
                    HANDLE_RECORD_TYPE,
                )


def test_the_validator_never_changes_what_it_reads(native_world: NativeWorld) -> None:
    """Called with the kernel's resolved references and locked heads, the validator leaves every
    input exactly as it was (the transaction checks, stores and fingerprints them itself)."""
    proposal = decode_proposal(registration_proposal())
    references = {
        role: resolve(native_world.conn, ref, scopes=proposal.readable_scopes)
        for role, ref in proposal.references.items()
    }
    heads = (HeadState("A", "scope_manifest", "A", None, 0),
             HeadState("B", "scope_manifest", "B", None, 0))  # fmt: skip
    change = PendingChange(proposal, references, heads, TENANT, native_world.now())
    snapshot = copy.deepcopy(
        ({r: (s.body if s else None) for r, s in references.items()}, proposal.body(), heads)
    )
    token = _ACTIVE.set(_Slot(proposal.fingerprint))
    try:
        result = validator().validate(native_world.conn, change)
    finally:
        _ACTIVE.reset(token)
    assert ({r: (s.body if s else None) for r, s in references.items()}, proposal.body(),
            heads) == snapshot  # fmt: skip
    assert [a.owning_scope_id for a in result.allocations] == ["B", "A"]
    assert [h.version for h in result.head_changes] == ["native-registration-1"] * 2


def test_unavailable_current_control_refuses_the_registration(native_world: NativeWorld) -> None:
    """The shipped witness answers no scope available: nothing is registered."""
    from engine.canonical_commits import CurrentGates
    from engine.control import CONTROL_UNAVAILABLE

    current = CurrentGates(lambda conn, scope: CONTROL_UNAVAILABLE, FixtureUse())
    assert refused(native_world, current=current) == "control_unavailable"
    assert refused(native_world, current=CurrentGates(gates().witness, None)) == (
        "current_use_unavailable"
    )


def test_an_ambiguous_source_record_type_is_unavailable(native_world: NativeWorld) -> None:
    """Two registered revisions of the record kind's source type: no current revision is chosen."""
    native_world.x(
        "INSERT INTO engine_p2.type_revision VALUES ('License', '2', 'native-fixture-module', '1',"
        " %s)",
        "0" * 63 + "b",
    )
    assert refused(native_world) == "source_type_ambiguous"


def test_an_unbindable_observation_subject_is_refused(native_world: NativeWorld) -> None:
    """An observation with no native grain cannot be a C202 NativeSubjectBinding (the one
    validator refuses it) and nothing is registered."""
    native_world.x(
        "UPDATE engine_p2.native_observation SET body = body - 'grain'"
        " WHERE observation_id = 'native-licence-v2-1'"
    )
    assert refused(native_world) == "subject_binding_invalid"


def test_only_a_native_handle_registration_is_taken(native_world: NativeWorld) -> None:
    from tests.support.canonical_commits import accepted_proposal

    assert refused(native_world, accepted_proposal()) == "subtype_unsupported"


def _frozen(value: Any) -> Any:
    from types import MappingProxyType

    if isinstance(value, dict):
        return MappingProxyType({k: _frozen(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_frozen(v) for v in value)
    return value


def test_the_validator_reads_frozen_references_unchanged(native_world: NativeWorld) -> None:
    """Handed frozen views of the resolved references (as a kernel may), the validator reaches
    the same validated result."""
    from dataclasses import replace

    proposal = decode_proposal(registration_proposal())
    references = {
        role: replace(found, body=_frozen(found.body))
        for role, ref in proposal.references.items()
        if (found := resolve(native_world.conn, ref, scopes=proposal.readable_scopes)) is not None
    }
    heads = (HeadState("A", "scope_manifest", "A", None, 0),
             HeadState("B", "scope_manifest", "B", None, 0))  # fmt: skip
    change = PendingChange(proposal, references, heads, TENANT, native_world.now())
    token = _ACTIVE.set(_Slot(proposal.fingerprint))
    try:
        result = validator().validate(native_world.conn, change)
    finally:
        _ACTIVE.reset(token)
    assert [a.owning_scope_id for a in result.allocations] == ["B", "A"]


def test_the_effect_cites_exactly_the_seeds_batches(native_world: NativeWorld) -> None:
    """An effect (and its lineage) naming a batch no seed cites is refused, as is a repeated one."""
    plan_seeds = seeds()[:1]
    cited = plan_seeds[0]["accepted_batch_refs"][0]
    extra = {**cited, "id": "native-licence-batch-v2-1"}
    for name, batches in (("extra", [cited, extra]), ("repeated", [cited, dict(cited)])):
        body = native_proposal(native_world, plan_seeds, name=name, owning=["A"], batches=batches)
        assert refused(native_world, body) == "native_batches"


def test_a_batch_of_another_resource_epoch_is_refused(native_world: NativeWorld) -> None:
    native_world.x(
        "UPDATE engine_p2.native_batch"
        " SET body = jsonb_set(body, '{resource_epoch}', '\"epoch-b\"')"
        " WHERE batch_id = 'native-batch-v2-1'"
    )
    assert refused(native_world) == "observation_tuple"
