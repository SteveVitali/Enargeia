"""AC1 behaviour of the defined base in PostgreSQL 18: domains/checks, tenant RLS, typed
foreign keys, immutable evidence, deferred job/root cycle and every base trigger function.

Rows are written by the non-superuser table owner (FORCE RLS binds it). Positive cases show
the guard is not simply closed; negative cases show it rejects. Tail guards (FUND01.2) are
not exercised here.
"""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.pg

Conn = psycopg.Connection[Any]
SHA = "a" * 64


def count(conn: Conn, table: str) -> int:
    return conn.execute(f"SELECT count(*) FROM {table}".encode()).fetchone()[0]  # type: ignore[index]


# --- domains and checks ---------------------------------------------------------------


def test_domains_reject_empty_ids_and_non_hex_digests(seed: Any, rejected: Any) -> None:
    with rejected(errors.CheckViolation, "nonempty"):
        seed.tenant("")
    with rejected(errors.CheckViolation, "sha256"):
        seed.x("SELECT 'ABC'::g2_contract.sha256")
    seed.x("SELECT %s::g2_contract.sha256", SHA)


def test_commit_point_visibility_evidence_is_coupled(seed: Any, rejected: Any) -> None:
    with rejected(errors.CheckViolation):
        seed.x(
            "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            " clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES"
            " ('s1', 2, 'c2', now(), 'measured_acceptance_point_inside_successful_transaction',"
            " 'fresh_committed_read', 'unknown', 'e2')"
        )


def test_tenant_reference_identity_check(seed: Any, rejected: Any) -> None:
    body = {"id": "ref-1", "tenant_id": "t1", "use_as_shared_evidence": "false"}
    seed.validated_record("vr-ref", "F3.TenantReference", object_id="ref-1", body=body)
    with rejected(errors.CheckViolation, "validated_record_check"):
        seed.validated_record(
            "vr-ref-2", "F3.TenantReference", object_id="ref-2", body={**body, "id": "ref-2",
            "tenant_id": "t2"},
        )  # fmt: skip


def test_validated_record_requires_a_cataloged_type(seed: Any, rejected: Any) -> None:
    with rejected(errors.ForeignKeyViolation):
        seed.validated_record("vr-x", "F9.Unknown", body={"id": "vr-x"})


# --- tenant row-level security --------------------------------------------------------


def test_owner_without_tenant_context_reads_and_writes_nothing(seed: Any, rejected: Any) -> None:
    seed.x(
        "INSERT INTO g2_contract.request_effect VALUES ('t1', 'op', 'k1', %s, 'eff-1',"
        " 'reserved', now())",
        SHA,
    )
    assert count(seed.conn, "g2_contract.request_effect") == 1
    seed.tenant_context(None)
    assert count(seed.conn, "g2_contract.request_effect") == 0
    assert count(seed.conn, "g2_contract.validated_record") == 0
    with rejected(errors.InsufficientPrivilege, "row-level security"):
        seed.x(
            "INSERT INTO g2_contract.request_effect VALUES ('t1', 'op', 'k2', %s, 'eff-2',"
            " 'reserved', now())",
            SHA,
        )


def test_other_tenant_context_is_isolated(seed: Any, rejected: Any) -> None:
    seed.x(
        "INSERT INTO g2_contract.request_effect VALUES ('t1', 'op', 'k1', %s, 'eff-1',"
        " 'reserved', now())",
        SHA,
    )
    seed.tenant("t2")
    seed.tenant_context("t2")
    assert count(seed.conn, "g2_contract.request_effect") == 0
    with rejected(errors.InsufficientPrivilege, "row-level security"):
        seed.x(
            "INSERT INTO g2_contract.request_effect VALUES ('t1', 'op', 'k3', %s, 'eff-3',"
            " 'reserved', now())",
            SHA,
        )


