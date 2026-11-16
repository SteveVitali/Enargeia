-- G2/1.0.0 executable PostgreSQL 18 design DDL. NOT an installed migration.
-- No role, database, extension, external connection or production data is created here.
-- Runtime must validate P01_contract.json/imported schemas AND semantic invariants
-- before writes. Only the validated writer has DML; API role has no base-table DML.
-- JSONB is the bounded validated record envelope, not an untyped business model.
CREATE SCHEMA g2_contract;
CREATE DOMAIN g2_contract.nonempty AS text CHECK (VALUE <> '');
CREATE DOMAIN g2_contract.sha256 AS text CHECK (VALUE ~ '^[a-f0-9]{64}$');

CREATE TABLE g2_contract.tenant (
 tenant_id g2_contract.nonempty PRIMARY KEY,
 auth_generation bigint NOT NULL CHECK(auth_generation >= 0),
 watchlist_generation bigint NOT NULL CHECK(watchlist_generation >= 0),
 state text NOT NULL CHECK(state IN ('pending','active','suspended','closed'))
);
CREATE TABLE g2_contract.control_scope (
 scope_id g2_contract.nonempty PRIMARY KEY,
 policy_epoch bigint NOT NULL CHECK(policy_epoch >= 0),
 knowledge_high_water bigint NOT NULL DEFAULT 0 CHECK(knowledge_high_water >= 0),
 publication_high_water bigint NOT NULL DEFAULT 0 CHECK(publication_high_water >= 0),
 control_available boolean NOT NULL DEFAULT false,
 barrier_installed boolean NOT NULL DEFAULT true,
 control_basis_ref g2_contract.nonempty NOT NULL,
 review_at timestamptz NOT NULL
);
CREATE TABLE g2_contract.commit_point (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 sequence bigint NOT NULL CHECK(sequence > 0),
 commit_id g2_contract.nonempty NOT NULL UNIQUE,
 committed_at timestamptz NOT NULL,
 clock_basis text NOT NULL CHECK(clock_basis = 'measured_acceptance_point_inside_successful_transaction'),
 transaction_acknowledged_at timestamptz,
 visibility_observed_at timestamptz,
 visibility_evidence text NOT NULL CHECK(visibility_evidence IN ('commit_acknowledgement','fresh_committed_read','unresolved')),
 CHECK((visibility_evidence='unresolved')=(visibility_observed_at IS NULL)),
 CHECK(visibility_observed_at IS NULL OR visibility_observed_at>=committed_at),
 acknowledgement_state text NOT NULL CHECK(acknowledgement_state IN ('observed','unknown')),
 effect_key g2_contract.nonempty NOT NULL,
 PRIMARY KEY(scope_id,sequence), UNIQUE(scope_id,effect_key),
 CHECK((acknowledgement_state='observed') = (transaction_acknowledged_at IS NOT NULL)),
 CHECK(transaction_acknowledged_at IS NULL OR transaction_acknowledged_at >= committed_at)
);
CREATE TABLE g2_contract.schema_catalog (
 record_type g2_contract.nonempty PRIMARY KEY,
 semantic_owner text NOT NULL CHECK(semantic_owner IN ('F1','F2','F3','F4','F5','F6')),
 schema_uri g2_contract.nonempty NOT NULL UNIQUE,
 artifact_sha256 g2_contract.sha256 NOT NULL,
 identity_shape text NOT NULL CHECK(identity_shape IN ('id','id+version','ref','public_id+version')),
 tenant_private boolean NOT NULL
);
CREATE TABLE g2_contract.validated_record (
 storage_id g2_contract.nonempty PRIMARY KEY,
 record_type g2_contract.nonempty NOT NULL REFERENCES g2_contract.schema_catalog,
 object_id g2_contract.nonempty NOT NULL,
 version_key text NOT NULL, -- '' only for unversioned logical identities; never inserted into body
 storage_revision bigint NOT NULL CHECK(storage_revision >= 0), -- sidecar history, NOT an F3 TenantReference.version
 tenant_id g2_contract.nonempty REFERENCES g2_contract.tenant,
 scope_id g2_contract.nonempty NOT NULL,
 knowledge_sequence bigint NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 body_sha256 g2_contract.sha256 NOT NULL,
 validator_contract_sha256 g2_contract.sha256 NOT NULL,
 validated_at timestamptz NOT NULL,
 retention_disposition_ref g2_contract.nonempty NOT NULL,
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point DEFERRABLE INITIALLY DEFERRED,
 UNIQUE NULLS NOT DISTINCT(record_type,tenant_id,object_id,version_key,storage_revision),
 UNIQUE(storage_id,record_type,object_id,version_key),
 CHECK(octet_length(body::text)<=1048576),
 CHECK(record_type <> 'F3.TenantReference' OR
   (tenant_id IS NOT NULL AND body->>'tenant_id'=tenant_id AND version_key='' AND
    body->>'id'=object_id AND body->>'use_as_shared_evidence'='false')),
 CHECK(record_type NOT IN ('F5.DeliveryRecord','F5.TenantCasePreference') OR tenant_id IS NOT NULL),
 CHECK(record_type <> 'F3.PublicBindingVersion' OR
   (body->>'public_id'=object_id AND body->>'version'=version_key)),
 CHECK(record_type <> 'F1.UseEvaluation' OR (version_key='' AND body->>'id'=object_id)),
 CHECK(record_type NOT IN ('F2.NativeObservation','F2.AcceptedBatch','F2.CoverageRecord','F3.EntityAnchor','F3.SourceRecordHandle') OR
   (version_key='' AND body->>'id'=object_id))
);
-- Cross-record reference identity is typed and FK checked. Missing permitted parent blocks promotion.
CREATE TABLE g2_contract.record_edge (
 child_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 parent_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 role text NOT NULL CHECK(role IN ('support','contrary','native_observation','accepted_batch','resource','mapping','rule','resolution','case','occurrence','lineage','policy','supersedes','corrects','publication','retention')),
 PRIMARY KEY(child_storage_id,parent_storage_id,role),
 CHECK(child_storage_id<>parent_storage_id)
);
CREATE TABLE g2_contract.semantic_head (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 record_type g2_contract.nonempty NOT NULL,
 object_id g2_contract.nonempty NOT NULL,
 version_key text NOT NULL,
 storage_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(scope_id,record_type,object_id),
 FOREIGN KEY(storage_id,record_type,object_id,version_key)
   REFERENCES g2_contract.validated_record(storage_id,record_type,object_id,version_key)
);
CREATE TABLE g2_contract.knowledge_closure (
 prior_storage_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.validated_record,
 scope_id g2_contract.nonempty NOT NULL,
 from_sequence bigint NOT NULL,
 to_sequence bigint NOT NULL,
 closure_record_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 FOREIGN KEY(scope_id,from_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(scope_id,to_sequence) REFERENCES g2_contract.commit_point,
 CHECK(to_sequence>from_sequence)
);
CREATE TABLE g2_contract.native_occurrence (
 source_record_id g2_contract.nonempty PRIMARY KEY,
 storage_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES g2_contract.validated_record,
 resource_id g2_contract.nonempty NOT NULL, -- F1 resource identity; version is provenance, not identity
 resource_epoch g2_contract.nonempty NOT NULL,
 namespace g2_contract.nonempty NOT NULL,
 record_kind g2_contract.nonempty NOT NULL,
 native_key_fields text[] NOT NULL,
 native_key_values text[] NOT NULL,
 occurrence_discriminator g2_contract.nonempty NOT NULL,
 continuity text NOT NULL CHECK(continuity IN ('source_scoped','candidate','conflicting','missing_key','unresolved_reuse')),
 CHECK(cardinality(native_key_fields)=cardinality(native_key_values)),
 CHECK(cardinality(native_key_fields)>0 OR continuity='missing_key'),
 UNIQUE(resource_id,resource_epoch,namespace,record_kind,native_key_fields,native_key_values,occurrence_discriminator)
);
CREATE TABLE g2_contract.worker_lease (
 job_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 fence bigint NOT NULL CHECK(fence>0),
 lease_until timestamptz NOT NULL,
 state text NOT NULL CHECK(state IN ('ready','leased','cancel_requested','cancelled','done','quarantined','dead_letter')),
 attempts integer NOT NULL CHECK(attempts>=0),
 max_attempts integer NOT NULL CHECK(max_attempts BETWEEN 1 AND 5),
 deadline timestamptz NOT NULL,
 next_attempt_at timestamptz,
 CHECK(attempts<=max_attempts)
);
CREATE TABLE g2_contract.staging_bundle (
 bundle_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 job_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.worker_lease,
 fence bigint NOT NULL CHECK(fence>0),
 expected_policy_epoch bigint NOT NULL CHECK(expected_policy_epoch>=0),
 input_manifest_hash g2_contract.sha256 NOT NULL,
 proposal_object_ref g2_contract.nonempty NOT NULL, -- private validated F5 proposal/overlay object; no public raw access
 identity_change_set_id text,
 event_change_set_id text,
 impact_complete boolean NOT NULL,
 lineage_complete boolean NOT NULL,
 state text NOT NULL CHECK(state IN ('staged','accepted','rejected','quarantined')),
 accepted_sequence bigint,
 effect_key g2_contract.nonempty NOT NULL,
 FOREIGN KEY(scope_id,accepted_sequence) REFERENCES g2_contract.commit_point,
 UNIQUE(scope_id,effect_key),
 CHECK((state='accepted')=(accepted_sequence IS NOT NULL)),
 CHECK(state<>'accepted' OR (impact_complete AND lineage_complete))
);
CREATE TABLE g2_contract.expected_head (
 bundle_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.staging_bundle,
 record_type g2_contract.nonempty NOT NULL REFERENCES g2_contract.schema_catalog,
 object_id g2_contract.nonempty NOT NULL,
 expected_storage_id text REFERENCES g2_contract.validated_record,
 PRIMARY KEY(bundle_id,record_type,object_id)
);
CREATE TABLE g2_contract.anchor_reservation (
 reservation_id g2_contract.nonempty PRIMARY KEY,
 reserved_anchor_id g2_contract.nonempty NOT NULL UNIQUE,
 bundle_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.staging_bundle,
 state text NOT NULL CHECK(state IN ('reserved','consumed','retired')),
 accepted_anchor_storage_id text UNIQUE REFERENCES g2_contract.validated_record,
 CHECK((state='consumed')=(accepted_anchor_storage_id IS NOT NULL))
);
CREATE TABLE g2_contract.serving_projection (
 projection_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 tenant_id text REFERENCES g2_contract.tenant,
 schema_name text NOT NULL CHECK(schema_name IN ('PublicationGroup','CaseView','CoverageResponse','EvidenceView')),
 projection_version text NOT NULL CHECK(projection_version='1.0'),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 payload_sha256 g2_contract.sha256 NOT NULL,
 lineage_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 retention_disposition_ref g2_contract.nonempty NOT NULL,
 CHECK(octet_length(payload::text)<=1048576)
);
CREATE TABLE g2_contract.publication (
 publication_id g2_contract.nonempty NOT NULL,
 version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 accepted_sequence bigint NOT NULL,
 publication_sequence bigint,
 published_at timestamptz, -- measured in-transaction lower bound, never exact visibility
 visibility_observed_at timestamptz,
 visibility_evidence text NOT NULL CHECK(visibility_evidence IN ('commit_acknowledgement','fresh_committed_read','unresolved')),
 CHECK((visibility_evidence='unresolved')=(visibility_observed_at IS NULL)),
 CHECK(visibility_observed_at IS NULL OR (published_at IS NOT NULL AND visibility_observed_at>=published_at)),
 policy_epoch bigint NOT NULL CHECK(policy_epoch>=0),
 state text NOT NULL CHECK(state IN ('prepared','published','restricted','erased','unavailable')),
 payload_availability text NOT NULL CHECK(payload_availability IN ('not_published','retained','restricted','erased','unavailable')),
 publication_record_storage_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES g2_contract.validated_record,
 projection_storage_id text REFERENCES g2_contract.serving_projection(projection_id),
 effect_key g2_contract.nonempty NOT NULL,
 PRIMARY KEY(publication_id,version),
 FOREIGN KEY(scope_id,accepted_sequence) REFERENCES g2_contract.commit_point,
 UNIQUE(scope_id,publication_sequence), UNIQUE(scope_id,effect_key),
 CHECK((published_at IS NULL)=(publication_sequence IS NULL)),
 CHECK(publication_sequence IS NULL OR publication_sequence>0),
 CHECK(state<>'prepared' OR (published_at IS NULL AND payload_availability='not_published')),
 CHECK(state<>'published' OR (published_at IS NOT NULL AND payload_availability='retained' AND projection_storage_id IS NOT NULL)),
 CHECK(payload_availability<>'not_published' OR published_at IS NULL)
);
CREATE TABLE g2_contract.change_operation (
 operation_id g2_contract.nonempty PRIMARY KEY,
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 0 AND 99),
 action text NOT NULL CHECK(action IN ('baseline','upsert','correct','retract','withdraw','reset','coverage_only')),
 operation_storage_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES g2_contract.validated_record,
 FOREIGN KEY(publication_id,publication_version) REFERENCES g2_contract.publication,
 UNIQUE(publication_id,publication_version,ordinal)
);
CREATE TABLE g2_contract.outbox (
 outbox_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 tenant_id text REFERENCES g2_contract.tenant,
 kind text NOT NULL CHECK(kind IN ('publish','delivery','service_notice','provider_command','cleanup')),
 effect_key g2_contract.nonempty NOT NULL,
 dependency_id g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('pending','leased','done','blocked','unknown','dead_letter','cancelled')),
 fence bigint NOT NULL CHECK(fence>=0),
 lease_until timestamptz,
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0),
 max_attempts integer NOT NULL CHECK(max_attempts BETWEEN 1 AND 5),
 deadline timestamptz NOT NULL,
 next_attempt_at timestamptz,
 UNIQUE NULLS NOT DISTINCT(scope_id,tenant_id,kind,effect_key),
 CHECK(attempts<=max_attempts),
 CHECK((state='leased')=(lease_until IS NOT NULL))
);
CREATE TABLE g2_contract.read_snapshot (
 snapshot_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 publication_high_water bigint NOT NULL CHECK(publication_high_water>=0),
 selection_manifest_ref g2_contract.nonempty NOT NULL,
 selection_digest g2_contract.sha256 NOT NULL,
 selected_count bigint NOT NULL CHECK(selected_count BETWEEN 0 AND 10000),
 created_at timestamptz NOT NULL,
 expires_at timestamptz NOT NULL,
 CHECK(expires_at>created_at),
 UNIQUE(snapshot_id,tenant_id)
);
CREATE TABLE g2_contract.evidence_projection (
 evidence_id g2_contract.nonempty PRIMARY KEY,
 tenant_id text REFERENCES g2_contract.tenant,
 target_record_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 projection_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.serving_projection,
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 FOREIGN KEY(publication_id,publication_version) REFERENCES g2_contract.publication
);
CREATE TABLE g2_contract.cursor_session (
 cursor_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 principal_scope_ref g2_contract.nonempty NOT NULL,
 auth_generation bigint NOT NULL CHECK(auth_generation>=0),
 watchlist_generation bigint NOT NULL CHECK(watchlist_generation>=0),
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 scope_version g2_contract.nonempty NOT NULL,
 policy_epoch bigint NOT NULL CHECK(policy_epoch>=0),
 projection_version g2_contract.nonempty NOT NULL,
 filter_fingerprint g2_contract.sha256 NOT NULL,
 publication_high_water bigint CHECK(publication_high_water>=0),
 after_publication bigint NOT NULL CHECK(after_publication>=0),
 mode text NOT NULL CHECK(mode IN ('baseline','changes','references')),
 page_state text NOT NULL CHECK(page_state IN ('pending','materialized')),
 page_limit integer NOT NULL CHECK(page_limit BETWEEN 1 AND 100),
 page_manifest_ref text,
 page_digest g2_contract.sha256,
 page_byte_count bigint CHECK(page_byte_count BETWEEN 0 AND 1048576),
 resume_index bigint CHECK(resume_index>=0),
 CHECK((mode IN ('baseline','references'))=(resume_index IS NOT NULL)),
 CHECK(mode='changes' OR publication_high_water IS NOT NULL),
 manifest_start bigint CHECK(manifest_start>=0),
 manifest_end bigint CHECK(manifest_end>=0),
 through_publication bigint CHECK(through_publication>=0),
 CHECK(page_state<>'pending' OR (page_manifest_ref IS NULL AND page_digest IS NULL AND page_byte_count IS NULL AND manifest_start IS NULL AND manifest_end IS NULL AND through_publication IS NULL)),
 CHECK(page_state<>'materialized' OR (publication_high_water IS NOT NULL AND page_manifest_ref IS NOT NULL AND page_digest IS NOT NULL AND page_byte_count IS NOT NULL)),
 CHECK(page_state<>'materialized' OR mode NOT IN ('baseline','references') OR (manifest_start IS NOT NULL AND manifest_end IS NOT NULL AND manifest_start=resume_index AND manifest_end>=manifest_start AND manifest_end-manifest_start<=page_limit AND through_publication IS NULL)),
 CHECK(page_state<>'materialized' OR mode<>'changes' OR (manifest_start IS NULL AND manifest_end IS NULL AND through_publication IS NOT NULL AND through_publication>=after_publication AND through_publication<=publication_high_water AND through_publication-after_publication<=1000)),
 snapshot_id g2_contract.nonempty NOT NULL,
 expires_at timestamptz NOT NULL,
 CHECK(publication_high_water IS NULL OR after_publication<=publication_high_water),
 UNIQUE(cursor_id,tenant_id),
 FOREIGN KEY(snapshot_id,tenant_id) REFERENCES g2_contract.read_snapshot(snapshot_id,tenant_id)
);
CREATE TABLE g2_contract.request_effect (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 operation g2_contract.nonempty NOT NULL,
 idempotency_key g2_contract.nonempty NOT NULL,
 fingerprint g2_contract.sha256 NOT NULL,
 effect_id g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('reserved','completed','unknown','failed')),
 expires_at timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,operation,idempotency_key), UNIQUE(tenant_id,effect_id)
);
CREATE TABLE g2_contract.usage_period (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 period_key g2_contract.nonempty NOT NULL,
 period_start timestamptz NOT NULL,
 period_end timestamptz NOT NULL,
 plan_version g2_contract.nonempty NOT NULL,
 ordinary_limit bigint NOT NULL CHECK(ordinary_limit>=0),
 ordinary_reserved bigint NOT NULL CHECK(ordinary_reserved>=0),
 correction_reserved bigint NOT NULL CHECK(correction_reserved>=0),
 PRIMARY KEY(tenant_id,period_key),
 CHECK(period_end>period_start), CHECK(ordinary_reserved<=ordinary_limit)
);
CREATE TABLE g2_contract.usage_reservation (
 reservation_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL,
 period_key g2_contract.nonempty NOT NULL,
 request_effect_id g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('reserved','response_completed','delivery_unknown','released_before_handoff')),
 ordinary_units bigint NOT NULL CHECK(ordinary_units>=0),
 correction_units bigint NOT NULL CHECK(correction_units>=0),
 extra_amount_minor bigint NOT NULL DEFAULT 0 CHECK(extra_amount_minor=0),
 recorded_at timestamptz NOT NULL,
 FOREIGN KEY(tenant_id,period_key) REFERENCES g2_contract.usage_period,
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id),
 UNIQUE(tenant_id,period_key,request_effect_id),
 UNIQUE(reservation_id,tenant_id,period_key)
);
CREATE TABLE g2_contract.usage_item (
 tenant_id g2_contract.nonempty NOT NULL,
 period_key g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 case_version g2_contract.nonempty NOT NULL,
 reservation_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.usage_reservation,
 charge_class text NOT NULL CHECK(charge_class IN ('ordinary','correction')),
 state text NOT NULL CHECK(state IN ('held','pinned','released')),
 -- reservation_id is the creator, never the sole current consumer/owner of the unit.
 PRIMARY KEY(tenant_id,period_key,case_public_id,case_version),
 FOREIGN KEY(reservation_id,tenant_id,period_key) REFERENCES g2_contract.usage_reservation(reservation_id,tenant_id,period_key),
 FOREIGN KEY(tenant_id,period_key) REFERENCES g2_contract.usage_period
);
-- Writer locks tenant-period then item; every dedup request adds this dependency before handoff.
-- Only all-consumers-released permits decrement; unknown/completed/pre-handoff consumers pin.
CREATE TABLE g2_contract.usage_consumer (
 tenant_id g2_contract.nonempty NOT NULL,
 period_key g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 case_version g2_contract.nonempty NOT NULL,
 reservation_id g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('before_handoff','handoff_unknown','completed','released_before_handoff')),
 charge_class text NOT NULL CHECK(charge_class IN ('ordinary','correction')),
 PRIMARY KEY(tenant_id,period_key,case_public_id,case_version,reservation_id),
 FOREIGN KEY(tenant_id,period_key,case_public_id,case_version) REFERENCES g2_contract.usage_item,
 FOREIGN KEY(reservation_id,tenant_id,period_key) REFERENCES g2_contract.usage_reservation(reservation_id,tenant_id,period_key)
);
CREATE TABLE g2_contract.export_job (
 export_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 snapshot_id g2_contract.nonempty NOT NULL,
 format text NOT NULL CHECK(format IN ('json','csv')),
 state text NOT NULL CHECK(state IN ('queued','generating','ready','restricted','failed','expired','cancelled')),
 manifest_hash g2_contract.sha256,
 private_object_ref text,
 generated_at timestamptz,
 expires_at timestamptz,
 download_token_digest g2_contract.sha256,
 record_count bigint CHECK(record_count BETWEEN 0 AND 10000),
 byte_count bigint CHECK(byte_count BETWEEN 0 AND 10485760),
 CHECK(state<>'ready' OR (generated_at IS NOT NULL AND expires_at IS NOT NULL AND expires_at>generated_at AND private_object_ref IS NOT NULL AND manifest_hash IS NOT NULL AND download_token_digest IS NOT NULL AND record_count IS NOT NULL AND byte_count IS NOT NULL)),
 UNIQUE(export_id,tenant_id),
 FOREIGN KEY(snapshot_id,tenant_id) REFERENCES g2_contract.read_snapshot(snapshot_id,tenant_id)
);
CREATE TABLE g2_contract.transport_attempt (
 attempt_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 effect_id g2_contract.nonempty NOT NULL,
 delivery_record_id text REFERENCES g2_contract.validated_record,
 export_id text,
 state text NOT NULL CHECK(state IN ('prepared','response_completed','download_observed','failed','unknown')),
 started_at timestamptz NOT NULL,
 completed_at timestamptz,
 FOREIGN KEY(export_id,tenant_id) REFERENCES g2_contract.export_job(export_id,tenant_id),
 CHECK(state NOT IN ('response_completed','download_observed') OR completed_at IS NOT NULL)
);
CREATE TABLE g2_contract.subscription (
 subscription_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES g2_contract.tenant,
 plan_version g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('pending','active','past_due','cancel_scheduled','cancelled','reconciliation_hold')),
 provider_object_id text UNIQUE,
 provider_state text NOT NULL CHECK(provider_state IN ('unknown','confirmed','mismatch')),
 amount_minor bigint CHECK(amount_minor>=0),
 currency text,
 period_start timestamptz,
 period_end timestamptz,
 cancel_at_period_end boolean NOT NULL DEFAULT false,
 CHECK(state NOT IN ('active','cancel_scheduled') OR (provider_state='confirmed' AND provider_object_id IS NOT NULL AND amount_minor IS NOT NULL AND currency IS NOT NULL AND period_start IS NOT NULL AND period_end IS NOT NULL AND period_end>period_start)),
 CHECK(state<>'cancel_scheduled' OR cancel_at_period_end),
 UNIQUE(subscription_id,tenant_id)
);
CREATE TABLE g2_contract.provider_command (
 command_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL,
 subscription_id g2_contract.nonempty NOT NULL,
 kind text NOT NULL CHECK(kind IN ('create_subscription','cancel_at_period_end','refund')),
 business_key g2_contract.nonempty NOT NULL,
 request_fingerprint g2_contract.sha256 NOT NULL,
 state text NOT NULL CHECK(state IN ('pending','submitted','unknown','confirmed','failed','reconciliation_hold')),
 provider_object_id text,
 amount_minor bigint CHECK(amount_minor>=0),
 currency text,
 FOREIGN KEY(subscription_id,tenant_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id),
 UNIQUE(tenant_id,business_key),
 CHECK(kind<>'refund' OR (amount_minor IS NOT NULL AND currency IS NOT NULL))
);
CREATE TABLE g2_contract.provider_receipt (
 provider g2_contract.nonempty NOT NULL,
 event_id g2_contract.nonempty NOT NULL,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 provider_object_id g2_contract.nonempty NOT NULL,
 payload_digest g2_contract.sha256 NOT NULL,
 received_at timestamptz NOT NULL,
 signature_verified boolean NOT NULL CHECK(signature_verified),
 state text NOT NULL CHECK(state IN ('pending','applied','duplicate','conflict','unknown_order')),
 applied_at timestamptz,
 PRIMARY KEY(provider,event_id),
 CHECK(state<>'applied' OR applied_at IS NOT NULL)
);
CREATE TABLE g2_contract.service_notice (
 notice_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 service_basis_ref g2_contract.nonempty NOT NULL,
 recipient_basis_ref g2_contract.nonempty NOT NULL,
 current_evaluation_id text,
 kind text NOT NULL CHECK(kind IN ('account','security','billing','incident','correction_reset')),
 state text NOT NULL CHECK(state IN ('pending_policy','queued','attempted','transport_completed','failed','unreachable')),
 template_version g2_contract.nonempty NOT NULL,
 created_at timestamptz NOT NULL,
 transport_completed_at timestamptz,
 human_received_at timestamptz,
 extra_amount_minor bigint NOT NULL CHECK(extra_amount_minor=0),
 CHECK(state='pending_policy' OR current_evaluation_id IS NOT NULL),
 CHECK(state<>'transport_completed' OR transport_completed_at IS NOT NULL)
);
CREATE INDEX native_key_lookup ON g2_contract.native_occurrence(resource_id,resource_epoch,namespace,native_key_values);
CREATE INDEX current_publications ON g2_contract.publication(scope_id,publication_sequence) WHERE publication_sequence IS NOT NULL;
CREATE INDEX outbox_due ON g2_contract.outbox(state,next_attempt_at);
CREATE INDEX lineage_parent ON g2_contract.record_edge(parent_storage_id,role);
CREATE INDEX private_record_lookup ON g2_contract.validated_record(tenant_id,record_type,object_id);
-- FORCE RLS also binds normal owner queries; superuser/BYPASSRLS remain a G3 configuration/testing duty.
-- Missing tenant context yields NULL/default deny, not an empty shared tenant.
ALTER TABLE g2_contract.cursor_session ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.cursor_session FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.cursor_session USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.request_effect ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.request_effect FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.request_effect USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.usage_period ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.usage_period FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.usage_period USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.usage_reservation ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.usage_reservation FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.usage_reservation USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.usage_consumer ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.usage_consumer FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.usage_consumer USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.usage_item ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.usage_item FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.usage_item USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.export_job ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.export_job FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.export_job USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.transport_attempt ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.transport_attempt FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.transport_attempt USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.subscription ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.subscription FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.subscription USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.provider_command ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.provider_command FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.provider_command USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.provider_receipt ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.provider_receipt FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.provider_receipt USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.service_notice ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.service_notice FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.service_notice USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.validated_record ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.validated_record FORCE ROW LEVEL SECURITY;
CREATE POLICY validated_reader_scope ON g2_contract.validated_record USING (tenant_id = nullif(current_setting('app.tenant_id', true),''));
REVOKE ALL ON SCHEMA g2_contract FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA g2_contract FROM PUBLIC;
ALTER TABLE g2_contract.read_snapshot ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.read_snapshot FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.read_snapshot USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.evidence_projection ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.evidence_projection FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.evidence_projection USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
ALTER TABLE g2_contract.serving_projection ENABLE ROW LEVEL SECURITY;
ALTER TABLE g2_contract.serving_projection FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON g2_contract.serving_projection USING (tenant_id = nullif(current_setting('app.tenant_id', true),'')) WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true),''));
INSERT INTO g2_contract.schema_catalog VALUES ('F1.SourceResource', 'F1', 'urn:enargeia:schema:F1:1.0.0#/$defs/SourceResource', '639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53', 'id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F1.AdmissionDecision', 'F1', 'urn:enargeia:schema:F1:1.0.0#/$defs/AdmissionDecision', '639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53', 'id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F1.FieldPolicy', 'F1', 'urn:enargeia:schema:F1:1.0.0#/$defs/FieldPolicy', '639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53', 'id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F1.UseEvaluation', 'F1', 'urn:enargeia:schema:F1:1.0.0#/$defs/UseEvaluation', '639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F1.CorrectionDirective', 'F1', 'urn:enargeia:schema:F1:1.0.0#/$defs/CorrectionDirective', '639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.EvidenceObject', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/EvidenceObject', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.NativeObservation', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/NativeObservation', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.AcceptedBatch', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/AcceptedBatch', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.CoverageRecord', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/CoverageRecord', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.RunPlan', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/RunPlan', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.FetchManifest', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/FetchManifest', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.SourceRecordHandle', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/SourceRecordHandle', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.EntityAnchor', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/EntityAnchor', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.AssertionVersion', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/AssertionVersion', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.ResolutionDecision', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/ResolutionDecision', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.PublicBindingVersion', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/PublicBindingVersion', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'public_id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.TenantReference', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/TenantReference', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'id', true);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.PublicationRecord', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/PublicationRecord', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F3.IdentityChangeSet', 'F3', 'urn:enargeia:schema:F3:1.0.0#/$defs/IdentityChangeSet', 'b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F4.MappingProfile', 'F4', 'urn:enargeia:schema:F4:1.0.0#/$defs/MappingProfile', '13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F4.AdjudicationLabel', 'F4', 'urn:enargeia:schema:F4:1.0.0#/$defs/AdjudicationLabel', '13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F4.EvaluationResult', 'F4', 'urn:enargeia:schema:F4:1.0.0#/$defs/EvaluationResult', '13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F4.CalibrationArtifact', 'F4', 'urn:enargeia:schema:F4:1.0.0#/$defs/CalibrationArtifact', '13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.CaseVersion', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/CaseVersion', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.EventVersion', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/EventVersion', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.OccurrenceIdentityDecision', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/OccurrenceIdentityDecision', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.MaterialityDecision', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/MaterialityDecision', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.TenantCasePreference', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/TenantCasePreference', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'ref', true);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.EventChangeSet', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/EventChangeSet', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.ChangeOperation', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/ChangeOperation', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.DeliveryRecord', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/DeliveryRecord', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'id', true);
INSERT INTO g2_contract.schema_catalog VALUES ('F6.LineageManifest', 'F6', 'urn:enargeia:schema:F6:1.0.0#/$defs/LineageManifest', '1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F6.ServingBarrier', 'F6', 'urn:enargeia:schema:F6:1.0.0#/$defs/ServingBarrier', '1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F6.RetentionDisposition', 'F6', 'urn:enargeia:schema:F6:1.0.0#/$defs/RetentionDisposition', '1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F6.PropagationRun', 'F6', 'urn:enargeia:schema:F6:1.0.0#/$defs/PropagationRun', '1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.AcquisitionContract', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/AcquisitionContract', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id+version', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.PartitionPlan', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/PartitionPlan', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.FetchAttempt', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/FetchAttempt', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.ParseResult', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/ParseResult', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.CompletenessAssessment', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/CompletenessAssessment', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.AcceptanceDecision', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/AcceptanceDecision', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F2.ReplayPlan', 'F2', 'urn:enargeia:schema:F2:1.0.0#/$defs/ReplayPlan', '03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891', 'id', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F4.MappingRule', 'F4', 'urn:enargeia:schema:F4:1.0.0#/$defs/MappingRule', '13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17', 'ref', false);
INSERT INTO g2_contract.schema_catalog VALUES ('F5.EventRule', 'F5', 'urn:enargeia:schema:F5:1.0.0#/$defs/EventRule', 'bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be', 'ref', false);


-- J1/1.0.0 proposed integrated successor. Base G2 bytes above remain unchanged.
-- The definitions below land the accepted G3/G4/G5/H2/H3/H5/I1 seams.
-- No migration was installed. Fixed validated writers, schema validators and
-- transaction protocols in J1 remain mandatory; DDL alone is not authorization.
CREATE SCHEMA j1_contract;
CREATE TABLE j1_contract.document (
 document_id g2_contract.nonempty PRIMARY KEY,
 record_type g2_contract.nonempty NOT NULL,
 schema_uri g2_contract.nonempty NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 body_sha256 g2_contract.sha256 NOT NULL,
 tenant_id text REFERENCES g2_contract.tenant,
 policy_binding_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 retention_disposition_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 created_at timestamptz NOT NULL,
 CHECK(octet_length(body::text)<=1048576),
 UNIQUE(document_id,record_type), UNIQUE(document_id,tenant_id)
);
-- document is immutable evidence, not current authority. Current pointers below
-- are writer-owned and always resolved against active policy/principal state.
CREATE FUNCTION j1_contract.deny_evidence_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'immutable evidence; append a successor'; END $$;
CREATE TRIGGER immutable_document BEFORE UPDATE ON j1_contract.document
 FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE j1_contract.principal (
 principal_id g2_contract.nonempty PRIMARY KEY,
 document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 generation bigint NOT NULL CHECK(generation>=0),
 state text NOT NULL CHECK(state IN ('pending_verification','active','suspended','erasure_pending','erased')),
 verified_mailbox_evidence_id text REFERENCES j1_contract.document,
 CHECK(state<>'active' OR verified_mailbox_evidence_id IS NOT NULL)
);
CREATE TABLE j1_contract.membership (
 membership_id g2_contract.nonempty PRIMARY KEY,
 principal_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 role text NOT NULL CHECK(role IN ('tenant_owner','tenant_reader')),
 state text NOT NULL CHECK(state IN ('active','revoked')),
 revision bigint NOT NULL CHECK(revision>=0),
 document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 UNIQUE(membership_id,principal_id,tenant_id), UNIQUE(principal_id,tenant_id)
);
CREATE TABLE j1_contract.credential (
 credential_id g2_contract.nonempty PRIMARY KEY,
 membership_id g2_contract.nonempty NOT NULL,
 principal_id g2_contract.nonempty NOT NULL,
 tenant_id g2_contract.nonempty NOT NULL,
 kind text NOT NULL CHECK(kind IN ('session','api_key')),
 state text NOT NULL CHECK(state IN ('active','expired','revoked')),
 principal_generation bigint NOT NULL CHECK(principal_generation>=0),
 tenant_generation bigint NOT NULL CHECK(tenant_generation>=0),
 expires_at timestamptz NOT NULL,
 metadata_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 FOREIGN KEY(membership_id,principal_id,tenant_id) REFERENCES j1_contract.membership(membership_id,principal_id,tenant_id)
);
CREATE TABLE j1_contract.cancellation_scope (
 cancellation_scope_id g2_contract.nonempty PRIMARY KEY,
 generation bigint NOT NULL CHECK(generation>=0), cancelled boolean NOT NULL,
 authority_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document
);
CREATE TABLE j1_contract.job (
 job_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.worker_lease,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 tenant_id text REFERENCES g2_contract.tenant,
 job_document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 root_ledger_id g2_contract.nonempty NOT NULL,
 cancellation_scope_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.cancellation_scope,
 lease_key g2_contract.nonempty NOT NULL,
 parent_job_id text REFERENCES j1_contract.job,
 state text NOT NULL CHECK(state IN ('waiting','ready','running','retry_wait','cancel_requested','cancelled','succeeded','blocked_dependency','dead_letter','quarantined','suspended','reconciliation_hold')),
 logical_fingerprint g2_contract.sha256 NOT NULL,
 UNIQUE(job_id,scope_id), UNIQUE(job_id,root_ledger_id)
);
CREATE TABLE j1_contract.root_budget (
 ledger_id g2_contract.nonempty PRIMARY KEY,
 root_job_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES j1_contract.job DEFERRABLE INITIALLY DEFERRED,
 approved_limits_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 cumulative_spent jsonb NOT NULL CHECK(jsonb_typeof(cumulative_spent)='object'),
 outstanding_reserved jsonb NOT NULL CHECK(jsonb_typeof(outstanding_reserved)='object'),
 unknown_reservations jsonb NOT NULL CHECK(jsonb_typeof(unknown_reservations)='array'),
 certainty text NOT NULL CHECK(certainty IN ('known','unresolved')),
 updated_at timestamptz NOT NULL
);
ALTER TABLE j1_contract.job ADD FOREIGN KEY(root_ledger_id) REFERENCES j1_contract.root_budget DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE j1_contract.lease_scope (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 lease_key g2_contract.nonempty NOT NULL,
 current_job_id text,
 fence bigint NOT NULL CHECK(fence>=0), lease_until timestamptz,
 claim_state text NOT NULL CHECK(claim_state IN ('idle','active','revoked')),
 cancellation_scope_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.cancellation_scope,
 claimed_cancel_generation bigint NOT NULL CHECK(claimed_cancel_generation>=0),
 PRIMARY KEY(scope_id,lease_key),
 FOREIGN KEY(current_job_id,scope_id) REFERENCES j1_contract.job(job_id,scope_id),
 CHECK(claim_state<>'active' OR (current_job_id IS NOT NULL AND lease_until IS NOT NULL AND fence>0))
);
CREATE TABLE j1_contract.outbox_binding (
 outbox_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.outbox,
 executor_job_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.job,
 fingerprint g2_contract.sha256 NOT NULL,
 UNIQUE(outbox_id,executor_job_id)
);
CREATE TABLE j1_contract.staging_attempt (
 staging_attempt_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL,
 effect_key g2_contract.nonempty NOT NULL,
 recovery_revision bigint NOT NULL CHECK(recovery_revision>=0),
 bundle_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.staging_bundle,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 UNIQUE(scope_id,effect_key,recovery_revision),
 FOREIGN KEY(scope_id,effect_key) REFERENCES g2_contract.staging_bundle(scope_id,effect_key)
);
CREATE TABLE j1_contract.recovery_incarnation (
 deployment_id g2_contract.nonempty PRIMARY KEY,
 active_incarnation g2_contract.nonempty NOT NULL,
 blocked boolean NOT NULL DEFAULT true,
 revision bigint NOT NULL CHECK(revision>=0),
 witness_etag g2_contract.nonempty NOT NULL,
 UNIQUE(deployment_id,active_incarnation)
);
CREATE TABLE j1_contract.control_mirror (
 scope_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.control_scope,
 deployment_id g2_contract.nonempty NOT NULL,
 incarnation g2_contract.nonempty NOT NULL,
 witness_revision bigint NOT NULL CHECK(witness_revision>=0),
 mutation_nonce g2_contract.nonempty NOT NULL,
 snapshot_digest g2_contract.sha256 NOT NULL,
 coverage_digest g2_contract.sha256 NOT NULL,
 pending boolean NOT NULL DEFAULT true,
 prepare_generation bigint NOT NULL CHECK(prepare_generation>=0),
 settled_generation bigint NOT NULL CHECK(settled_generation>=0 AND settled_generation<=prepare_generation),
 FOREIGN KEY(deployment_id,incarnation) REFERENCES j1_contract.recovery_incarnation(deployment_id,active_incarnation) DEFERRABLE INITIALLY DEFERRED
);
CREATE TABLE j1_contract.control_intent (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 mutation_id g2_contract.nonempty NOT NULL,
 fingerprint g2_contract.sha256 NOT NULL,
 prepare_generation bigint NOT NULL CHECK(prepare_generation>0),
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 phase text NOT NULL CHECK(phase IN ('DB_prepare_denied','pending_unknown','witness_pending','DB_apply_unknown','DB_applied_denied','ready_unknown','DB_finalize','completed','blocked')),
 PRIMARY KEY(scope_id,mutation_id), UNIQUE(scope_id,prepare_generation)
);
CREATE UNIQUE INDEX one_open_control_intent ON j1_contract.control_intent(scope_id) WHERE phase NOT IN ('completed','blocked');
-- O3: intended snapshot stays in the pinned live request, not durable ControlMutation.
-- This projection protects intent identity; current authority/retention/locks and
-- committed T1-before-external-write are still required controller protocol duties.
CREATE FUNCTION j1_contract.control_intent_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d jsonb; kind text;
BEGIN
 IF TG_OP='UPDATE' AND ROW(NEW.scope_id,NEW.mutation_id,NEW.fingerprint,NEW.prepare_generation,NEW.evidence_id)
  IS DISTINCT FROM ROW(OLD.scope_id,OLD.mutation_id,OLD.fingerprint,OLD.prepare_generation,OLD.evidence_id)
 THEN RAISE EXCEPTION 'control intent identity immutable'; END IF;
 SELECT body,record_type INTO d,kind FROM j1_contract.document WHERE document_id=NEW.evidence_id;
 IF kind IS DISTINCT FROM 'G5.ControlMutation' OR d->>'phase' IS DISTINCT FROM 'prepared'
  OR d->>'scope_id' IS DISTINCT FROM NEW.scope_id
  OR d->>'mutation_id' IS DISTINCT FROM NEW.mutation_id OR d->>'fingerprint' IS DISTINCT FROM NEW.fingerprint
 THEN RAISE EXCEPTION 'control intent evidence identity mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER control_intent_identity BEFORE INSERT OR UPDATE ON j1_contract.control_intent
 FOR EACH ROW EXECUTE FUNCTION j1_contract.control_intent_identity();
CREATE TABLE j1_contract.recovery_floor (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 incarnation g2_contract.nonempty NOT NULL,
 knowledge_ceiling bigint NOT NULL CHECK(knowledge_ceiling>=0),
 publication_ceiling bigint NOT NULL CHECK(publication_ceiling>=0),
 witness_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(scope_id,incarnation)
);
CREATE TABLE j1_contract.effect_witness_binding (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 kind text NOT NULL CHECK(kind IN ('delivery','service_notice','provider_command')),
 effect_key g2_contract.nonempty NOT NULL,
 outbox_id g2_contract.nonempty NOT NULL,
 executor_job_id g2_contract.nonempty NOT NULL,
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 witness_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 fingerprint g2_contract.sha256 NOT NULL,
 PRIMARY KEY(scope_id,tenant_id,kind,effect_key),
 FOREIGN KEY(outbox_id,executor_job_id) REFERENCES j1_contract.outbox_binding(outbox_id,executor_job_id),
 FOREIGN KEY(executor_job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id)
);
CREATE TABLE j1_contract.offer (
 offer_id g2_contract.nonempty NOT NULL,
 version g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES j1_contract.document,
 amount_minor bigint NOT NULL CHECK(amount_minor>=0), currency text NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
 period text NOT NULL CHECK(period IN ('month','year')),
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 public_preview_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 terms_digest g2_contract.sha256 NOT NULL,
 adoption_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 valid_from timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 nonexclusive boolean NOT NULL CHECK(nonexclusive),
 CHECK(expires_at>valid_from), PRIMARY KEY(offer_id,version)
);
CREATE TRIGGER immutable_offer BEFORE UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE j1_contract.offer_head (
 scope_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.control_scope,
 offer_id g2_contract.nonempty NOT NULL, version g2_contract.nonempty NOT NULL,
 enabled boolean NOT NULL DEFAULT false,
 FOREIGN KEY(offer_id,version) REFERENCES j1_contract.offer
);
CREATE TABLE j1_contract.assent (
 assent_id g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 principal_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 offer_id g2_contract.nonempty NOT NULL, offer_version g2_contract.nonempty NOT NULL,
 terms_digest g2_contract.sha256 NOT NULL, assented_at timestamptz NOT NULL,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 FOREIGN KEY(offer_id,offer_version) REFERENCES j1_contract.offer,
 UNIQUE(assent_id,tenant_id)
);
CREATE TABLE j1_contract.provider_realm (
 realm_id g2_contract.nonempty PRIMARY KEY,
 provider g2_contract.nonempty NOT NULL, account_id g2_contract.nonempty NOT NULL,
 environment text NOT NULL CHECK(environment IN ('test','live')),
 api_version g2_contract.nonempty NOT NULL,
 admission_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 UNIQUE(provider,account_id,environment)
);
ALTER TABLE g2_contract.subscription ADD COLUMN realm_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.provider_realm;
ALTER TABLE g2_contract.subscription ADD COLUMN assent_id g2_contract.nonempty NOT NULL;
ALTER TABLE g2_contract.subscription ADD FOREIGN KEY(assent_id,tenant_id) REFERENCES j1_contract.assent(assent_id,tenant_id);
ALTER TABLE g2_contract.subscription DROP CONSTRAINT subscription_provider_object_id_key;
ALTER TABLE g2_contract.subscription ADD UNIQUE(realm_id,provider_object_id);
ALTER TABLE g2_contract.subscription ADD UNIQUE(subscription_id,tenant_id,realm_id);
CREATE TABLE j1_contract.invoice (
 invoice_key g2_contract.nonempty PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL,
 subscription_id g2_contract.nonempty NOT NULL,
 realm_id g2_contract.nonempty NOT NULL,
 provider_invoice_id g2_contract.nonempty NOT NULL,
 provider_charge_id g2_contract.nonempty NOT NULL,
 currency text NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
 original_paid_minor bigint NOT NULL CHECK(original_paid_minor>=0),
 confirmed_refunded_minor bigint NOT NULL CHECK(confirmed_refunded_minor>=0),
 current_refundable_minor bigint CHECK(current_refundable_minor>=0),
 balance_state text NOT NULL CHECK(balance_state IN ('known','unknown','disputed')),
 reconciliation_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 CHECK(confirmed_refunded_minor<=original_paid_minor),
 CHECK(balance_state<>'known' OR current_refundable_minor IS NOT NULL),
 FOREIGN KEY(subscription_id,tenant_id,realm_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id,realm_id),
 UNIQUE(realm_id,provider_invoice_id), UNIQUE(invoice_key,tenant_id,subscription_id,realm_id,currency)
);
CREATE TABLE j1_contract.refund_authority (
 decision_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 invoice_key g2_contract.nonempty NOT NULL REFERENCES j1_contract.invoice,
 authorized_minor bigint NOT NULL CHECK(authorized_minor>0),
 owner_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 expires_at timestamptz NOT NULL,
 UNIQUE(decision_id,invoice_key)
);
ALTER TABLE g2_contract.provider_command ADD COLUMN realm_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.provider_realm;
ALTER TABLE g2_contract.provider_command ADD COLUMN invoice_key text;
ALTER TABLE g2_contract.provider_command ADD COLUMN refund_decision_id text;
ALTER TABLE g2_contract.provider_command ADD COLUMN reserved_refund_minor bigint NOT NULL DEFAULT 0 CHECK(reserved_refund_minor>=0);
ALTER TABLE g2_contract.provider_command ADD FOREIGN KEY(subscription_id,tenant_id,realm_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id,realm_id);
ALTER TABLE g2_contract.provider_command ADD FOREIGN KEY(invoice_key,tenant_id,subscription_id,realm_id,currency) REFERENCES j1_contract.invoice(invoice_key,tenant_id,subscription_id,realm_id,currency);
ALTER TABLE g2_contract.provider_command ADD FOREIGN KEY(refund_decision_id,invoice_key) REFERENCES j1_contract.refund_authority(decision_id,invoice_key);
ALTER TABLE g2_contract.provider_command ADD CHECK(kind<>'refund' OR (invoice_key IS NOT NULL AND refund_decision_id IS NOT NULL AND amount_minor IS NOT NULL AND amount_minor>0 AND currency IS NOT NULL));
ALTER TABLE g2_contract.provider_command ADD CHECK(kind='refund' OR (invoice_key IS NULL AND refund_decision_id IS NULL AND reserved_refund_minor=0));
ALTER TABLE g2_contract.provider_receipt ADD COLUMN realm_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.provider_realm;
ALTER TABLE g2_contract.provider_receipt ADD COLUMN subscription_id g2_contract.nonempty NOT NULL;
ALTER TABLE g2_contract.provider_receipt ADD FOREIGN KEY(subscription_id,tenant_id,realm_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id,realm_id);
ALTER TABLE g2_contract.provider_receipt DROP CONSTRAINT provider_receipt_pkey;
ALTER TABLE g2_contract.provider_receipt ADD PRIMARY KEY(realm_id,event_id);
-- Current relation is a checked projection of actual F3 reference + F4 match +
-- F3 binding + F5 case, created only by the semantic validated writer.
CREATE TABLE j1_contract.reference_case (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 reference_id g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 reference_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 reference_etag g2_contract.nonempty NOT NULL,
 binding_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 binding_version g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 case_id g2_contract.nonempty NOT NULL, case_version g2_contract.nonempty NOT NULL,
 publication_id g2_contract.nonempty NOT NULL, publication_version g2_contract.nonempty NOT NULL,
 matched boolean NOT NULL, active boolean NOT NULL,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 PRIMARY KEY(tenant_id,reference_id,case_public_id),
 FOREIGN KEY(publication_id,publication_version) REFERENCES g2_contract.publication
);
CREATE TABLE j1_contract.publication_case_member (
 publication_id g2_contract.nonempty NOT NULL, publication_version g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL, binding_version g2_contract.nonempty NOT NULL,
 case_id g2_contract.nonempty NOT NULL, case_version g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 binding_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 projection_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.serving_projection,
 manifest_digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(publication_id,publication_version,case_public_id,binding_version,case_id,case_version),
 FOREIGN KEY(publication_id,publication_version) REFERENCES g2_contract.publication
);
ALTER TABLE j1_contract.reference_case ADD FOREIGN KEY(publication_id,publication_version,case_public_id,binding_version,case_id,case_version) REFERENCES j1_contract.publication_case_member;
CREATE TABLE j1_contract.preference_tuple (
 tenant_id g2_contract.nonempty NOT NULL,
 reference_id g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 preference_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 head_storage_id text REFERENCES g2_contract.validated_record,
 head_version text,
 head_etag g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,reference_id,case_public_id), UNIQUE(tenant_id,preference_id),
 CHECK((head_storage_id IS NULL)=(head_version IS NULL)),
 FOREIGN KEY(tenant_id,reference_id,case_public_id) REFERENCES j1_contract.reference_case
);
CREATE TABLE j1_contract.preference_review (
 preference_storage_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.validated_record,
 tenant_id g2_contract.nonempty NOT NULL,
 reference_id g2_contract.nonempty NOT NULL, case_public_id g2_contract.nonempty NOT NULL,
 publication_id g2_contract.nonempty NOT NULL, publication_version g2_contract.nonempty NOT NULL,
 binding_version g2_contract.nonempty NOT NULL, case_id g2_contract.nonempty NOT NULL, case_version g2_contract.nonempty NOT NULL,
 request_effect_id g2_contract.nonempty NOT NULL,
 FOREIGN KEY(tenant_id,reference_id,case_public_id) REFERENCES j1_contract.preference_tuple,
 FOREIGN KEY(publication_id,publication_version,case_public_id,binding_version,case_id,case_version) REFERENCES j1_contract.publication_case_member,
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id)
);
CREATE TABLE j1_contract.analytics_event (
 event_id g2_contract.nonempty PRIMARY KEY,
 study_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 tenant_id text REFERENCES g2_contract.tenant,
 subject_token text,
 event_kind g2_contract.nonempty NOT NULL,
 outcome text NOT NULL CHECK(outcome IN ('success','failure','unknown','abandoned','ineligible')),
 assistance text NOT NULL CHECK(assistance IN ('none','agent','human','unknown')),
 observed_at timestamptz NOT NULL,
 admission_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 retention_until timestamptz NOT NULL,
 CHECK(retention_until>observed_at)
);
CREATE TABLE j1_contract.origin_reference (
 origin_id g2_contract.nonempty PRIMARY KEY,
 kind text NOT NULL CHECK(kind IN ('versioned_record','unversioned_record','provider_command','service_notice','job','outbox')),
 record_type text REFERENCES g2_contract.schema_catalog,
 scope_id text REFERENCES g2_contract.control_scope,
 tenant_id text REFERENCES g2_contract.tenant,
 object_id text, version_key text,
 command_id text REFERENCES g2_contract.provider_command,
 notice_id text REFERENCES g2_contract.service_notice,
 job_id text REFERENCES j1_contract.job,
 outbox_id text REFERENCES g2_contract.outbox,
 UNIQUE NULLS NOT DISTINCT(kind,record_type,scope_id,tenant_id,object_id,version_key,command_id,notice_id,job_id,outbox_id),
 CHECK((kind IN ('versioned_record','unversioned_record') AND record_type IS NOT NULL AND scope_id IS NOT NULL AND object_id IS NOT NULL AND command_id IS NULL AND notice_id IS NULL AND job_id IS NULL AND outbox_id IS NULL AND ((kind='versioned_record' AND version_key IS NOT NULL AND length(version_key)>0) OR (kind='unversioned_record' AND version_key IS NULL)))
 OR (kind='provider_command' AND command_id IS NOT NULL AND tenant_id IS NOT NULL AND record_type IS NULL AND object_id IS NULL AND version_key IS NULL AND scope_id IS NULL AND notice_id IS NULL AND job_id IS NULL AND outbox_id IS NULL)
 OR (kind='service_notice' AND notice_id IS NOT NULL AND tenant_id IS NOT NULL AND record_type IS NULL AND object_id IS NULL AND version_key IS NULL AND scope_id IS NULL AND command_id IS NULL AND job_id IS NULL AND outbox_id IS NULL)
 OR (kind='job' AND job_id IS NOT NULL AND scope_id IS NOT NULL AND tenant_id IS NULL AND record_type IS NULL AND object_id IS NULL AND version_key IS NULL AND command_id IS NULL AND notice_id IS NULL AND outbox_id IS NULL)
 OR (kind='outbox' AND outbox_id IS NOT NULL AND scope_id IS NOT NULL AND record_type IS NULL AND object_id IS NULL AND version_key IS NULL AND command_id IS NULL AND notice_id IS NULL AND job_id IS NULL))
);
CREATE FUNCTION j1_contract.check_origin_reference() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE actual_tenant text; actual_scope text; found_origin boolean;
BEGIN
 IF NEW.kind IN ('versioned_record','unversioned_record') THEN
  SELECT EXISTS(SELECT 1 FROM g2_contract.validated_record WHERE record_type=NEW.record_type AND scope_id=NEW.scope_id AND tenant_id IS NOT DISTINCT FROM NEW.tenant_id AND object_id=NEW.object_id AND version_key=COALESCE(NEW.version_key,'')) INTO found_origin;
  IF found_origin IS NOT TRUE THEN RAISE EXCEPTION 'no actual typed semantic origin'; END IF;
 ELSIF NEW.kind='provider_command' THEN
  SELECT tenant_id INTO actual_tenant FROM g2_contract.provider_command WHERE command_id=NEW.command_id;
  IF actual_tenant IS DISTINCT FROM NEW.tenant_id THEN RAISE EXCEPTION 'command origin tenant mismatch'; END IF;
 ELSIF NEW.kind='service_notice' THEN
  SELECT tenant_id INTO actual_tenant FROM g2_contract.service_notice WHERE notice_id=NEW.notice_id;
  IF actual_tenant IS DISTINCT FROM NEW.tenant_id THEN RAISE EXCEPTION 'notice origin tenant mismatch'; END IF;
 ELSIF NEW.kind='job' THEN
  SELECT scope_id INTO actual_scope FROM j1_contract.job WHERE job_id=NEW.job_id;
  IF actual_scope IS DISTINCT FROM NEW.scope_id THEN RAISE EXCEPTION 'job origin scope mismatch'; END IF;
 ELSE
  SELECT scope_id,tenant_id INTO actual_scope,actual_tenant FROM g2_contract.outbox WHERE outbox_id=NEW.outbox_id;
  IF actual_scope IS DISTINCT FROM NEW.scope_id OR actual_tenant IS DISTINCT FROM NEW.tenant_id THEN RAISE EXCEPTION 'outbox origin scope/tenant mismatch'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER origin_reference_guard BEFORE INSERT OR UPDATE ON j1_contract.origin_reference FOR EACH ROW EXECUTE FUNCTION j1_contract.check_origin_reference();
