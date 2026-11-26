"""What the complete integrated J1 installation must look like in ``pg_catalog``.

J1-specific facts the core-contract verifier checks with the shared snapshot machinery of
``engine.database.definition``:

* ``SCHEMAS``: the two J1 database schemas; ``INTEGRATED_DEFINITION_SHA256`` is the pinned digest
  of their ``installed_definition`` snapshot after the complete original J1 SQL (PostgreSQL 18).
* ``TYPED_DOCUMENT_PROJECTIONS`` is the J1 contract's ``/typed_document_projections`` map;
  ``installed_typed_projections`` reads the ``typed_document_reference`` triggers that enforce it.
"""

from __future__ import annotations

from engine.database.migration import Connection

SCHEMAS = ("g2_contract", "j1_contract")

# Digest of ``installed_definition`` for the complete original J1 SQL on PostgreSQL 18
# (deparse output is major-version specific). See ADR-003.
INTEGRATED_DEFINITION_SHA256 = "392325cde62388d47ed41f9e542b37a07929def432f7821f069b013cdc256b3f"

# J1 contract (docs/research/J1_artifacts/P01_contract.json, selector /typed_document_projections):
# table -> column -> the only j1_contract.document record_type that column may reference.
TYPED_DOCUMENT_PROJECTIONS: dict[str, dict[str, str]] = {
    "membership": {"document_id": "G3.Membership"},
    "credential": {"metadata_id": "G3.CredentialMetadata"},
    "job": {"job_document_id": "G4.JobSpec"},
    "cancellation_scope": {"authority_id": "G4.CancellationScope"},
    "root_budget": {"approved_limits_id": "G4.Limits"},
    "staging_attempt": {"evidence_id": "G4.StagingAttempt"},
    "control_intent": {"evidence_id": "G5.ControlMutation"},
    "recovery_floor": {"witness_id": "G5.WitnessEnvelope"},
    "effect_witness_binding": {"witness_id": "G5.EffectWitness"},
    "offer": {
        "document_id": "J1.Offer",
        "public_preview_id": "G7.ReleaseCandidate",
        "adoption_id": "J1.AdoptionDecision",
    },
    "assent": {"evidence_id": "J1.Assent"},
    "provider_realm": {"admission_id": "J1.ProviderAdmission"},
    "invoice": {"reconciliation_id": "J1.InvoiceSnapshot"},
    "refund_authority": {"decision_id": "J1.RefundAuthority"},
    "work_activity": {"evidence_id": "J1.WorkEntry"},
    "evaluation_charter": {
        "charter_id": "J1.EvaluationCharter",
        "authorization_id": "J1.AdoptionDecision",
        "threshold_id": "J1.ThresholdPolicy",
    },
    "evaluation_frame": {"frame_id": "J1.EvaluationFrame"},
    "evaluation_unit": {
        "document_id": "J1.EvaluationUnit",
        "independent_budget_id": "J1.IndependentBudget",
    },
    "evaluation_label": {"label_id": "J1.EvaluationLabel", "human_evidence_id": "J1.HumanEvidence"},
    "evaluation_readout": {
        "readout_id": "J1.LockedReadout",
        "label_manifest_id": "J1.LabelManifest",
        "policy_id": "J1.ThresholdPolicy",
    },
    "reliance_decision": {"decision_id": "J1.RelianceDecision"},
    "work_item": {"current_document_id": "J1.WorkItem"},
    "economic_input": {"document_id": "J1.EconomicInput"},
    "cash_entry": {"entry_id": "J1.CashEntry"},
    "metric_window": {"document_id": "J1.MetricWindow"},
    "budget_decision": {"document_id": "J1.BudgetDecision"},
    "release_candidate": {"candidate_id": "G7.ReleaseCandidate"},
    "publication_authorization": {"authorization_id": "J1.PublicationAuthorization"},
    "public_upload_attempt": {"receipt_id": "J1.UploadReceipt"},
    "notice_binding": {"evidence_id": "J1.NoticeBinding"},
    "provider_command_binding": {"evidence_id": "J1.ProviderCommandBinding"},
    "evaluation_opportunity": {"document_id": "J1.EvaluationOpportunity"},
    "evaluation_followup": {"followup_id": "J1.EvaluationFollowup"},
    "label_manifest": {"manifest_id": "J1.LabelManifest"},
    "reconciliation_attempt": {"evidence_id": "J1.ReconciliationAttempt"},
    "offer_price_binding": {"evidence_id": "J1.OfferPriceBinding"},
}

TypedProjection = tuple[str, str, str]  # (table, column, record_type)


def contract_typed_projections() -> frozenset[TypedProjection]:
    return frozenset(
        (table, column, record_type)
        for table, columns in TYPED_DOCUMENT_PROJECTIONS.items()
        for column, record_type in columns.items()
    )


def installed_typed_projections(conn: Connection) -> dict[TypedProjection, int]:
    """``(table, column, record_type) -> tgtype`` for every typed_document_reference trigger."""
    rows = conn.execute(
        "SELECT c.relname, g.tgargs, g.tgtype, g.tgenabled FROM pg_trigger g"
        " JOIN pg_class c ON c.oid=g.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace"
        " JOIN pg_proc p ON p.oid=g.tgfoid JOIN pg_namespace pn ON pn.oid=p.pronamespace"
        " WHERE pn.nspname='j1_contract' AND p.proname='typed_document_reference'"
        " AND n.nspname='j1_contract'"
    ).fetchall()
    found: dict[TypedProjection, int] = {}
    for table, args, tgtype, enabled in rows:
        column, record_type = bytes(args).rstrip(b"\x00").decode().split("\x00")
        # Disabled triggers do not guard anything; report them as a different trigger type.
        found[(table, column, record_type)] = tgtype if enabled == "O" else -tgtype
    return found


# BEFORE (2) | ROW (1) | INSERT (4) | UPDATE (16): the shape every typed guard must have.
TYPED_GUARD_TGTYPE = 1 | 2 | 4 | 16