def test_shared_null_tenant_records_are_denied_to_the_owner(seed: Any, rejected: Any) -> None:
    """No dedicated shared-record writer exists in the base, so NULL-tenant rows are denied."""
    with rejected(errors.InsufficientPrivilege, "row-level security"):
        seed.validated_record("vr-shared", "F1.UseEvaluation", body={"id": "vr-shared"},
                              tenant_id=None)  # fmt: skip


# --- immutable evidence ---------------------------------------------------------------


def test_documents_are_immutable_evidence(seed: Any, rejected: Any) -> None:
    seed.document("doc-1", "G4.JobSpec")
    with rejected(errors.RaiseException, "immutable evidence; append a successor"):
        seed.x("UPDATE j1_contract.document SET created_at = now() WHERE document_id = 'doc-1'")


def test_offers_are_immutable(seed: Any, rejected: Any) -> None:
    seed.refund_chain()
    with rejected(errors.RaiseException, "immutable evidence"):
        seed.x("UPDATE j1_contract.offer SET amount_minor = 1 WHERE offer_id = 'offer-1'")


def test_readouts_are_immutable(seed: Any, rejected: Any) -> None:
    charter = seed.document("charter-1", "J1.EvaluationCharter")
    seed.x("INSERT INTO j1_contract.evaluation_charter (charter_id, study_id, charter_version)"
           " VALUES (%s, 'study-1', 'v1')", charter)  # fmt: skip
    frame = seed.document("frame-1", "J1.EvaluationFrame")
    seed.x("INSERT INTO j1_contract.evaluation_frame VALUES (%s, %s)", frame, charter)
    seed.x(
        "INSERT INTO j1_contract.evaluation_readout VALUES (%s, %s, %s, %s, %s, %s, NULL, now())",
        seed.document("readout-1", "J1.LockedReadout"),
        charter,
        frame,
        seed.document("manifest-1", "J1.LabelManifest"),
        SHA,
        SHA,
    )
    with rejected(errors.RaiseException, "immutable evidence"):
        seed.x("UPDATE j1_contract.evaluation_readout SET frozen_at = now()")


# --- deferred job <-> root budget cycle ------------------------------------------------


def test_job_and_root_budget_cycle_commits_together(seed: Any) -> None:
    seed.job_with_root_budget()
    seed.x("SET CONSTRAINTS ALL IMMEDIATE")


def test_job_without_root_budget_fails_at_commit(seed: Any, rejected: Any) -> None:
    seed.job_only("job-2", "ledger-missing")
    with rejected(errors.ForeignKeyViolation, "root_budget"):
        seed.x("SET CONSTRAINTS ALL IMMEDIATE")


# --- control intent identity (G5 O3) --------------------------------------------------


def control_mutation(seed: Any, doc_id: str, **overrides: str) -> str:
    body = {"phase": "prepared", "scope_id": "s1", "mutation_id": "m1", "fingerprint": SHA}
    return seed.document(doc_id, overrides.pop("kind", "G5.ControlMutation"),
                         {**body, **overrides})  # fmt: skip


def insert_intent(seed: Any, evidence: str, *, mutation: str = "m1", generation: int = 1) -> None:
    seed.x(
        "INSERT INTO j1_contract.control_intent VALUES ('s1', %s, %s, %s, %s, 'DB_prepare_denied')",
        mutation,
        SHA,
        generation,
        evidence,
    )


def test_control_intent_binds_prepared_evidence(seed: Any, rejected: Any) -> None:
    insert_intent(seed, control_mutation(seed, "cm-ok"))
    seed.x("UPDATE j1_contract.control_intent SET phase = 'pending_unknown'")  # phase evolves
    with rejected(errors.RaiseException, "control intent identity immutable"):
        seed.x("UPDATE j1_contract.control_intent SET fingerprint = %s", "b" * 64)