CREATE TRIGGER immutable_origin_reference BEFORE UPDATE ON j1_contract.origin_reference FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE j1_contract.work_activity (
 activity_id g2_contract.nonempty PRIMARY KEY,
 work_item_id g2_contract.nonempty NOT NULL,
 authoritative_effect_ref g2_contract.nonempty NOT NULL REFERENCES j1_contract.origin_reference,
 root_ledger_id text REFERENCES j1_contract.root_budget,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 started_at timestamptz NOT NULL, ended_at timestamptz,
 active_seconds bigint CHECK(active_seconds>=0), wait_seconds bigint CHECK(wait_seconds>=0),
 CHECK(ended_at IS NULL OR ended_at>=started_at)
);
CREATE TABLE j1_contract.evaluation_readout (
 readout_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 frame_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 label_manifest_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 population_digest g2_contract.sha256 NOT NULL,
 input_manifest_digest g2_contract.sha256 NOT NULL,
 policy_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 frozen_at timestamptz NOT NULL,
 UNIQUE(readout_id,input_manifest_digest)
);
CREATE TRIGGER immutable_readout BEFORE UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE j1_contract.reliance_decision (
 decision_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 readout_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_readout,
 stage text NOT NULL CHECK(stage IN ('D-ENG','D-QUALITY','D-EXPERIMENT','D-PUBLIC-CLAIM','D-LAUNCH','D-SCALE')),
 current_evaluation_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 owner_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 expires_at timestamptz NOT NULL,
 decision text NOT NULL CHECK(decision IN ('allow','hold','revise','stop'))
);
REVOKE ALL ON SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
ALTER TABLE j1_contract.membership ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.membership FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.membership USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.credential ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.credential FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.credential USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.assent ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.assent FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.assent USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.invoice ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.invoice FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.invoice USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.reference_case ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.reference_case FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.reference_case USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.preference_tuple ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.preference_tuple FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.preference_tuple USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.preference_review ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.preference_review FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.preference_review USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE j1_contract.analytics_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.analytics_event FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON j1_contract.analytics_event USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));

