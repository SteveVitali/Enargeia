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