@pytest.mark.parametrize(
    "override",
    [{"kind": "G4.JobSpec"}, {"phase": "completed"}, {"scope_id": "s2"}, {"fingerprint": "f"}],
)
def test_control_intent_rejects_mismatched_evidence(
    seed: Any, rejected: Any, override: dict[str, str]
) -> None:
    evidence = control_mutation(seed, "cm-bad", **override)
    with rejected(errors.RaiseException, "control intent evidence identity mismatch"):
        insert_intent(seed, evidence)


def test_one_open_control_intent_per_scope(seed: Any, rejected: Any) -> None:
    insert_intent(seed, control_mutation(seed, "cm-1"))
    second = control_mutation(seed, "cm-2", mutation_id="m2")
    with rejected(errors.UniqueViolation, "one_open_control_intent"):
        insert_intent(seed, second, mutation="m2", generation=2)
    seed.x("UPDATE j1_contract.control_intent SET phase = 'completed'")
    insert_intent(seed, second, mutation="m2", generation=2)


# --- origin references ------------------------------------------------------------------


def test_origin_reference_must_resolve_an_actual_origin(seed: Any, rejected: Any) -> None:
    seed.x(
        "INSERT INTO j1_contract.origin_reference (origin_id, kind, record_type, scope_id,"
        " tenant_id, object_id) VALUES ('o1', 'unversioned_record', 'F1.UseEvaluation', 's1',"
        " 't1', %s)",
        seed.POLICY,
    )
    with rejected(errors.RaiseException, "no actual typed semantic origin"):
        seed.x(
            "INSERT INTO j1_contract.origin_reference (origin_id, kind, record_type, scope_id,"
            " tenant_id, object_id, version_key) VALUES ('o2', 'versioned_record',"
            " 'F1.UseEvaluation', 's1', 't1', 'missing', 'v1')"
        )
    with rejected(errors.RaiseException, "immutable evidence"):
        seed.x("UPDATE j1_contract.origin_reference SET tenant_id = NULL")


def test_job_origin_must_match_its_scope(seed: Any, rejected: Any) -> None:
    seed.job_with_root_budget()
    seed.scope("s2")
    with rejected(errors.RaiseException, "job origin scope mismatch"):
        seed.x(
            "INSERT INTO j1_contract.origin_reference (origin_id, kind, scope_id, job_id)"
            " VALUES ('o3', 'job', 's2', 'job-1')"
        )


# --- private preference and reference relation guards ----------------------------------


def preference_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "tenant_id": "t1",
        "ref": {"id": "pref-1", "version": "v1"},
        "use_as_shared_evidence": False,
        "policy_binding": {},
        "tenant_reference_id": "ref-1",
        "case_public_id": "case-1",
    }
    return {**body, **overrides}


@pytest.mark.parametrize(
    "override",
    [
        {"tenant_id": None},
        {"ref": {"id": "other", "version": "v1"}},
        {"use_as_shared_evidence": True},
        {"policy_binding": "none"},
    ],
)
def test_preference_body_identity_and_policy_are_enforced(
    seed: Any, rejected: Any, override: dict[str, object]
) -> None:
    with rejected(errors.RaiseException, "invalid private preference identity/policy"):
        seed.validated_record("vr-pref", "F5.TenantCasePreference", object_id="pref-1",
                              version_key="v1", body=preference_body(**override))  # fmt: skip


def test_preference_record_needs_its_tuple(seed: Any, rejected: Any) -> None:
    with rejected(errors.RaiseException, "preference tuple mismatch"):
        seed.validated_record("vr-pref", "F5.TenantCasePreference", object_id="pref-1",
                              version_key="v1", body=preference_body())  # fmt: skip


def test_non_preference_records_skip_the_preference_guard(seed: Any) -> None:
    seed.validated_record("vr-free", "F1.UseEvaluation", body={"id": "vr-free"})


def test_reference_case_needs_an_actual_relation(seed: Any, rejected: Any) -> None:
    with rejected(errors.RaiseException, "unsupported reference binding case relation"):
        seed.x(
            "INSERT INTO j1_contract.reference_case VALUES ('t1', 'ref-1', 'case-1', %s, 'etag',"
            " %s, 'b1', %s, 'c1', 'v1', 'pub', 'v1', true, true, 's1')",
            seed.POLICY,
            seed.POLICY,
            seed.POLICY,
        )