-- The remaining typed projections land original G6/H5/I1/G7 identities.
CREATE TABLE j1_contract.evaluation_charter (
 charter_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 study_id g2_contract.nonempty NOT NULL, charter_version g2_contract.nonempty NOT NULL,
 authorization_id text REFERENCES j1_contract.document,
 root_ledger_id text REFERENCES j1_contract.root_budget,
 threshold_id text REFERENCES j1_contract.document, t0 timestamptz,
 UNIQUE(study_id,charter_version),
 CHECK(t0 IS NULL OR (authorization_id IS NOT NULL AND root_ledger_id IS NOT NULL))
);
CREATE TABLE j1_contract.evaluation_frame (
 frame_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_charter,
 UNIQUE(frame_id,charter_id)
);
CREATE TABLE j1_contract.evaluation_unit (
 unit_id g2_contract.nonempty NOT NULL,
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 resource_storage_id text REFERENCES g2_contract.validated_record,
 observation_storage_id text REFERENCES g2_contract.validated_record,
 accepted_batch_storage_id text REFERENCES g2_contract.validated_record,
 coverage_storage_id text REFERENCES g2_contract.validated_record,
 native_handle_storage_id text REFERENCES g2_contract.validated_record,
 resolution_storage_id text REFERENCES g2_contract.validated_record,
 case_storage_id text REFERENCES g2_contract.validated_record,
 event_storage_id text REFERENCES g2_contract.validated_record,
 publication_id text, publication_version text,
 tenant_id text REFERENCES g2_contract.tenant,
 reference_storage_id text REFERENCES g2_contract.validated_record,
 independent_budget_id text REFERENCES j1_contract.document,
 unresolved_reference_reason text,
 evidence_tier text NOT NULL CHECK(evidence_tier IN ('synthetic','native','human','mixed')),
 PRIMARY KEY(charter_id,frame_id,unit_id), UNIQUE(charter_id,unit_id),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id),
 FOREIGN KEY(publication_id,publication_version) REFERENCES g2_contract.publication MATCH FULL,
 CHECK((tenant_id IS NULL)=(reference_storage_id IS NULL)),
 CHECK(evidence_tier<>'native' OR (resource_storage_id IS NOT NULL AND observation_storage_id IS NOT NULL AND accepted_batch_storage_id IS NOT NULL AND coverage_storage_id IS NOT NULL)),
 CHECK((case_storage_id IS NOT NULL AND independent_budget_id IS NOT NULL) OR unresolved_reference_reason IS NOT NULL)
);
CREATE TABLE j1_contract.evaluation_label (
 label_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL,
 unit_id g2_contract.nonempty NOT NULL,
 dimension g2_contract.nonempty NOT NULL, rater_id g2_contract.nonempty NOT NULL,
 round bigint NOT NULL CHECK(round>=0),
 human_evidence_id text REFERENCES j1_contract.document,
 UNIQUE(charter_id,unit_id,dimension,rater_id,round),
 FOREIGN KEY(charter_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,unit_id)
);
ALTER TABLE j1_contract.evaluation_readout ADD FOREIGN KEY(charter_id) REFERENCES j1_contract.evaluation_charter;
ALTER TABLE j1_contract.evaluation_readout ADD FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id);
-- Descriptive readouts may have no adopted threshold; achievement/reliance cannot.
ALTER TABLE j1_contract.evaluation_readout ALTER COLUMN policy_id DROP NOT NULL;
CREATE TABLE j1_contract.work_item (
 work_item_id g2_contract.nonempty PRIMARY KEY,
 current_document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 observation_revision bigint NOT NULL CHECK(observation_revision>=0),
 trigger_origin_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.origin_reference,
 manual_duty_id g2_contract.nonempty NOT NULL,
 action g2_contract.nonempty NOT NULL,
 first_detected_at timestamptz NOT NULL,
 owner_id text REFERENCES j1_contract.principal,
 owner_missing_reason text,
 UNIQUE(trigger_origin_id,manual_duty_id,action),
 CHECK(owner_id IS NOT NULL OR owner_missing_reason IS NOT NULL)
);
CREATE TABLE j1_contract.economic_input (
 parameter_id g2_contract.nonempty NOT NULL, version g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL UNIQUE REFERENCES j1_contract.document,
 PRIMARY KEY(parameter_id,version)
);
CREATE TABLE j1_contract.cash_entry (
 entry_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 realm_id text REFERENCES j1_contract.provider_realm,
 invoice_key text REFERENCES j1_contract.invoice,
 line_id g2_contract.nonempty NOT NULL, payment_event_id g2_contract.nonempty NOT NULL,
 currency text NOT NULL CHECK(currency IN ('USD','CAD','GBP')),
 amount_minor bigint CHECK(amount_minor>=0), paid_at timestamptz,
 status text NOT NULL CHECK(status IN ('estimated','committed','paid','reconciled','unknown','disputed')),
 refund_of text REFERENCES j1_contract.cash_entry,
 UNIQUE NULLS NOT DISTINCT(realm_id,invoice_key,line_id,payment_event_id),
 CHECK(status NOT IN ('paid','reconciled') OR (amount_minor IS NOT NULL AND paid_at IS NOT NULL))
);
CREATE TABLE j1_contract.metric_window (
 metric g2_contract.nonempty NOT NULL, scope g2_contract.nonempty NOT NULL,
 window_start timestamptz NOT NULL, window_end timestamptz NOT NULL,
 evidence_version g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(metric,scope,window_start,window_end,evidence_version), CHECK(window_end>window_start)
);
CREATE TABLE j1_contract.budget_decision (
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 revision bigint NOT NULL CHECK(revision>=0), document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(root_ledger_id,revision)
);
CREATE TABLE j1_contract.release_candidate (
 candidate_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 product g2_contract.nonempty NOT NULL, target g2_contract.nonempty NOT NULL, version g2_contract.nonempty NOT NULL,
 candidate_digest g2_contract.sha256 NOT NULL,
 dependency_digest g2_contract.sha256 NOT NULL, build_digest g2_contract.sha256 NOT NULL,
 artifact_digest g2_contract.sha256 NOT NULL, support_digest g2_contract.sha256 NOT NULL,
 UNIQUE(product,target,version)
);
CREATE TABLE j1_contract.publication_authorization (
 authorization_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 candidate_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.release_candidate,
 signer_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 signer_generation bigint NOT NULL CHECK(signer_generation>=0),
 kind text NOT NULL CHECK(kind IN ('rights','security','publication')),
 expires_at timestamptz NOT NULL,
 UNIQUE(authorization_id,candidate_id,kind)
);
CREATE TABLE j1_contract.public_upload_attempt (
 candidate_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.release_candidate,
 attempt_number bigint NOT NULL CHECK(attempt_number>0),
 authorization_id g2_contract.nonempty NOT NULL,
 kind text NOT NULL DEFAULT 'publication' CHECK(kind='publication'),
 observed_state text NOT NULL CHECK(observed_state IN ('not_started','upload_unknown','confirmed','failed','reconciliation_hold')),
 receipt_id text REFERENCES j1_contract.document,
 PRIMARY KEY(candidate_id,attempt_number),
 FOREIGN KEY(authorization_id,candidate_id,kind) REFERENCES j1_contract.publication_authorization(authorization_id,candidate_id,kind),
 CHECK(observed_state<>'confirmed' OR receipt_id IS NOT NULL)
);
CREATE TABLE j1_contract.notice_binding (
 notice_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.service_notice,
 realm_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.provider_realm,
 outbox_id g2_contract.nonempty NOT NULL,
 executor_job_id g2_contract.nonempty NOT NULL,
 request_digest g2_contract.sha256 NOT NULL,
 provider_email_id text,
 first_handoff_at timestamptz, idempotency_expires_at timestamptz,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 FOREIGN KEY(outbox_id,executor_job_id) REFERENCES j1_contract.outbox_binding(outbox_id,executor_job_id),
 CHECK((first_handoff_at IS NULL)=(idempotency_expires_at IS NULL)),
 CHECK(idempotency_expires_at IS NULL OR idempotency_expires_at>first_handoff_at),
 UNIQUE(realm_id,provider_email_id)
);
CREATE TABLE j1_contract.provider_command_binding (
 command_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.provider_command,
 checkout_session_id text,
 provider_subscription_id text,
 provider_price_id text,
 request_digest g2_contract.sha256 NOT NULL,
 first_handoff_at timestamptz, idempotency_expires_at timestamptz,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 CHECK((first_handoff_at IS NULL)=(idempotency_expires_at IS NULL)),
 CHECK(idempotency_expires_at IS NULL OR idempotency_expires_at>first_handoff_at)
);
-- SQL TRUE tests reject absent/JSON-null identities instead of CHECK UNKNOWN.
CREATE FUNCTION j1_contract.check_preference_body() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE t j1_contract.preference_tuple%ROWTYPE;
BEGIN
 IF NEW.record_type <> 'F5.TenantCasePreference' THEN RETURN NEW; END IF;
 IF (jsonb_typeof(NEW.body->'tenant_id')='string'
     AND NEW.body->>'tenant_id'=NEW.tenant_id
     AND NEW.body#>>'{ref,id}'=NEW.object_id
     AND NEW.body#>>'{ref,version}'=NEW.version_key
     AND NEW.body->'use_as_shared_evidence'='false'::jsonb
     AND jsonb_typeof(NEW.body->'policy_binding')='object') IS NOT TRUE
 THEN RAISE EXCEPTION 'invalid private preference identity/policy'; END IF;
 SELECT * INTO t FROM j1_contract.preference_tuple
 WHERE tenant_id=NEW.tenant_id AND preference_id=NEW.object_id FOR UPDATE;
 IF NOT FOUND OR (NEW.body->>'tenant_reference_id'=t.reference_id AND NEW.body->>'case_public_id'=t.case_public_id AND NEW.scope_id=t.scope_id) IS NOT TRUE
 THEN RAISE EXCEPTION 'preference tuple mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER preference_body_guard BEFORE INSERT OR UPDATE ON g2_contract.validated_record FOR EACH ROW EXECUTE FUNCTION j1_contract.check_preference_body();
CREATE FUNCTION j1_contract.check_reference_relation() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r g2_contract.validated_record%ROWTYPE; b g2_contract.validated_record%ROWTYPE; c g2_contract.validated_record%ROWTYPE;
BEGIN
 SELECT * INTO r FROM g2_contract.validated_record WHERE storage_id=NEW.reference_storage_id;
 SELECT * INTO b FROM g2_contract.validated_record WHERE storage_id=NEW.binding_storage_id;
 SELECT * INTO c FROM g2_contract.validated_record WHERE storage_id=NEW.case_storage_id;
 IF (r.record_type='F3.TenantReference' AND r.tenant_id=NEW.tenant_id
 AND r.body->>'id'=NEW.reference_id AND r.body->>'tenant_id'=NEW.tenant_id
 AND r.body->>'match_state'='matched' AND (r.body->'matched_public_ids') ? NEW.case_public_id
 AND b.record_type='F3.PublicBindingVersion' AND b.body->>'public_id'=NEW.case_public_id
 AND b.body->>'version'=NEW.binding_version AND b.body->>'state' IN ('direct','alias')
 AND b.body->>'entity_type'='CommercialCase' AND (b.body->'target_ids') ? NEW.case_id
 AND c.record_type='F5.CaseVersion' AND c.body#>>'{ref,id}'=NEW.case_id AND c.body#>>'{ref,version}'=NEW.case_version) IS NOT TRUE
 THEN RAISE EXCEPTION 'unsupported reference binding case relation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reference_relation_guard BEFORE INSERT OR UPDATE ON j1_contract.reference_case FOR EACH ROW EXECUTE FUNCTION j1_contract.check_reference_relation();
CREATE FUNCTION j1_contract.check_preference_head() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r g2_contract.validated_record%ROWTYPE;
BEGIN
 IF NEW.head_storage_id IS NULL THEN RETURN NEW; END IF;
 SELECT * INTO r FROM g2_contract.validated_record WHERE storage_id=NEW.head_storage_id;
 IF (r.record_type='F5.TenantCasePreference' AND r.tenant_id=NEW.tenant_id AND r.scope_id=NEW.scope_id AND r.object_id=NEW.preference_id AND r.version_key=NEW.head_version
 AND r.body->>'tenant_reference_id'=NEW.reference_id AND r.body->>'case_public_id'=NEW.case_public_id) IS NOT TRUE
 THEN RAISE EXCEPTION 'wrong preference head'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER preference_head_guard BEFORE INSERT OR UPDATE ON j1_contract.preference_tuple FOR EACH ROW EXECUTE FUNCTION j1_contract.check_preference_head();
CREATE FUNCTION j1_contract.check_refund_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE inv j1_contract.invoice%ROWTYPE; other_reserved bigint; auth j1_contract.refund_authority%ROWTYPE;
BEGIN
 IF NEW.kind<>'refund' THEN RETURN NEW; END IF;
 SELECT * INTO inv FROM j1_contract.invoice WHERE invoice_key=NEW.invoice_key FOR UPDATE;
 SELECT * INTO auth FROM j1_contract.refund_authority WHERE decision_id=NEW.refund_decision_id FOR UPDATE;
 IF (inv.invoice_key IS NOT NULL AND auth.invoice_key=inv.invoice_key AND auth.authorized_minor>=NEW.amount_minor AND NEW.currency=inv.currency AND NEW.realm_id=inv.realm_id AND NEW.subscription_id=inv.subscription_id AND NEW.tenant_id=inv.tenant_id) IS NOT TRUE
 THEN RAISE EXCEPTION 'refund identity/authority mismatch'; END IF;
 IF NEW.state IN ('pending','submitted','unknown','reconciliation_hold') THEN
  IF NEW.reserved_refund_minor<>NEW.amount_minor THEN RAISE EXCEPTION 'unknown refund must reserve full amount'; END IF;
  SELECT COALESCE(sum(reserved_refund_minor),0) INTO other_reserved FROM g2_contract.provider_command WHERE invoice_key=NEW.invoice_key AND command_id<>NEW.command_id;
  -- Existing reservation may remain held when a dispute makes balance unknown;
  -- only a new/increased reservation requires fresh known capacity.
  IF TG_OP='INSERT' OR NEW.reserved_refund_minor>OLD.reserved_refund_minor THEN
   IF (inv.balance_state='known' AND inv.current_refundable_minor IS NOT NULL AND NEW.reserved_refund_minor+other_reserved<=inv.current_refundable_minor) IS NOT TRUE
   THEN RAISE EXCEPTION 'unknown or insufficient refundable capacity'; END IF;
  END IF;
 ELSE
  IF NEW.reserved_refund_minor<>0 THEN RAISE EXCEPTION 'settled refund reservation requires atomic reconciliation'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER refund_capacity_guard BEFORE INSERT OR UPDATE ON g2_contract.provider_command FOR EACH ROW EXECUTE FUNCTION j1_contract.check_refund_capacity();
CREATE FUNCTION j1_contract.command_identity_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF ROW(NEW.command_id,NEW.tenant_id,NEW.subscription_id,NEW.kind,NEW.business_key,NEW.request_fingerprint,NEW.amount_minor,NEW.currency,NEW.realm_id,NEW.invoice_key,NEW.refund_decision_id)
 IS DISTINCT FROM ROW(OLD.command_id,OLD.tenant_id,OLD.subscription_id,OLD.kind,OLD.business_key,OLD.request_fingerprint,OLD.amount_minor,OLD.currency,OLD.realm_id,OLD.invoice_key,OLD.refund_decision_id)
 THEN RAISE EXCEPTION 'command identity immutable'; END IF; RETURN NEW;
END $$;
CREATE TRIGGER provider_command_identity BEFORE UPDATE ON g2_contract.provider_command FOR EACH ROW EXECUTE FUNCTION j1_contract.command_identity_immutable();
-- Deletion is never granted by these immutability triggers. Exact independently
-- admitted retention/erasure writer is required; PUBLIC and gateway have no DML.
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;

CREATE TABLE j1_contract.schema_catalog (record_type g2_contract.nonempty PRIMARY KEY, schema_uri g2_contract.nonempty NOT NULL UNIQUE, schema_artifact_digest g2_contract.sha256 NOT NULL, UNIQUE(record_type,schema_uri));
INSERT INTO j1_contract.schema_catalog VALUES ('F1.KnownValue','urn:enargeia:schema:F1:1.0.0#/$defs/KnownValue','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.VersionRef','urn:enargeia:schema:F1:1.0.0#/$defs/VersionRef','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.EvidenceRef','urn:enargeia:schema:F1:1.0.0#/$defs/EvidenceRef','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.UseScope','urn:enargeia:schema:F1:1.0.0#/$defs/UseScope','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.Condition','urn:enargeia:schema:F1:1.0.0#/$defs/Condition','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.DimensionDecision','urn:enargeia:schema:F1:1.0.0#/$defs/DimensionDecision','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.SourceResource','urn:enargeia:schema:F1:1.0.0#/$defs/SourceResource','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.AdmissionDecision','urn:enargeia:schema:F1:1.0.0#/$defs/AdmissionDecision','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.FieldPolicy','urn:enargeia:schema:F1:1.0.0#/$defs/FieldPolicy','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.LifecycleTransition','urn:enargeia:schema:F1:1.0.0#/$defs/LifecycleTransition','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.UseEvaluation','urn:enargeia:schema:F1:1.0.0#/$defs/UseEvaluation','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.ExceptionCase','urn:enargeia:schema:F1:1.0.0#/$defs/ExceptionCase','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.CorrectionDirective','urn:enargeia:schema:F1:1.0.0#/$defs/CorrectionDirective','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.VersionRef','urn:enargeia:schema:F2:1.0.0#/$defs/VersionRef','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Unknown','urn:enargeia:schema:F2:1.0.0#/$defs/Unknown','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Counter','urn:enargeia:schema:F2:1.0.0#/$defs/Counter','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Clock','urn:enargeia:schema:F2:1.0.0#/$defs/Clock','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.PolicyBinding','urn:enargeia:schema:F2:1.0.0#/$defs/PolicyBinding','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Budget','urn:enargeia:schema:F2:1.0.0#/$defs/Budget','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.NativeCell','urn:enargeia:schema:F2:1.0.0#/$defs/NativeCell','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Frame','urn:enargeia:schema:F2:1.0.0#/$defs/Frame','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.AcquisitionContract','urn:enargeia:schema:F2:1.0.0#/$defs/AcquisitionContract','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.PartitionPlan','urn:enargeia:schema:F2:1.0.0#/$defs/PartitionPlan','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.RunPlan','urn:enargeia:schema:F2:1.0.0#/$defs/RunPlan','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.FetchAttempt','urn:enargeia:schema:F2:1.0.0#/$defs/FetchAttempt','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.EvidenceObject','urn:enargeia:schema:F2:1.0.0#/$defs/EvidenceObject','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.NativeObservation','urn:enargeia:schema:F2:1.0.0#/$defs/NativeObservation','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.ParseResult','urn:enargeia:schema:F2:1.0.0#/$defs/ParseResult','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.CompletenessAssessment','urn:enargeia:schema:F2:1.0.0#/$defs/CompletenessAssessment','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.AcceptanceDecision','urn:enargeia:schema:F2:1.0.0#/$defs/AcceptanceDecision','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.AcceptedBatch','urn:enargeia:schema:F2:1.0.0#/$defs/AcceptedBatch','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.ReplayPlan','urn:enargeia:schema:F2:1.0.0#/$defs/ReplayPlan','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.CoverageRecord','urn:enargeia:schema:F2:1.0.0#/$defs/CoverageRecord','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.FetchManifest','urn:enargeia:schema:F2:1.0.0#/$defs/FetchManifest','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1KnownValue','urn:enargeia:schema:F2:1.0.0#/$defs/F1KnownValue','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1VersionRef','urn:enargeia:schema:F2:1.0.0#/$defs/F1VersionRef','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1UseScope','urn:enargeia:schema:F2:1.0.0#/$defs/F1UseScope','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1UseEvaluation','urn:enargeia:schema:F2:1.0.0#/$defs/F1UseEvaluation','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.DurationMeasurement','urn:enargeia:schema:F2:1.0.0#/$defs/DurationMeasurement','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.TemporalAvailability','urn:enargeia:schema:F2:1.0.0#/$defs/TemporalAvailability','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.CommitPoint','urn:enargeia:schema:F3:1.0.0#/$defs/CommitPoint','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.KnowledgeInterval','urn:enargeia:schema:F3:1.0.0#/$defs/KnowledgeInterval','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TimeEndpoint','urn:enargeia:schema:F3:1.0.0#/$defs/TimeEndpoint','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TemporalExtent','urn:enargeia:schema:F3:1.0.0#/$defs/TemporalExtent','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.SubjectRef','urn:enargeia:schema:F3:1.0.0#/$defs/SubjectRef','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ScopedIdentifier','urn:enargeia:schema:F3:1.0.0#/$defs/ScopedIdentifier','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.NativeValue','urn:enargeia:schema:F3:1.0.0#/$defs/NativeValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TemporalValue','urn:enargeia:schema:F3:1.0.0#/$defs/TemporalValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.CodeValue','urn:enargeia:schema:F3:1.0.0#/$defs/CodeValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.QuantityValue','urn:enargeia:schema:F3:1.0.0#/$defs/QuantityValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.EntityLinkValue','urn:enargeia:schema:F3:1.0.0#/$defs/EntityLinkValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.SourceRecordHandle','urn:enargeia:schema:F3:1.0.0#/$defs/SourceRecordHandle','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.EntityAnchor','urn:enargeia:schema:F3:1.0.0#/$defs/EntityAnchor','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.AssertionVersion','urn:enargeia:schema:F3:1.0.0#/$defs/AssertionVersion','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ResolutionDecision','urn:enargeia:schema:F3:1.0.0#/$defs/ResolutionDecision','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.PublicBindingVersion','urn:enargeia:schema:F3:1.0.0#/$defs/PublicBindingVersion','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TenantReference','urn:enargeia:schema:F3:1.0.0#/$defs/TenantReference','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.PublicationRecord','urn:enargeia:schema:F3:1.0.0#/$defs/PublicationRecord','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ImpactBudget','urn:enargeia:schema:F3:1.0.0#/$defs/ImpactBudget','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.IdentityChangeSet','urn:enargeia:schema:F3:1.0.0#/$defs/IdentityChangeSet','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TemporalQuery','urn:enargeia:schema:F3:1.0.0#/$defs/TemporalQuery','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.QueryItem','urn:enargeia:schema:F3:1.0.0#/$defs/QueryItem','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.QueryResult','urn:enargeia:schema:F3:1.0.0#/$defs/QueryResult','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ResourceTargetRef','urn:enargeia:schema:F3:1.0.0#/$defs/ResourceTargetRef','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.PolicyGateFailure','urn:enargeia:schema:F3:1.0.0#/$defs/PolicyGateFailure','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.MappingRule','urn:enargeia:schema:F4:1.0.0#/$defs/MappingRule','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.MappingProfile','urn:enargeia:schema:F4:1.0.0#/$defs/MappingProfile','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ExecutionBudget','urn:enargeia:schema:F4:1.0.0#/$defs/ExecutionBudget','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ReviewBudget','urn:enargeia:schema:F4:1.0.0#/$defs/ReviewBudget','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.NormalizationRequest','urn:enargeia:schema:F4:1.0.0#/$defs/NormalizationRequest','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.AssertionProposal','urn:enargeia:schema:F4:1.0.0#/$defs/AssertionProposal','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.NormalizationResult','urn:enargeia:schema:F4:1.0.0#/$defs/NormalizationResult','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.OperationFailure','urn:enargeia:schema:F4:1.0.0#/$defs/OperationFailure','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.CandidateRequest','urn:enargeia:schema:F4:1.0.0#/$defs/CandidateRequest','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.PairCandidate','urn:enargeia:schema:F4:1.0.0#/$defs/PairCandidate','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.BlockAccounting','urn:enargeia:schema:F4:1.0.0#/$defs/BlockAccounting','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.CandidateSet','urn:enargeia:schema:F4:1.0.0#/$defs/CandidateSet','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ScoreEvidence','urn:enargeia:schema:F4:1.0.0#/$defs/ScoreEvidence','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.PairAssessment','urn:enargeia:schema:F4:1.0.0#/$defs/PairAssessment','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ConstraintCheck','urn:enargeia:schema:F4:1.0.0#/$defs/ConstraintCheck','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ConstraintReport','urn:enargeia:schema:F4:1.0.0#/$defs/ConstraintReport','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.AdjudicationLabel','urn:enargeia:schema:F4:1.0.0#/$defs/AdjudicationLabel','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.EvaluationSpec','urn:enargeia:schema:F4:1.0.0#/$defs/EvaluationSpec','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.MetricReadout','urn:enargeia:schema:F4:1.0.0#/$defs/MetricReadout','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.EvaluationResult','urn:enargeia:schema:F4:1.0.0#/$defs/EvaluationResult','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.CalibrationArtifact','urn:enargeia:schema:F4:1.0.0#/$defs/CalibrationArtifact','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.NativeLookupRequest','urn:enargeia:schema:F4:1.0.0#/$defs/NativeLookupRequest','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CauseDecision','urn:enargeia:schema:F5:1.0.0#/$defs/CauseDecision','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventRule','urn:enargeia:schema:F5:1.0.0#/$defs/EventRule','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CaseContent','urn:enargeia:schema:F5:1.0.0#/$defs/CaseContent','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CaseProposal','urn:enargeia:schema:F5:1.0.0#/$defs/CaseProposal','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CaseVersion','urn:enargeia:schema:F5:1.0.0#/$defs/CaseVersion','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventContent','urn:enargeia:schema:F5:1.0.0#/$defs/EventContent','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventProposal','urn:enargeia:schema:F5:1.0.0#/$defs/EventProposal','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventVersion','urn:enargeia:schema:F5:1.0.0#/$defs/EventVersion','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.MaterialityDecision','urn:enargeia:schema:F5:1.0.0#/$defs/MaterialityDecision','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.TenantCasePreference','urn:enargeia:schema:F5:1.0.0#/$defs/TenantCasePreference','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EvaluationBudget','urn:enargeia:schema:F5:1.0.0#/$defs/EvaluationBudget','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventEvaluationRequest','urn:enargeia:schema:F5:1.0.0#/$defs/EventEvaluationRequest','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventEvaluationResult','urn:enargeia:schema:F5:1.0.0#/$defs/EventEvaluationResult','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventChangeSet','urn:enargeia:schema:F5:1.0.0#/$defs/EventChangeSet','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.ChangeOperation','urn:enargeia:schema:F5:1.0.0#/$defs/ChangeOperation','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.DeliveryRecord','urn:enargeia:schema:F5:1.0.0#/$defs/DeliveryRecord','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.ContractSelector','urn:enargeia:schema:F5:1.0.0#/$defs/ContractSelector','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.StagedIdentityOverlay','urn:enargeia:schema:F5:1.0.0#/$defs/StagedIdentityOverlay','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.OccurrenceIdentityDecision','urn:enargeia:schema:F5:1.0.0#/$defs/OccurrenceIdentityDecision','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.ReservedAnchorProposal','urn:enargeia:schema:F5:1.0.0#/$defs/ReservedAnchorProposal','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.LineageInput','urn:enargeia:schema:F6:1.0.0#/$defs/LineageInput','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.LineageManifest','urn:enargeia:schema:F6:1.0.0#/$defs/LineageManifest','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.BarrierScope','urn:enargeia:schema:F6:1.0.0#/$defs/BarrierScope','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.ServingBarrier','urn:enargeia:schema:F6:1.0.0#/$defs/ServingBarrier','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.RetentionDisposition','urn:enargeia:schema:F6:1.0.0#/$defs/RetentionDisposition','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.LayerOutcome','urn:enargeia:schema:F6:1.0.0#/$defs/LayerOutcome','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.RecipientRepair','urn:enargeia:schema:F6:1.0.0#/$defs/RecipientRepair','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.PropagationBudget','urn:enargeia:schema:F6:1.0.0#/$defs/PropagationBudget','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.PropagationRun','urn:enargeia:schema:F6:1.0.0#/$defs/PropagationRun','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Error','urn:enargeia:schema:G2:1.0.0#/$defs/Error','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Scope','urn:enargeia:schema:G2:1.0.0#/$defs/Scope','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Coverage','urn:enargeia:schema:G2:1.0.0#/$defs/Coverage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CoverageResponse','urn:enargeia:schema:G2:1.0.0#/$defs/CoverageResponse','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeReferenceInput','urn:enargeia:schema:G2:1.0.0#/$defs/NativeReferenceInput','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.BaselineRequest','urn:enargeia:schema:G2:1.0.0#/$defs/BaselineRequest','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeField','urn:enargeia:schema:G2:1.0.0#/$defs/NativeField','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.AssertionView','urn:enargeia:schema:G2:1.0.0#/$defs/AssertionView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.EvidenceView','urn:enargeia:schema:G2:1.0.0#/$defs/EvidenceView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CaseView','urn:enargeia:schema:G2:1.0.0#/$defs/CaseView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.LookupItem','urn:enargeia:schema:G2:1.0.0#/$defs/LookupItem','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.BaselinePage','urn:enargeia:schema:G2:1.0.0#/$defs/BaselinePage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Change','urn:enargeia:schema:G2:1.0.0#/$defs/Change','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.PublicationGroup','urn:enargeia:schema:G2:1.0.0#/$defs/PublicationGroup','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ChangePage','urn:enargeia:schema:G2:1.0.0#/$defs/ChangePage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TenantReferenceView','urn:enargeia:schema:G2:1.0.0#/$defs/TenantReferenceView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ReferencePage','urn:enargeia:schema:G2:1.0.0#/$defs/ReferencePage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ExportRequest','urn:enargeia:schema:G2:1.0.0#/$defs/ExportRequest','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ExportStatus','urn:enargeia:schema:G2:1.0.0#/$defs/ExportStatus','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.UsageView','urn:enargeia:schema:G2:1.0.0#/$defs/UsageView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.SubscriptionView','urn:enargeia:schema:G2:1.0.0#/$defs/SubscriptionView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CancelRequest','urn:enargeia:schema:G2:1.0.0#/$defs/CancelRequest','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ServiceNotice','urn:enargeia:schema:G2:1.0.0#/$defs/ServiceNotice','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CursorState','urn:enargeia:schema:G2:1.0.0#/$defs/CursorState','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.UsageReservation','urn:enargeia:schema:G2:1.0.0#/$defs/UsageReservation','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ProviderCommand','urn:enargeia:schema:G2:1.0.0#/$defs/ProviderCommand','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ProviderReceipt','urn:enargeia:schema:G2:1.0.0#/$defs/ProviderReceipt','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CommitReceipt','urn:enargeia:schema:G2:1.0.0#/$defs/CommitReceipt','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TransactionGuard','urn:enargeia:schema:G2:1.0.0#/$defs/TransactionGuard','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ClockView','urn:enargeia:schema:G2:1.0.0#/$defs/ClockView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeCellView','urn:enargeia:schema:G2:1.0.0#/$defs/NativeCellView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.AvailabilityView','urn:enargeia:schema:G2:1.0.0#/$defs/AvailabilityView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CountView','urn:enargeia:schema:G2:1.0.0#/$defs/CountView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeIdentifier','urn:enargeia:schema:G2:1.0.0#/$defs/NativeIdentifier','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TemporalEndpointView','urn:enargeia:schema:G2:1.0.0#/$defs/TemporalEndpointView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TemporalView','urn:enargeia:schema:G2:1.0.0#/$defs/TemporalView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CommitView','urn:enargeia:schema:G2:1.0.0#/$defs/CommitView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ExportDocument','urn:enargeia:schema:G2:1.0.0#/$defs/ExportDocument','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.VisibilityBound','urn:enargeia:schema:G2:1.0.0#/$defs/VisibilityBound','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.UsageConsumer','urn:enargeia:schema:G2:1.0.0#/$defs/UsageConsumer','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.Principal','urn:enargeia:schema:G3:1.0.0#/$defs/Principal','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.Membership','urn:enargeia:schema:G3:1.0.0#/$defs/Membership','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.CredentialMetadata','urn:enargeia:schema:J1Security:1.0.0#/$defs/CredentialMetadata','0d29d7c641ea1c4775f803dd5208d8769d753eaff954a291462edfa1088fe756');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.SecurityContext','urn:enargeia:schema:J1Security:1.0.0#/$defs/SecurityContext','0d29d7c641ea1c4775f803dd5208d8769d753eaff954a291462edfa1088fe756');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.RecoveryRequest','urn:enargeia:schema:G3:1.0.0#/$defs/RecoveryRequest','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.AccountAction','urn:enargeia:schema:G3:1.0.0#/$defs/AccountAction','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.PrivateDisposition','urn:enargeia:schema:G3:1.0.0#/$defs/PrivateDisposition','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.ReleaseCheck','urn:enargeia:schema:J1Security:1.0.0#/$defs/ReleaseCheck','0d29d7c641ea1c4775f803dd5208d8769d753eaff954a291462edfa1088fe756');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.ThreatCase','urn:enargeia:schema:G3:1.0.0#/$defs/ThreatCase','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.CorrectionAuthority','urn:enargeia:schema:G3:1.0.0#/$defs/CorrectionAuthority','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.NoticeReleaseCheck','urn:enargeia:schema:G3:1.0.0#/$defs/NoticeReleaseCheck','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Dependency','urn:enargeia:schema:G4:1.0.0#/$defs/Dependency','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Limits','urn:enargeia:schema:G4:1.0.0#/$defs/Limits','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.JobSpec','urn:enargeia:schema:G4:1.0.0#/$defs/JobSpec','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Lease','urn:enargeia:schema:G4:1.0.0#/$defs/Lease','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Attempt','urn:enargeia:schema:G4:1.0.0#/$defs/Attempt','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.BudgetLedger','urn:enargeia:schema:G4:1.0.0#/$defs/BudgetLedger','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.AgentTask','urn:enargeia:schema:G4:1.0.0#/$defs/AgentTask','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.AgentResult','urn:enargeia:schema:G4:1.0.0#/$defs/AgentResult','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.RepairProposal','urn:enargeia:schema:G4:1.0.0#/$defs/RepairProposal','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.ReleaseDecision','urn:enargeia:schema:G4:1.0.0#/$defs/ReleaseDecision','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.ApprovalEvidence','urn:enargeia:schema:G4:1.0.0#/$defs/ApprovalEvidence','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.CancellationScope','urn:enargeia:schema:G4:1.0.0#/$defs/CancellationScope','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.LeaseScope','urn:enargeia:schema:G4:1.0.0#/$defs/LeaseScope','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.StagingAttempt','urn:enargeia:schema:G4:1.0.0#/$defs/StagingAttempt','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.WitnessEnvelope','urn:enargeia:schema:G5:1.0.0#/$defs/WitnessEnvelope','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.FreshWitnessRead','urn:enargeia:schema:G5:1.0.0#/$defs/FreshWitnessRead','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.ControlMutation','urn:enargeia:schema:G5:1.0.0#/$defs/ControlMutation','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.EffectWitness','urn:enargeia:schema:G5:1.0.0#/$defs/EffectWitness','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.RestoreManifest','urn:enargeia:schema:G5:1.0.0#/$defs/RestoreManifest','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.RestoreReadiness','urn:enargeia:schema:G5:1.0.0#/$defs/RestoreReadiness','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.MigrationPlan','urn:enargeia:schema:G5:1.0.0#/$defs/MigrationPlan','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.MetricObservation','urn:enargeia:schema:G5:1.0.0#/$defs/MetricObservation','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.IntentFrontierEvidence','urn:enargeia:schema:G5:1.0.0#/$defs/IntentFrontierEvidence','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G7.ReleaseCandidate','urn:enargeia:schema:G7:1.0.0','ddba02069124aff5c3f65b76540981a0f396359a6c664588bd604b38c5cee999');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.Offer','urn:enargeia:schema:J1:1.0.0#/$defs/Offer','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PurchaseRequest','urn:enargeia:schema:J1:1.0.0#/$defs/PurchaseRequest','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PurchaseView','urn:enargeia:schema:J1:1.0.0#/$defs/PurchaseView','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PreferenceRequest','urn:enargeia:schema:J1:1.0.0#/$defs/PreferenceRequest','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PreferenceView','urn:enargeia:schema:J1:1.0.0#/$defs/PreferenceView','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderRealm','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderRealm','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderCommandBinding','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderCommandBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderReceiptBinding','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderReceiptBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.InvoiceSnapshot','urn:enargeia:schema:J1:1.0.0#/$defs/InvoiceSnapshot','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.RefundAuthority','urn:enargeia:schema:J1:1.0.0#/$defs/RefundAuthority','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.NoticeBinding','urn:enargeia:schema:J1:1.0.0#/$defs/NoticeBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.WorkItem','urn:enargeia:schema:J1:1.0.0#/$defs/WorkItem','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.DecisionPreview','urn:enargeia:schema:J1:1.0.0#/$defs/DecisionPreview','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EconomicInput','urn:enargeia:schema:J1:1.0.0#/$defs/EconomicInput','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.CashEntry','urn:enargeia:schema:J1:1.0.0#/$defs/CashEntry','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.WorkEntry','urn:enargeia:schema:J1:1.0.0#/$defs/WorkEntry','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.WaitOutcome','urn:enargeia:schema:J1:1.0.0#/$defs/WaitOutcome','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.MetricWindow','urn:enargeia:schema:J1:1.0.0#/$defs/MetricWindow','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationCharter','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationCharter','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationUnit','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationUnit','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationLabel','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationLabel','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.LockedReadout','urn:enargeia:schema:J1:1.0.0#/$defs/LockedReadout','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.RelianceDecision','urn:enargeia:schema:J1:1.0.0#/$defs/RelianceDecision','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PublicationAuthorization','urn:enargeia:schema:J1:1.0.0#/$defs/PublicationAuthorization','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
ALTER TABLE j1_contract.document ADD FOREIGN KEY(record_type,schema_uri) REFERENCES j1_contract.schema_catalog(record_type,schema_uri);
ALTER TABLE j1_contract.document ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.document FORCE ROW LEVEL SECURITY;
CREATE POLICY document_tenant_isolation ON j1_contract.document USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
CREATE FUNCTION j1_contract.check_document_authority_refs() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE u g2_contract.validated_record%ROWTYPE; r g2_contract.validated_record%ROWTYPE;
BEGIN
 SELECT * INTO u FROM g2_contract.validated_record WHERE storage_id=NEW.policy_binding_id;
 SELECT * INTO r FROM g2_contract.validated_record WHERE storage_id=NEW.retention_disposition_id;
 IF (u.record_type='F1.UseEvaluation' AND r.record_type='F6.RetentionDisposition') IS NOT TRUE
 THEN RAISE EXCEPTION 'document needs actual typed use evaluation and retention disposition'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER document_authority_refs BEFORE INSERT ON j1_contract.document FOR EACH ROW EXECUTE FUNCTION j1_contract.check_document_authority_refs();
-- policy_binding_id above names an actual F1.UseEvaluation storage row; no new
-- independently grantable PolicyBinding object or rights boolean is created.
ALTER TABLE g2_contract.validated_record ADD UNIQUE(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN resource_storage_id_type text NOT NULL DEFAULT 'F1.SourceResource' CHECK(resource_storage_id_type='F1.SourceResource');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(resource_storage_id,resource_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN observation_storage_id_type text NOT NULL DEFAULT 'F2.NativeObservation' CHECK(observation_storage_id_type='F2.NativeObservation');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(observation_storage_id,observation_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN accepted_batch_storage_id_type text NOT NULL DEFAULT 'F2.AcceptedBatch' CHECK(accepted_batch_storage_id_type='F2.AcceptedBatch');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(accepted_batch_storage_id,accepted_batch_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN coverage_storage_id_type text NOT NULL DEFAULT 'F2.CoverageRecord' CHECK(coverage_storage_id_type='F2.CoverageRecord');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(coverage_storage_id,coverage_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN native_handle_storage_id_type text NOT NULL DEFAULT 'F3.SourceRecordHandle' CHECK(native_handle_storage_id_type='F3.SourceRecordHandle');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(native_handle_storage_id,native_handle_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN resolution_storage_id_type text NOT NULL DEFAULT 'F3.ResolutionDecision' CHECK(resolution_storage_id_type='F3.ResolutionDecision');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(resolution_storage_id,resolution_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN case_storage_id_type text NOT NULL DEFAULT 'F5.CaseVersion' CHECK(case_storage_id_type='F5.CaseVersion');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(case_storage_id,case_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN event_storage_id_type text NOT NULL DEFAULT 'F5.EventVersion' CHECK(event_storage_id_type='F5.EventVersion');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(event_storage_id,event_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN reference_storage_id_type text NOT NULL DEFAULT 'F3.TenantReference' CHECK(reference_storage_id_type='F3.TenantReference');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(reference_storage_id,reference_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
CREATE TRIGGER immutable_evaluation_charter BEFORE UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_evaluation_frame BEFORE UPDATE ON j1_contract.evaluation_frame FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_evaluation_unit BEFORE UPDATE ON j1_contract.evaluation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_evaluation_label BEFORE UPDATE ON j1_contract.evaluation_label FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_release_candidate BEFORE UPDATE ON j1_contract.release_candidate FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_publication_authorization BEFORE UPDATE ON j1_contract.publication_authorization FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_economic_input BEFORE UPDATE ON j1_contract.economic_input FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;

INSERT INTO j1_contract.schema_catalog VALUES ('J1.MailboxVerification','urn:enargeia:schema:J1:1.0.0#/$defs/MailboxVerification','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.check_publication_member() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p g2_contract.publication%ROWTYPE; v g2_contract.serving_projection%ROWTYPE; b g2_contract.validated_record%ROWTYPE; c g2_contract.validated_record%ROWTYPE; found_case boolean;
BEGIN
 SELECT * INTO p FROM g2_contract.publication WHERE publication_id=NEW.publication_id AND version=NEW.publication_version;
 SELECT * INTO v FROM g2_contract.serving_projection WHERE projection_id=NEW.projection_id;
 SELECT * INTO b FROM g2_contract.validated_record WHERE storage_id=NEW.binding_storage_id;
 SELECT * INTO c FROM g2_contract.validated_record WHERE storage_id=NEW.case_storage_id;
 IF (p.projection_storage_id=NEW.projection_id AND p.scope_id=v.scope_id AND v.payload_sha256=NEW.manifest_digest
 AND b.record_type='F3.PublicBindingVersion' AND b.body->>'entity_type'='CommercialCase' AND b.body->>'public_id'=NEW.case_public_id
 AND b.body->>'version'=NEW.binding_version AND (b.body->'target_ids') ? NEW.case_id
 AND c.record_type='F5.CaseVersion' AND c.body#>>'{ref,id}'=NEW.case_id AND c.body#>>'{ref,version}'=NEW.case_version) IS NOT TRUE
 THEN RAISE EXCEPTION 'unrelated publication evidence'; END IF;
 SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(CASE WHEN v.schema_name='PublicationGroup' THEN v.payload->'operations' WHEN v.schema_name='CaseView' THEN jsonb_build_array(jsonb_build_object('case',v.payload)) ELSE '[]'::jsonb END) AS x(op)
 WHERE op#>>'{case,public_id}'=NEW.case_public_id AND op#>>'{case,binding_version}'=NEW.binding_version
 AND op#>>'{case,case_ref,id}'=NEW.case_id AND op#>>'{case,case_ref,version}'=NEW.case_version
 AND op#>>'{case,publication_ref,id}'=NEW.publication_id AND op#>>'{case,publication_ref,version}'=NEW.publication_version) INTO found_case;
 IF found_case IS NOT TRUE THEN RAISE EXCEPTION 'case absent from exact publication projection'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER publication_member_guard BEFORE INSERT OR UPDATE ON j1_contract.publication_case_member FOR EACH ROW EXECUTE FUNCTION j1_contract.check_publication_member();
CREATE FUNCTION j1_contract.check_principal_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE; m j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO d FROM j1_contract.document WHERE document_id=NEW.document_id;
 IF (d.record_type='G3.Principal' AND d.body->>'principal_id'=NEW.principal_id AND (d.body->>'security_generation')::bigint=NEW.generation AND d.body->>'state'=NEW.state) IS NOT TRUE
 THEN RAISE EXCEPTION 'principal evidence mismatch'; END IF;
 IF NEW.state='active' THEN
  SELECT * INTO m FROM j1_contract.document WHERE document_id=NEW.verified_mailbox_evidence_id;
  IF (m.record_type='J1.MailboxVerification' AND m.body->>'principal_id'=NEW.principal_id AND m.body->>'mailbox_ref'=d.body->>'verified_email_ref' AND m.body->>'method'='single_use_mailbox_challenge') IS NOT TRUE
  THEN RAISE EXCEPTION 'mailbox proof belongs to another principal or mailbox'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER principal_evidence_guard BEFORE INSERT OR UPDATE ON j1_contract.principal FOR EACH ROW EXECUTE FUNCTION j1_contract.check_principal_evidence();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.Assent','urn:enargeia:schema:J1:1.0.0#/$defs/Assent','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.AdoptionDecision','urn:enargeia:schema:J1:1.0.0#/$defs/AdoptionDecision','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderAdmission','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderAdmission','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationFrame','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationFrame','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.LabelManifest','urn:enargeia:schema:J1:1.0.0#/$defs/LabelManifest','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ThresholdPolicy','urn:enargeia:schema:J1:1.0.0#/$defs/ThresholdPolicy','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.IndependentBudget','urn:enargeia:schema:J1:1.0.0#/$defs/IndependentBudget','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.HumanEvidence','urn:enargeia:schema:J1:1.0.0#/$defs/HumanEvidence','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.UploadReceipt','urn:enargeia:schema:J1:1.0.0#/$defs/UploadReceipt','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.BudgetDecision','urn:enargeia:schema:J1:1.0.0#/$defs/BudgetDecision','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.typed_document_reference() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE ref_id text; record_name text;
BEGIN
 ref_id=to_jsonb(NEW)->>TG_ARGV[0];
 IF ref_id IS NULL THEN RETURN NEW; END IF;
 SELECT record_type INTO record_name FROM j1_contract.document WHERE document_id=ref_id;
 IF record_name IS DISTINCT FROM TG_ARGV[1] THEN RAISE EXCEPTION 'wrong document type for %.%',TG_TABLE_NAME,TG_ARGV[0]; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER type_membership_document_id BEFORE INSERT OR UPDATE ON j1_contract.membership FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','G3.Membership');
CREATE TRIGGER type_credential_metadata_id BEFORE INSERT OR UPDATE ON j1_contract.credential FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('metadata_id','G3.CredentialMetadata');
CREATE TRIGGER type_job_job_document_id BEFORE INSERT OR UPDATE ON j1_contract.job FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('job_document_id','G4.JobSpec');
CREATE TRIGGER type_cancellation_scope_authority_id BEFORE INSERT OR UPDATE ON j1_contract.cancellation_scope FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('authority_id','G4.CancellationScope');
CREATE TRIGGER type_root_budget_approved_limits_id BEFORE INSERT OR UPDATE ON j1_contract.root_budget FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('approved_limits_id','G4.Limits');
CREATE TRIGGER type_staging_attempt_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.staging_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','G4.StagingAttempt');
CREATE TRIGGER type_control_intent_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.control_intent FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','G5.ControlMutation');
CREATE TRIGGER type_recovery_floor_witness_id BEFORE INSERT OR UPDATE ON j1_contract.recovery_floor FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('witness_id','G5.WitnessEnvelope');
CREATE TRIGGER type_effect_witness_binding_witness_id BEFORE INSERT OR UPDATE ON j1_contract.effect_witness_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('witness_id','G5.EffectWitness');
CREATE TRIGGER type_offer_document_id BEFORE INSERT OR UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.Offer');
CREATE TRIGGER type_offer_public_preview_id BEFORE INSERT OR UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('public_preview_id','G7.ReleaseCandidate');
CREATE TRIGGER type_offer_adoption_id BEFORE INSERT OR UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('adoption_id','J1.AdoptionDecision');
CREATE TRIGGER type_assent_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.assent FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.Assent');
CREATE TRIGGER type_provider_realm_admission_id BEFORE INSERT OR UPDATE ON j1_contract.provider_realm FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('admission_id','J1.ProviderAdmission');
CREATE TRIGGER type_invoice_reconciliation_id BEFORE INSERT OR UPDATE ON j1_contract.invoice FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('reconciliation_id','J1.InvoiceSnapshot');
CREATE TRIGGER type_refund_authority_decision_id BEFORE INSERT OR UPDATE ON j1_contract.refund_authority FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('decision_id','J1.RefundAuthority');
CREATE TRIGGER type_work_activity_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.work_activity FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.WorkEntry');
CREATE TRIGGER type_evaluation_charter_charter_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('charter_id','J1.EvaluationCharter');
CREATE TRIGGER type_evaluation_charter_authorization_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('authorization_id','J1.AdoptionDecision');
CREATE TRIGGER type_evaluation_charter_threshold_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('threshold_id','J1.ThresholdPolicy');
CREATE TRIGGER type_evaluation_frame_frame_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_frame FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('frame_id','J1.EvaluationFrame');
CREATE TRIGGER type_evaluation_unit_document_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.EvaluationUnit');
CREATE TRIGGER type_evaluation_unit_independent_budget_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('independent_budget_id','J1.IndependentBudget');
CREATE TRIGGER type_evaluation_label_label_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_label FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('label_id','J1.EvaluationLabel');
CREATE TRIGGER type_evaluation_label_human_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_label FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('human_evidence_id','J1.HumanEvidence');
CREATE TRIGGER type_evaluation_readout_readout_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('readout_id','J1.LockedReadout');
CREATE TRIGGER type_evaluation_readout_label_manifest_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('label_manifest_id','J1.LabelManifest');
CREATE TRIGGER type_evaluation_readout_policy_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('policy_id','J1.ThresholdPolicy');
CREATE TRIGGER type_reliance_decision_decision_id BEFORE INSERT OR UPDATE ON j1_contract.reliance_decision FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('decision_id','J1.RelianceDecision');
CREATE TRIGGER type_work_item_work_item_id BEFORE INSERT OR UPDATE ON j1_contract.work_item FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('current_document_id','J1.WorkItem');
CREATE TRIGGER type_economic_input_document_id BEFORE INSERT OR UPDATE ON j1_contract.economic_input FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.EconomicInput');
CREATE TRIGGER type_cash_entry_entry_id BEFORE INSERT OR UPDATE ON j1_contract.cash_entry FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('entry_id','J1.CashEntry');
CREATE TRIGGER type_metric_window_document_id BEFORE INSERT OR UPDATE ON j1_contract.metric_window FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.MetricWindow');
CREATE TRIGGER type_budget_decision_document_id BEFORE INSERT OR UPDATE ON j1_contract.budget_decision FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.BudgetDecision');
CREATE TRIGGER type_release_candidate_candidate_id BEFORE INSERT OR UPDATE ON j1_contract.release_candidate FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('candidate_id','G7.ReleaseCandidate');
CREATE TRIGGER type_publication_authorization_authorization_id BEFORE INSERT OR UPDATE ON j1_contract.publication_authorization FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('authorization_id','J1.PublicationAuthorization');
CREATE TRIGGER type_public_upload_attempt_receipt_id BEFORE INSERT OR UPDATE ON j1_contract.public_upload_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('receipt_id','J1.UploadReceipt');
CREATE TRIGGER type_notice_binding_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.notice_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.NoticeBinding');
CREATE TRIGGER type_provider_command_binding_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.provider_command_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.ProviderCommandBinding');
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;

-- J1-R1/R2/R3/R4 grouped successor deltas; proposed empty-schema design only.
ALTER TABLE g2_contract.semantic_head ADD CHECK(record_type<>'F5.TenantCasePreference');
-- The tenant-qualified preference_tuple is the sole preference head authority.
ALTER TABLE g2_contract.validated_record ADD UNIQUE(storage_id,tenant_id,record_type,object_id,version_key);
ALTER TABLE j1_contract.preference_tuple ADD COLUMN head_record_type text NOT NULL DEFAULT 'F5.TenantCasePreference' CHECK(head_record_type='F5.TenantCasePreference');
ALTER TABLE j1_contract.preference_tuple ADD FOREIGN KEY(head_storage_id,tenant_id,head_record_type,preference_id,head_version) REFERENCES g2_contract.validated_record(storage_id,tenant_id,record_type,object_id,version_key);
ALTER TABLE g2_contract.provider_command ADD UNIQUE(refund_decision_id);
-- An authorized amount is consumed by one immutable command, even after it settles.
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN analytic_role text NOT NULL CHECK(analytic_role IN ('development_training','calibration_development_validation','untouched_representative_test','purposive_challenge'));
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN study_timing text NOT NULL CHECK(study_timing IN ('retrospective','prospective'));
ALTER TABLE j1_contract.evaluation_label ADD COLUMN truth_verdict text NOT NULL CHECK(truth_verdict IN ('supported','contradicted','uncertain','undecidable','unavailable','not_applicable'));
ALTER TABLE j1_contract.evaluation_label ADD COLUMN materiality_score text NOT NULL CHECK(materiality_score IN ('supported_no_material_error','material_error','minor_error_only','unresolved','not_applicable'));
ALTER TABLE j1_contract.evaluation_label ADD COLUMN uncertainty_reason text;
ALTER TABLE j1_contract.evaluation_label ADD CHECK(truth_verdict NOT IN ('uncertain','undecidable','unavailable') OR (materiality_score='unresolved' AND uncertainty_reason IS NOT NULL AND length(uncertainty_reason)>0));
CREATE TABLE j1_contract.reconciliation_unit (
 unit_id g2_contract.nonempty PRIMARY KEY,
 realm_id g2_contract.nonempty NOT NULL,
 subscription_id g2_contract.nonempty NOT NULL,
 tenant_id g2_contract.nonempty NOT NULL,
 current_generation bigint NOT NULL CHECK(current_generation>=0),
 current_token text, incarnation g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('idle','issued','unknown','inconsistent','applied')),
 UNIQUE(realm_id,subscription_id), UNIQUE(unit_id,realm_id,subscription_id,tenant_id),
 FOREIGN KEY(subscription_id,tenant_id,realm_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id,realm_id),
 CHECK((current_generation=0)=(current_token IS NULL))
);
CREATE TABLE j1_contract.reconciliation_attempt (
 unit_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.reconciliation_unit,
 generation bigint NOT NULL CHECK(generation>0), request_token g2_contract.nonempty NOT NULL UNIQUE,
 incarnation g2_contract.nonempty NOT NULL,
 root_ledger_id g2_contract.nonempty NOT NULL,
 executor_job_id g2_contract.nonempty NOT NULL,
 lease_fence bigint NOT NULL CHECK(lease_fence>0),
 issued_at timestamptz NOT NULL, deadline timestamptz NOT NULL CHECK(deadline>issued_at),
 request_manifest_digest g2_contract.sha256 NOT NULL,
 state text NOT NULL CHECK(state IN ('issued','unknown','inconsistent','applied','superseded')),
 observation_digest text CHECK(observation_digest IS NULL OR observation_digest ~ '^[a-f0-9]{64}$'),
 observed_start timestamptz, observed_end timestamptz,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(unit_id,generation), UNIQUE(unit_id,generation,request_token),
 FOREIGN KEY(executor_job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id),
 CHECK((observed_start IS NULL)=(observed_end IS NULL)),
 CHECK(observed_end IS NULL OR (observed_end>=observed_start AND observed_start>=issued_at AND observed_end<=deadline)),
 CHECK(state<>'applied' OR (observation_digest IS NOT NULL AND observed_end IS NOT NULL))
);
ALTER TABLE j1_contract.reconciliation_unit ADD FOREIGN KEY(unit_id,current_generation,current_token) REFERENCES j1_contract.reconciliation_attempt(unit_id,generation,request_token) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE j1_contract.invoice ADD COLUMN reconciliation_unit_id text;
ALTER TABLE j1_contract.invoice ADD COLUMN reconciliation_generation bigint;
ALTER TABLE j1_contract.invoice ADD COLUMN reconciliation_token text;
ALTER TABLE j1_contract.invoice ADD FOREIGN KEY(reconciliation_unit_id,realm_id,subscription_id,tenant_id) REFERENCES j1_contract.reconciliation_unit(unit_id,realm_id,subscription_id,tenant_id);
ALTER TABLE j1_contract.invoice ADD FOREIGN KEY(reconciliation_unit_id,reconciliation_generation,reconciliation_token) REFERENCES j1_contract.reconciliation_attempt(unit_id,generation,request_token) MATCH FULL;
CREATE TRIGGER reconciliation_evidence_type BEFORE INSERT OR UPDATE ON j1_contract.reconciliation_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.ReconciliationAttempt');
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
CREATE TABLE j1_contract.work_effect (
 work_item_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.work_item,
 effect_origin_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.origin_reference,
 PRIMARY KEY(work_item_id,effect_origin_id)
);
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
ALTER TABLE j1_contract.work_activity ADD FOREIGN KEY(work_item_id) REFERENCES j1_contract.work_item;
CREATE FUNCTION j1_contract.work_head_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO d FROM j1_contract.document WHERE document_id=NEW.current_document_id;
 IF (d.record_type='J1.WorkItem' AND d.body->>'work_id'=NEW.work_item_id AND (d.body->>'observation_revision')::bigint=NEW.observation_revision AND (d.body->>'first_detected_at')::timestamptz=NEW.first_detected_at) IS NOT TRUE THEN RAISE EXCEPTION 'work projection identity mismatch'; END IF;
 IF TG_OP='UPDATE' AND (ROW(NEW.work_item_id,NEW.trigger_origin_id,NEW.manual_duty_id,NEW.action,NEW.first_detected_at) IS DISTINCT FROM ROW(OLD.work_item_id,OLD.trigger_origin_id,OLD.manual_duty_id,OLD.action,OLD.first_detected_at) OR NEW.observation_revision<=OLD.observation_revision) THEN RAISE EXCEPTION 'work origin/first age immutable; append newer work observation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER work_head_identity BEFORE INSERT OR UPDATE ON j1_contract.work_item FOR EACH ROW EXECUTE FUNCTION j1_contract.work_head_guard();
CREATE FUNCTION j1_contract.reconciliation_generation_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.current_generation<OLD.current_generation OR NEW.current_generation>OLD.current_generation+1 THEN RAISE EXCEPTION 'invalid reconciliation generation'; END IF;
 IF NEW.current_generation=OLD.current_generation AND ROW(NEW.current_token,NEW.incarnation) IS DISTINCT FROM ROW(OLD.current_token,OLD.incarnation) THEN RAISE EXCEPTION 'changed current request identity'; END IF;
 IF NEW.current_generation>OLD.current_generation AND (NEW.current_token IS NOT DISTINCT FROM OLD.current_token OR NEW.state<>'issued') THEN RAISE EXCEPTION 'new generation requires fresh token and issued state'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_generation BEFORE UPDATE ON j1_contract.reconciliation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.reconciliation_generation_guard();
CREATE FUNCTION j1_contract.invoice_reconciliation_fence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE u j1_contract.reconciliation_unit%ROWTYPE; a j1_contract.reconciliation_attempt%ROWTYPE;
BEGIN
 IF NEW.balance_state<>'known' THEN RETURN NEW; END IF;
 SELECT * INTO u FROM j1_contract.reconciliation_unit WHERE unit_id=NEW.reconciliation_unit_id FOR UPDATE;
 SELECT * INTO a FROM j1_contract.reconciliation_attempt WHERE unit_id=NEW.reconciliation_unit_id AND generation=NEW.reconciliation_generation;
 IF (u.current_generation=NEW.reconciliation_generation AND u.current_token=NEW.reconciliation_token AND a.request_token=u.current_token AND a.incarnation=u.incarnation AND u.state IN ('issued','unknown','applied') AND a.state IN ('issued','unknown','applied') AND clock_timestamp()<=a.deadline) IS NOT TRUE THEN RAISE EXCEPTION 'stale or expired invoice reconciliation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER invoice_generation_fence BEFORE INSERT OR UPDATE ON j1_contract.invoice FOR EACH ROW EXECUTE FUNCTION j1_contract.invoice_reconciliation_fence();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
CREATE FUNCTION j1_contract.preference_tuple_scope_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM j1_contract.reference_case WHERE tenant_id=NEW.tenant_id AND reference_id=NEW.reference_id AND case_public_id=NEW.case_public_id AND scope_id=NEW.scope_id) THEN RAISE EXCEPTION 'private tuple scope differs from actual reference relation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER preference_scope BEFORE INSERT OR UPDATE ON j1_contract.preference_tuple FOR EACH ROW EXECUTE FUNCTION j1_contract.preference_tuple_scope_guard();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ReconciliationAttempt','urn:enargeia:schema:J1:1.0.0#/$defs/ReconciliationAttempt','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE TABLE j1_contract.evaluation_opportunity (
 charter_id g2_contract.nonempty NOT NULL,
 unit_id g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 disposition text NOT NULL CHECK(disposition IN ('released','safe_abstention','failed_no_output')),
 usefulness text NOT NULL CHECK(usefulness IN ('useful','not_useful','unresolved')),
 output_origin_id text REFERENCES j1_contract.origin_reference,
 unresolved_reference_reason text,
 PRIMARY KEY(charter_id,unit_id),
 FOREIGN KEY(charter_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,unit_id),
 CHECK(output_origin_id IS NOT NULL OR (unresolved_reference_reason IS NOT NULL AND length(unresolved_reference_reason)>0))
);
CREATE TABLE j1_contract.evaluation_label_prior (
 label_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_label,
 prior_label_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_label,
 PRIMARY KEY(label_id,prior_label_id), CHECK(label_id<>prior_label_id)
);
ALTER TABLE j1_contract.evaluation_label ADD UNIQUE(label_id,charter_id,unit_id,dimension);
CREATE TABLE j1_contract.label_manifest (
 manifest_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 digest g2_contract.sha256 NOT NULL,
 frozen_at timestamptz NOT NULL,
 UNIQUE(manifest_id,charter_id,frame_id),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id)
);
CREATE TABLE j1_contract.label_manifest_member (
 manifest_id g2_contract.nonempty NOT NULL,
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 unit_id g2_contract.nonempty NOT NULL,
 dimension g2_contract.nonempty NOT NULL,
 label_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(manifest_id,unit_id,dimension),
 FOREIGN KEY(manifest_id,charter_id,frame_id) REFERENCES j1_contract.label_manifest(manifest_id,charter_id,frame_id),
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,frame_id,unit_id),
 FOREIGN KEY(label_id,charter_id,unit_id,dimension) REFERENCES j1_contract.evaluation_label(label_id,charter_id,unit_id,dimension)
);
ALTER TABLE j1_contract.evaluation_readout ADD FOREIGN KEY(label_manifest_id,charter_id,frame_id) REFERENCES j1_contract.label_manifest(manifest_id,charter_id,frame_id);
CREATE TRIGGER opportunity_type BEFORE INSERT OR UPDATE ON j1_contract.evaluation_opportunity FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.EvaluationOpportunity');
CREATE TRIGGER label_manifest_type BEFORE INSERT OR UPDATE ON j1_contract.label_manifest FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('manifest_id','J1.LabelManifest');
CREATE TRIGGER immutable_opportunity BEFORE UPDATE ON j1_contract.evaluation_opportunity FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_label_manifest BEFORE UPDATE ON j1_contract.label_manifest FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_label_manifest_member BEFORE UPDATE ON j1_contract.label_manifest_member FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
CREATE TABLE j1_contract.evaluation_followup (
 followup_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 revision bigint NOT NULL CHECK(revision>=0),
 prior_followup_id text REFERENCES j1_contract.evaluation_followup,
 state text NOT NULL CHECK(state IN ('not_started','ongoing','complete','right_censored','interval_observed','left_truncated','lost_to_follow_up','competing_outcome','unavailable')),
 observed_at timestamptz NOT NULL, evidence_cutoff timestamptz NOT NULL,
 UNIQUE(charter_id,unit_id,revision),
 FOREIGN KEY(charter_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,unit_id)
);
CREATE TABLE j1_contract.readout_followup (
 readout_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_readout,
 followup_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_followup,
 PRIMARY KEY(readout_id,followup_id)
);
CREATE TRIGGER followup_type BEFORE INSERT OR UPDATE ON j1_contract.evaluation_followup FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('followup_id','J1.EvaluationFollowup');
CREATE TRIGGER immutable_followup BEFORE UPDATE ON j1_contract.evaluation_followup FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationOpportunity','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationOpportunity','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationFollowup','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationFollowup','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.reconciliation_attempt_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF ROW(NEW.unit_id,NEW.generation,NEW.request_token,NEW.incarnation,NEW.root_ledger_id,NEW.executor_job_id,NEW.lease_fence,NEW.issued_at,NEW.deadline,NEW.request_manifest_digest) IS DISTINCT FROM ROW(OLD.unit_id,OLD.generation,OLD.request_token,OLD.incarnation,OLD.root_ledger_id,OLD.executor_job_id,OLD.lease_fence,OLD.issued_at,OLD.deadline,OLD.request_manifest_digest) THEN RAISE EXCEPTION 'issued reconciliation identity immutable'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_attempt_identity BEFORE UPDATE ON j1_contract.reconciliation_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.reconciliation_attempt_identity();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;

-- R4 final availability/paid-evidence follow-through. Apply this entire proposed
-- successor; the original check_refund_capacity above is replaced below.
ALTER TABLE j1_contract.offer ADD UNIQUE(offer_id,version,amount_minor,currency,period);
CREATE TABLE j1_contract.offer_price_binding (
 realm_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.provider_realm,
 offer_id g2_contract.nonempty NOT NULL, offer_version g2_contract.nonempty NOT NULL,
 provider_price_id g2_contract.nonempty NOT NULL,
 amount_minor bigint NOT NULL CHECK(amount_minor>0), currency text NOT NULL,
 billing_interval text NOT NULL CHECK(billing_interval IN ('month','year')),
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(realm_id,offer_id,offer_version),
 UNIQUE(realm_id,offer_id,offer_version,provider_price_id),
 FOREIGN KEY(offer_id,offer_version,amount_minor,currency,billing_interval) REFERENCES j1_contract.offer(offer_id,version,amount_minor,currency,period)
);
CREATE TRIGGER offer_price_type BEFORE INSERT OR UPDATE ON j1_contract.offer_price_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.OfferPriceBinding');
CREATE TRIGGER immutable_offer_price BEFORE UPDATE ON j1_contract.offer_price_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE j1_contract.invoice ADD COLUMN offer_id text;
ALTER TABLE j1_contract.invoice ADD COLUMN offer_version text;
ALTER TABLE j1_contract.invoice ADD COLUMN provider_price_id text;
ALTER TABLE j1_contract.invoice ADD COLUMN invoice_status text CHECK(invoice_status IN ('draft','open','paid','uncollectible','void'));
ALTER TABLE j1_contract.invoice ADD COLUMN payment_status text CHECK(payment_status IN ('pending','succeeded','failed','unknown'));
ALTER TABLE j1_contract.invoice ADD COLUMN amount_due_minor bigint CHECK(amount_due_minor>=0);
ALTER TABLE j1_contract.invoice ADD COLUMN amount_paid_minor bigint CHECK(amount_paid_minor>=0);
ALTER TABLE j1_contract.invoice ADD COLUMN amount_remaining_minor bigint CHECK(amount_remaining_minor>=0);
ALTER TABLE j1_contract.invoice ADD COLUMN line_quantity bigint CHECK(line_quantity>0);
ALTER TABLE j1_contract.invoice ADD COLUMN period_start timestamptz;
ALTER TABLE j1_contract.invoice ADD COLUMN period_end timestamptz;
ALTER TABLE j1_contract.invoice ADD COLUMN billing_interval text CHECK(billing_interval IN ('month','year'));
ALTER TABLE j1_contract.invoice ADD FOREIGN KEY(realm_id,offer_id,offer_version,provider_price_id) REFERENCES j1_contract.offer_price_binding(realm_id,offer_id,offer_version,provider_price_id);
CREATE FUNCTION j1_contract.current_refund_invoice(p_invoice_key text) RETURNS j1_contract.invoice LANGUAGE plpgsql AS $$
DECLARE i j1_contract.invoice%ROWTYPE; u j1_contract.reconciliation_unit%ROWTYPE; a j1_contract.reconciliation_attempt%ROWTYPE; unit_key text;
BEGIN
 SELECT reconciliation_unit_id INTO unit_key FROM j1_contract.invoice WHERE invoice_key=p_invoice_key;
 SELECT * INTO u FROM j1_contract.reconciliation_unit WHERE unit_id=unit_key FOR UPDATE;
 SELECT * INTO i FROM j1_contract.invoice WHERE invoice_key=p_invoice_key FOR UPDATE;
 SELECT * INTO a FROM j1_contract.reconciliation_attempt WHERE unit_id=u.unit_id AND generation=u.current_generation;
 IF (u.state='applied' AND a.state='applied' AND u.current_generation=i.reconciliation_generation AND u.current_token=i.reconciliation_token AND a.request_token=u.current_token AND a.incarnation=u.incarnation AND u.realm_id=i.realm_id AND u.subscription_id=i.subscription_id AND u.tenant_id=i.tenant_id AND i.balance_state='known' AND i.current_refundable_minor IS NOT NULL AND i.provider_charge_id IS NOT NULL AND i.original_paid_minor>0) IS NOT TRUE THEN RAISE EXCEPTION 'refund unavailable without current applied invoice generation'; END IF;
 RETURN i;
END $$;
-- Caller MUST acquire deployment/control/job/root/outbox, then unit/subscription,
-- sorted invoice, remedy and command locks BEFORE provider_command DML. A trigger
-- cannot undo a command/invoice lock already acquired in the wrong order.
CREATE OR REPLACE FUNCTION j1_contract.check_refund_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE inv j1_contract.invoice%ROWTYPE; other_reserved bigint; auth j1_contract.refund_authority%ROWTYPE; needs_current boolean;
BEGIN
 IF NEW.kind<>'refund' THEN RETURN NEW; END IF;
 needs_current := TG_OP='INSERT';
 IF TG_OP='UPDATE' THEN needs_current := NEW.reserved_refund_minor>OLD.reserved_refund_minor OR (NEW.state IN ('submitted','unknown') AND OLD.state IN ('pending','reconciliation_hold')); END IF;
 IF needs_current THEN inv:=j1_contract.current_refund_invoice(NEW.invoice_key);
 ELSE SELECT * INTO inv FROM j1_contract.invoice WHERE invoice_key=NEW.invoice_key FOR UPDATE; END IF;
 SELECT * INTO auth FROM j1_contract.refund_authority WHERE decision_id=NEW.refund_decision_id FOR UPDATE;
 IF (inv.invoice_key IS NOT NULL AND auth.invoice_key=inv.invoice_key AND auth.authorized_minor>=NEW.amount_minor AND NEW.currency=inv.currency AND NEW.realm_id=inv.realm_id AND NEW.subscription_id=inv.subscription_id AND NEW.tenant_id=inv.tenant_id) IS NOT TRUE THEN RAISE EXCEPTION 'refund identity/authority mismatch'; END IF;
 IF NEW.state IN ('pending','submitted','unknown','reconciliation_hold') THEN
  IF NEW.reserved_refund_minor<>NEW.amount_minor THEN RAISE EXCEPTION 'unknown refund must reserve full amount'; END IF;
  IF needs_current THEN
   SELECT COALESCE(sum(reserved_refund_minor),0) INTO other_reserved FROM g2_contract.provider_command WHERE invoice_key=NEW.invoice_key AND command_id<>NEW.command_id;
   IF (NEW.reserved_refund_minor+other_reserved<=inv.current_refundable_minor) IS NOT TRUE THEN RAISE EXCEPTION 'insufficient current refundable capacity'; END IF;
  END IF;
 ELSE IF NEW.reserved_refund_minor<>0 THEN RAISE EXCEPTION 'settled refund needs atomic provider reconciliation'; END IF;
 END IF;
 RETURN NEW;
END $$;
-- Every retry handoff, including unknown→unknown, calls current_refund_invoice
-- under those SAME pre-acquired locks, plus current actor/remedy/job/root/G5 guards.
-- Recording a failed/unknown observation is not a new handoff and retains reserve.
CREATE VIEW j1_contract.paid_subscription_evidence WITH (security_invoker=true) AS
 SELECT DISTINCT s.subscription_id,s.tenant_id,s.realm_id,u.unit_id,u.current_generation,u.current_token
 FROM g2_contract.subscription s
 JOIN j1_contract.provider_realm realm ON realm.realm_id=s.realm_id
 JOIN j1_contract.assent assent ON assent.assent_id=s.assent_id AND assent.tenant_id=s.tenant_id
 JOIN j1_contract.offer_price_binding price ON price.realm_id=s.realm_id AND price.offer_id=assent.offer_id AND price.offer_version=assent.offer_version
 JOIN j1_contract.reconciliation_unit u ON u.realm_id=s.realm_id AND u.subscription_id=s.subscription_id AND u.tenant_id=s.tenant_id
 JOIN j1_contract.reconciliation_attempt a ON a.unit_id=u.unit_id AND a.generation=u.current_generation AND a.request_token=u.current_token AND a.incarnation=u.incarnation
 JOIN j1_contract.invoice i ON i.reconciliation_unit_id=u.unit_id AND i.reconciliation_generation=u.current_generation AND i.reconciliation_token=u.current_token AND i.realm_id=s.realm_id AND i.subscription_id=s.subscription_id AND i.tenant_id=s.tenant_id
 WHERE realm.provider='stripe' AND realm.environment='live' AND u.state='applied' AND a.state='applied' AND i.balance_state='known'
 AND s.state IN ('active','cancel_scheduled') AND (s.state<>'cancel_scheduled' OR s.cancel_at_period_end)
 AND s.provider_state='confirmed' AND i.provider_charge_id IS NOT NULL AND i.invoice_status='paid' AND i.payment_status='succeeded'
 AND i.offer_id=assent.offer_id AND i.offer_version=assent.offer_version AND i.provider_price_id=price.provider_price_id
 AND i.amount_due_minor=price.amount_minor AND i.amount_paid_minor=price.amount_minor AND i.original_paid_minor=i.amount_paid_minor AND i.amount_paid_minor>0 AND i.amount_remaining_minor=0
 AND s.amount_minor=price.amount_minor AND i.currency=price.currency AND s.currency=price.currency AND i.line_quantity=1 AND i.billing_interval=price.billing_interval
 AND i.period_start=s.period_start AND i.period_end=s.period_end AND s.period_start<=clock_timestamp() AND clock_timestamp()<s.period_end;
-- Necessary financial evidence only: actual current realm/test-live, adopted
-- authority, principal/tenant/source/private/retention/incarnation release checks
-- remain mandatory and cannot be replaced by this view.
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
ALTER TABLE j1_contract.invoice ALTER COLUMN provider_charge_id DROP NOT NULL;
CREATE FUNCTION j1_contract.invalidate_current_invoice_balance() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k text;
BEGIN
 IF NEW.state='issued' AND (NEW.current_generation<>OLD.current_generation OR OLD.state<>'issued') THEN
  FOR k IN SELECT invoice_key FROM j1_contract.invoice WHERE reconciliation_unit_id=NEW.unit_id ORDER BY invoice_key FOR UPDATE LOOP
   UPDATE j1_contract.invoice SET balance_state='unknown',current_refundable_minor=NULL WHERE invoice_key=k;
  END LOOP;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_invalidates_balance AFTER UPDATE ON j1_contract.reconciliation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.invalidate_current_invoice_balance();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.OfferPriceBinding','urn:enargeia:schema:J1:1.0.0#/$defs/OfferPriceBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.assert_refund_dispatch(p_command_id text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE cmd g2_contract.provider_command%ROWTYPE; inv j1_contract.invoice%ROWTYPE; held bigint; target_invoice text;
BEGIN
 SELECT invoice_key INTO target_invoice FROM g2_contract.provider_command WHERE command_id=p_command_id;
 inv:=j1_contract.current_refund_invoice(target_invoice);
 SELECT * INTO cmd FROM g2_contract.provider_command WHERE command_id=p_command_id FOR UPDATE;
 SELECT COALESCE(sum(reserved_refund_minor),0) INTO held FROM g2_contract.provider_command WHERE invoice_key=inv.invoice_key;
 IF (cmd.kind='refund' AND cmd.state IN ('pending','unknown') AND cmd.invoice_key=inv.invoice_key AND cmd.realm_id=inv.realm_id AND cmd.tenant_id=inv.tenant_id AND cmd.reserved_refund_minor=cmd.amount_minor AND held<=inv.current_refundable_minor) IS NOT TRUE THEN RAISE EXCEPTION 'current refund handoff capacity unavailable'; END IF;
END $$;
-- This necessary storage guard does not replace current actor/remedy/root/G5 or
-- finite same-key provider-idempotency checks; it is called before every handoff.
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