def test_preference_head_must_be_the_matching_record(seed: Any, rejected: Any) -> None:
    with rejected(errors.RaiseException, "wrong preference head"):
        seed.x(
            "INSERT INTO j1_contract.preference_tuple VALUES ('t1', 'ref-1', 'case-1', 'pref-1',"
            " 's1', %s, 'v1', 'etag')",
            seed.POLICY,
        )
    with rejected(errors.ForeignKeyViolation, "reference_case"):
        seed.x(
            "INSERT INTO j1_contract.preference_tuple VALUES ('t1', 'ref-1', 'case-1', 'pref-1',"
            " 's1', NULL, NULL, 'etag')"
        )


# --- refund capacity and command identity (base versions; FUND01.2 replaces the final) ----


def test_refund_within_authority_and_capacity_is_reserved(seed: Any) -> None:
    seed.refund_chain(refundable=1000, authorized=500)
    seed.refund_command("cmd-1", amount=300)
    seed.refund_command("cmd-2", amount=300)
    assert count(seed.conn, "g2_contract.provider_command") == 2


def test_refund_beyond_authority_is_rejected(seed: Any, rejected: Any) -> None:
    seed.refund_chain(authorized=500)
    with rejected(errors.RaiseException, "refund identity/authority mismatch"):
        seed.refund_command("cmd-1", amount=600)


def test_unknown_refund_must_reserve_its_full_amount(seed: Any, rejected: Any) -> None:
    seed.refund_chain()
    with rejected(errors.RaiseException, "unknown refund must reserve full amount"):
        seed.refund_command("cmd-1", amount=300, reserved=100)


def test_reservations_cannot_exceed_known_capacity(seed: Any, rejected: Any) -> None:
    seed.refund_chain(refundable=400, authorized=500)
    seed.refund_command("cmd-1", amount=300)
    with rejected(errors.RaiseException, "unknown or insufficient refundable capacity"):
        seed.refund_command("cmd-2", amount=200)


def test_unknown_balance_blocks_new_but_holds_existing_reservations(
    seed: Any, rejected: Any
) -> None:
    seed.refund_chain()
    seed.refund_command("cmd-1", amount=300)
    seed.x("UPDATE j1_contract.invoice SET balance_state = 'disputed'")
    seed.x("UPDATE g2_contract.provider_command SET state = 'unknown' WHERE command_id = 'cmd-1'")
    with rejected(errors.RaiseException, "unknown or insufficient refundable capacity"):
        seed.refund_command("cmd-2", amount=100)


def test_settled_refund_cannot_keep_a_reservation(seed: Any, rejected: Any) -> None:
    seed.refund_chain()
    with rejected(errors.RaiseException, "settled refund reservation requires atomic"):
        seed.refund_command("cmd-1", amount=300, state="confirmed")
    seed.refund_command("cmd-1", amount=300, reserved=0, state="confirmed")


def test_provider_command_identity_is_immutable(seed: Any, rejected: Any) -> None:
    seed.refund_chain()
    seed.refund_command("cmd-1", amount=300)
    with rejected(errors.RaiseException, "command identity immutable"):
        seed.x("UPDATE g2_contract.provider_command SET business_key = 'other'")
    seed.x("UPDATE g2_contract.provider_command SET state = 'submitted'")


def test_preference_body_guard_reads_json_types_not_text(seed: Any, rejected: Any) -> None:
    """``use_as_shared_evidence`` must be JSON false, not the string "false"."""
    body = preference_body(use_as_shared_evidence="false")
    with rejected(errors.RaiseException, "invalid private preference identity/policy"):
        seed.validated_record("vr-pref", "F5.TenantCasePreference", object_id="pref-1",
                              version_key="v1", body=body)  # fmt: skip
