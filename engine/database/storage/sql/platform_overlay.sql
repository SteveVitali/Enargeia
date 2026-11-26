-- PLATFORM 0.1 DESIGN OVERLAY ONLY. Never executed by this work.
-- Composition: exact inputs.json J1 SQL first, this document second, once.
-- No old object is altered; historical /v1 keeps its own contract.
CREATE SCHEMA platform_contract;
CREATE TABLE platform_contract.schema_revision (
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 schema_sha256 g2_contract.sha256 NOT NULL,
 validator_contract_sha256 g2_contract.sha256 NOT NULL,
 PRIMARY KEY(schema_id,schema_version),
 UNIQUE(schema_id,schema_version,schema_sha256,validator_contract_sha256)
);
CREATE TABLE platform_contract.profile_registration (
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 profile_kind text NOT NULL CHECK(profile_kind IN ('synthetic_permit_v1','synthetic_licence_v1')),
 domain_kind text NOT NULL CHECK(domain_kind IN ('permit_activity','licence_activity')),
 profile_sha256 g2_contract.sha256 NOT NULL,
 native_schema_id g2_contract.nonempty NOT NULL,
 native_schema_version g2_contract.nonempty NOT NULL,
 native_schema_sha256 g2_contract.sha256 NOT NULL,
 native_validator_sha256 g2_contract.sha256 NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 synthetic_only boolean NOT NULL CHECK(synthetic_only),
 FOREIGN KEY(native_schema_id,native_schema_version,native_schema_sha256,native_validator_sha256)
 REFERENCES platform_contract.schema_revision(schema_id,schema_version,schema_sha256,validator_contract_sha256),
 PRIMARY KEY(profile_id,profile_version),
 UNIQUE(profile_id,profile_version,schema_id,schema_version,query_version),
 UNIQUE(profile_id,profile_version,profile_kind,domain_kind),
 FOREIGN KEY(schema_id,schema_version) REFERENCES platform_contract.schema_revision,
 CHECK((profile_kind='synthetic_permit_v1' AND domain_kind='permit_activity') OR
       (profile_kind='synthetic_licence_v1' AND domain_kind='licence_activity'))
);
-- A registered profile is not an admission. Actual policy lives in F1/G5.
CREATE TABLE platform_contract.profile_scope (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(scope_id,profile_id,profile_version),
 UNIQUE(scope_id,profile_id,profile_version,schema_id,schema_version,query_version),
 FOREIGN KEY(profile_id,profile_version,schema_id,schema_version,query_version)
 REFERENCES platform_contract.profile_registration(profile_id,profile_version,schema_id,schema_version,query_version)
);
-- One exact core schema root; record_kind chooses the catalogued $defs entry.
-- Validation includes complete additionalProperties:false closure and all oneOf branches.
CREATE TABLE platform_contract.semantic_version (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 record_kind text NOT NULL CHECK(record_kind IN ('Case','Event','Evidence','Coverage')),
 object_id g2_contract.nonempty NOT NULL,
 version g2_contract.nonempty NOT NULL,
 semantic_sha256 g2_contract.sha256 NOT NULL,
 PRIMARY KEY(scope_id,record_kind,object_id,version),
 UNIQUE(scope_id,record_kind,object_id,version,semantic_sha256)
);
CREATE TABLE platform_contract.record_version (
 storage_id g2_contract.nonempty PRIMARY KEY,
 record_kind text NOT NULL CHECK(record_kind IN ('Case','Event','Evidence','Coverage')),
 object_id g2_contract.nonempty NOT NULL,
 version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 schema_sha256 g2_contract.sha256 NOT NULL,
 validator_contract_sha256 g2_contract.sha256 NOT NULL,
 knowledge_sequence bigint NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 body_sha256 g2_contract.sha256 NOT NULL,
 lineage_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 policy_evaluation_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 retention_disposition_ref g2_contract.nonempty NOT NULL,
 semantic_sha256 g2_contract.sha256 NOT NULL,
 FOREIGN KEY(scope_id,record_kind,object_id,version,semantic_sha256)
 REFERENCES platform_contract.semantic_version(scope_id,record_kind,object_id,version,semantic_sha256),
 UNIQUE(scope_id,record_kind,object_id,version,body_sha256),
 UNIQUE(storage_id,scope_id,profile_id,profile_version),
 UNIQUE(storage_id,record_kind,object_id,version),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(scope_id,profile_id,profile_version,schema_id,schema_version,query_version)
 REFERENCES platform_contract.profile_scope(scope_id,profile_id,profile_version,schema_id,schema_version,query_version),
 FOREIGN KEY(schema_id,schema_version,schema_sha256,validator_contract_sha256)
 REFERENCES platform_contract.schema_revision(schema_id,schema_version,schema_sha256,validator_contract_sha256),
 CHECK(octet_length(body::text)<=1048576)
);
CREATE TABLE platform_contract.semantic_head (
 scope_id g2_contract.nonempty NOT NULL,
 record_kind text NOT NULL,
 object_id g2_contract.nonempty NOT NULL,
 version g2_contract.nonempty NOT NULL,
 storage_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(scope_id,record_kind,object_id),
 FOREIGN KEY(storage_id,record_kind,object_id,version)
 REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version)
);
CREATE TABLE platform_contract.case_version (
 storage_id g2_contract.nonempty PRIMARY KEY,
 record_kind text NOT NULL DEFAULT 'Case' CHECK(record_kind='Case'),
 case_id g2_contract.nonempty NOT NULL,
 case_version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 binding_version g2_contract.nonempty NOT NULL,
 UNIQUE(storage_id,scope_id,profile_id,profile_version),
 UNIQUE(scope_id,case_public_id,binding_version,case_id,case_version,storage_id),
 FOREIGN KEY(storage_id,record_kind,case_id,case_version)
 REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version),
 FOREIGN KEY(storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.record_version(storage_id,scope_id,profile_id,profile_version)
);
CREATE TABLE platform_contract.event_occurrence (
 occurrence_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 family_identity g2_contract.nonempty NOT NULL,
 original_rule_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 UNIQUE(occurrence_id,scope_id,profile_id,profile_version),
 UNIQUE(scope_id,profile_id,profile_version,family_identity),
 FOREIGN KEY(scope_id,profile_id,profile_version) REFERENCES platform_contract.profile_scope
);
CREATE TABLE platform_contract.event_version (
 storage_id g2_contract.nonempty PRIMARY KEY,
 record_kind text NOT NULL DEFAULT 'Event' CHECK(record_kind='Event'),
 event_id g2_contract.nonempty NOT NULL,
 event_version g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 occurrence_id g2_contract.nonempty NOT NULL,
 FOREIGN KEY(occurrence_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.event_occurrence(occurrence_id,scope_id,profile_id,profile_version),
 rule_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 UNIQUE(storage_id,case_storage_id,scope_id,profile_id,profile_version),
 FOREIGN KEY(storage_id,record_kind,event_id,event_version)
 REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version),
 FOREIGN KEY(storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.record_version(storage_id,scope_id,profile_id,profile_version),
 FOREIGN KEY(case_storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.case_version(storage_id,scope_id,profile_id,profile_version)
);
-- Event occurrence is the F5 same-claim family, distinct from F3 native occurrence.
-- F3 native occurrences remain unchanged, reached through exact admitted evidence edges.
CREATE TABLE platform_contract.record_dependency (
 child_storage_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.record_version,
 parent_storage_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.validated_record,
 role text NOT NULL CHECK(role IN ('subject','support','contrary','policy','lineage','coverage','native_observation','mapping','rule')),
 PRIMARY KEY(child_storage_id,parent_storage_id,role)
);
CREATE TABLE platform_contract.publication (
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 accepted_sequence bigint NOT NULL,
 publication_sequence bigint,
 policy_generation bigint NOT NULL CHECK(policy_generation>=0),
 projection_generation bigint NOT NULL CHECK(projection_generation>=0),
 manifest_sha256 g2_contract.sha256 NOT NULL,
 effect_key g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('prepared','published','restricted','erased','unavailable')),
 published_at timestamptz,
 visibility_observed_at timestamptz,
 visibility_evidence text NOT NULL CHECK(visibility_evidence IN ('commit_acknowledgement','fresh_committed_read','unresolved')),
 PRIMARY KEY(publication_id,publication_version),
 UNIQUE(publication_id,publication_version,scope_id,policy_generation,projection_generation),
 UNIQUE(scope_id,publication_sequence), UNIQUE(scope_id,effect_key),
 FOREIGN KEY(scope_id,accepted_sequence) REFERENCES g2_contract.commit_point,
 CHECK((publication_sequence IS NULL)=(published_at IS NULL)),
 CHECK(publication_sequence IS NULL OR publication_sequence>0),
 CHECK((visibility_evidence='unresolved')=(visibility_observed_at IS NULL)),
 CHECK(visibility_observed_at IS NULL OR (published_at IS NOT NULL AND visibility_observed_at>=published_at)),
 CHECK(state<>'prepared' OR publication_sequence IS NULL),
 CHECK(state<>'published' OR publication_sequence IS NOT NULL)
);
-- Exact sealed manifest membership, independent of every tenant's private references.
CREATE TABLE platform_contract.publication_member (
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 policy_generation bigint NOT NULL,
 projection_generation bigint NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(publication_id,publication_version,case_storage_id),
 UNIQUE(publication_id,publication_version,case_storage_id,scope_id,profile_id,profile_version),
 FOREIGN KEY(publication_id,publication_version,scope_id,policy_generation,projection_generation)
 REFERENCES platform_contract.publication(publication_id,publication_version,scope_id,policy_generation,projection_generation),
 FOREIGN KEY(case_storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.case_version(storage_id,scope_id,profile_id,profile_version)
);
CREATE TABLE platform_contract.publication_event_member (
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL,
 event_storage_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(publication_id,publication_version,event_storage_id),
 FOREIGN KEY(publication_id,publication_version,case_storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.publication_member(publication_id,publication_version,case_storage_id,scope_id,profile_id,profile_version),
 FOREIGN KEY(event_storage_id,case_storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.event_version(storage_id,case_storage_id,scope_id,profile_id,profile_version)
);
CREATE TABLE platform_contract.query_version (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 query_fingerprint g2_contract.sha256 NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 normalized_query jsonb NOT NULL CHECK(jsonb_typeof(normalized_query)='object'),
 retention_disposition_ref g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,query_fingerprint),
 UNIQUE(tenant_id,query_fingerprint,query_version,schema_id,schema_version),
 FOREIGN KEY(schema_id,schema_version) REFERENCES platform_contract.schema_revision,
 CHECK(octet_length(normalized_query::text)<=65536)
);
CREATE TABLE platform_contract.policy_vector (
 policy_generation bigint PRIMARY KEY CHECK(policy_generation BETWEEN 0 AND 1000000000),
 vector_sha256 g2_contract.sha256 NOT NULL UNIQUE
);
CREATE TABLE platform_contract.policy_vector_member (
 policy_generation bigint NOT NULL REFERENCES platform_contract.policy_vector,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 scope_version g2_contract.nonempty NOT NULL,
 scope_policy_epoch bigint NOT NULL CHECK(scope_policy_epoch>=0),
 PRIMARY KEY(policy_generation,scope_id),
 UNIQUE(policy_generation,scope_id,scope_policy_epoch)
);
CREATE TABLE platform_contract.discovery_session (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 session_id g2_contract.nonempty NOT NULL,
 snapshot_id g2_contract.nonempty NOT NULL,
 snapshot_version g2_contract.nonempty NOT NULL,
 query_fingerprint g2_contract.sha256 NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 auth_generation bigint NOT NULL CHECK(auth_generation>=0),
 projection_generation bigint NOT NULL CHECK(projection_generation>=0),
 policy_generation bigint NOT NULL CHECK(policy_generation>=0),
 manifest_sha256 g2_contract.sha256 NOT NULL,
 selected_count bigint NOT NULL CHECK(selected_count BETWEEN 0 AND 10000),
 created_at timestamptz NOT NULL,
 expires_at timestamptz NOT NULL,
 status text NOT NULL CHECK(status IN ('active','reset_required','expired','restricted')),
 PRIMARY KEY(tenant_id,session_id),
 UNIQUE(tenant_id,snapshot_id,snapshot_version),
 FOREIGN KEY(tenant_id,query_fingerprint,query_version,schema_id,schema_version)
 REFERENCES platform_contract.query_version(tenant_id,query_fingerprint,query_version,schema_id,schema_version),
 CHECK(expires_at>created_at AND expires_at<=created_at+interval '24 hours')
);
-- Immutable per-scope window authority exists even when no publication exists.
ALTER TABLE platform_contract.discovery_session ADD FOREIGN KEY(policy_generation) REFERENCES platform_contract.policy_vector;
CREATE TABLE platform_contract.session_scope (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 scope_version g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 vector_generation bigint NOT NULL,
 policy_generation bigint NOT NULL CHECK(policy_generation>=0),
 projection_generation bigint NOT NULL CHECK(projection_generation>=0),
 publication_high_water bigint NOT NULL CHECK(publication_high_water>=0),
 PRIMARY KEY(tenant_id,session_id,scope_id,profile_id,profile_version),
 UNIQUE(tenant_id,session_id,scope_id,scope_version,profile_id,profile_version),
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session,
 FOREIGN KEY(vector_generation,scope_id,policy_generation)
 REFERENCES platform_contract.policy_vector_member(policy_generation,scope_id,scope_policy_epoch),
 FOREIGN KEY(scope_id,profile_id,profile_version,schema_id,schema_version,query_version)
 REFERENCES platform_contract.profile_scope(scope_id,profile_id,profile_version,schema_id,schema_version,query_version)
);
-- A window contains zero or MANY historical publications in each profile/scope.
CREATE TABLE platform_contract.session_publication (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 scope_version g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 policy_generation bigint NOT NULL,
 projection_generation bigint NOT NULL,
 PRIMARY KEY(tenant_id,session_id,publication_id,publication_version,profile_id,profile_version),
 UNIQUE(tenant_id,session_id,publication_id,publication_version,scope_id,profile_id,profile_version),
 FOREIGN KEY(tenant_id,session_id,scope_id,scope_version,profile_id,profile_version)
 REFERENCES platform_contract.session_scope(tenant_id,session_id,scope_id,scope_version,profile_id,profile_version),
 FOREIGN KEY(publication_id,publication_version,scope_id,policy_generation,projection_generation)
 REFERENCES platform_contract.publication(publication_id,publication_version,scope_id,policy_generation,projection_generation)
);
CREATE TABLE platform_contract.discovery_member (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 ordinal bigint NOT NULL CHECK(ordinal BETWEEN 0 AND 9999),
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,session_id,ordinal),
 UNIQUE(tenant_id,session_id,case_storage_id),
 FOREIGN KEY(tenant_id,session_id,publication_id,publication_version,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.session_publication(tenant_id,session_id,publication_id,publication_version,scope_id,profile_id,profile_version),
 FOREIGN KEY(publication_id,publication_version,case_storage_id,scope_id,profile_id,profile_version)
 REFERENCES platform_contract.publication_member(publication_id,publication_version,case_storage_id,scope_id,profile_id,profile_version)
);
CREATE TABLE platform_contract.saved_filter_version (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 filter_id g2_contract.nonempty NOT NULL,
 revision g2_contract.nonempty NOT NULL,
 query_fingerprint g2_contract.sha256 NOT NULL,
 display_name g2_contract.nonempty NOT NULL,
 deleted boolean NOT NULL DEFAULT false,
 request_effect_id g2_contract.nonempty NOT NULL,
 retention_disposition_ref g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,filter_id,revision),
 FOREIGN KEY(tenant_id,query_fingerprint) REFERENCES platform_contract.query_version,
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id),
 CHECK(length(display_name)<=120)
);
CREATE TABLE platform_contract.saved_filter_head (
 tenant_id g2_contract.nonempty NOT NULL,
 filter_id g2_contract.nonempty NOT NULL,
 revision g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,filter_id),
 FOREIGN KEY(tenant_id,filter_id,revision) REFERENCES platform_contract.saved_filter_version
);
CREATE TABLE platform_contract.case_attention_version (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 case_public_id g2_contract.nonempty NOT NULL,
 revision g2_contract.nonempty NOT NULL,
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL,
 attention_value text CHECK(attention_value IN ('watching','reviewed','excluded','archived')),
 deleted boolean NOT NULL DEFAULT false,
 updated_at timestamptz NOT NULL,
 CHECK((attention_value IS NULL)=deleted),
 request_effect_id g2_contract.nonempty NOT NULL,
 retention_disposition_ref g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,case_public_id,revision),
 FOREIGN KEY(publication_id,publication_version,case_storage_id)
 REFERENCES platform_contract.publication_member(publication_id,publication_version,case_storage_id),
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id)
);
CREATE TABLE platform_contract.case_attention_head (
 tenant_id g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 revision g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,case_public_id),
 FOREIGN KEY(tenant_id,case_public_id,revision) REFERENCES platform_contract.case_attention_version
);
CREATE TABLE platform_contract.export_manifest (
 tenant_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.tenant,
 export_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 snapshot_id g2_contract.nonempty NOT NULL,
 snapshot_version g2_contract.nonempty NOT NULL,
 query_fingerprint g2_contract.sha256 NOT NULL,
 manifest_sha256 g2_contract.sha256 NOT NULL,
 byte_count bigint NOT NULL CHECK(byte_count BETWEEN 0 AND 10485760),
 record_count bigint NOT NULL CHECK(record_count BETWEEN 0 AND 10000),
 state text NOT NULL CHECK(state IN ('queued','generating','ready','failed','withdrawn','expired','reconciliation_hold')),
 created_at timestamptz NOT NULL,
 expires_at timestamptz NOT NULL,
 request_effect_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,export_id),
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session,
 FOREIGN KEY(tenant_id,snapshot_id,snapshot_version) REFERENCES platform_contract.discovery_session(tenant_id,snapshot_id,snapshot_version),
 FOREIGN KEY(tenant_id,query_fingerprint) REFERENCES platform_contract.query_version,
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id),
 CHECK(expires_at>created_at AND expires_at<=created_at+interval '15 minutes')
);

ALTER TABLE platform_contract.saved_filter_version ADD COLUMN status text NOT NULL CHECK(status IN ('active','deleted','invalidated'));
ALTER TABLE platform_contract.saved_filter_version ADD COLUMN updated_at timestamptz NOT NULL;
ALTER TABLE platform_contract.saved_filter_version ADD CHECK(deleted=(status='deleted'));
ALTER TABLE platform_contract.export_manifest ADD COLUMN download_state text NOT NULL CHECK(download_state IN ('not_attempted','attempted','confirmed_transport','unknown'));
CREATE TABLE platform_contract.session_filter (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 filter_id g2_contract.nonempty NOT NULL,
 revision g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,session_id),
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session,
 FOREIGN KEY(tenant_id,filter_id,revision) REFERENCES platform_contract.saved_filter_version
);
CREATE TABLE platform_contract.cursor_authority (
 token_digest g2_contract.sha256 PRIMARY KEY,
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 principal_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 purpose text NOT NULL CHECK(purpose IN ('discover','changes','export')),
 position bigint NOT NULL CHECK(position>=0),
 publication_high_water bigint NOT NULL CHECK(publication_high_water>=0),
 projection_digest g2_contract.sha256 NOT NULL,
 consumed_complete_groups bigint NOT NULL CHECK(consumed_complete_groups>=0),
 expires_at timestamptz NOT NULL,
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session
);
-- Stores a fully materialized whole-page result, not an optimistic next position.
CREATE TABLE platform_contract.page_result (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 input_token_digest g2_contract.sha256 NOT NULL REFERENCES platform_contract.cursor_authority,
 output_token_digest g2_contract.sha256 NOT NULL REFERENCES platform_contract.cursor_authority,
 page_sha256 g2_contract.sha256 NOT NULL,
 byte_count bigint NOT NULL CHECK(byte_count BETWEEN 0 AND 1048576),
 group_count integer NOT NULL CHECK(group_count BETWEEN 0 AND 100),
 request_effect_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,session_id,input_token_digest),
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session,
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id)
);
-- Private history is separate from shared semantic truth.
ALTER TABLE platform_contract.case_attention_version ADD COLUMN scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope;
ALTER TABLE platform_contract.case_attention_version ADD COLUMN knowledge_sequence bigint NOT NULL;
ALTER TABLE platform_contract.case_attention_version ADD FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE platform_contract.saved_filter_version ADD COLUMN scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope;
ALTER TABLE platform_contract.saved_filter_version ADD COLUMN knowledge_sequence bigint NOT NULL;
ALTER TABLE platform_contract.saved_filter_version ADD FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point DEFERRABLE INITIALLY DEFERRED;
CREATE FUNCTION platform_contract.check_record_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p platform_contract.profile_registration%ROWTYPE; ref_name text;
BEGIN
 SELECT * INTO p FROM platform_contract.profile_registration WHERE profile_id=NEW.profile_id AND profile_version=NEW.profile_version;
 ref_name := CASE NEW.record_kind WHEN 'Case' THEN 'case_ref' WHEN 'Event' THEN 'event_ref' WHEN 'Evidence' THEN 'evidence_ref' WHEN 'Coverage' THEN 'coverage_ref' END;
 IF (NEW.body#>>ARRAY[ref_name,'id']=NEW.object_id AND NEW.body#>>ARRAY[ref_name,'version']=NEW.version
 AND NEW.body#>>'{profile_ref,id}'=NEW.profile_id AND NEW.body#>>'{profile_ref,version}'=NEW.profile_version) IS NOT TRUE
 THEN RAISE EXCEPTION 'platform record identity mismatch'; END IF;
 IF NEW.record_kind='Case' AND (NEW.body->>'domain_kind'=p.domain_kind AND NEW.body#>>'{domain_payload,profile_kind}'=p.profile_kind) IS NOT TRUE
 THEN RAISE EXCEPTION 'cross-profile case payload'; END IF;
 IF NEW.record_kind='Evidence' AND (NEW.body#>>'{native_payload,profile_kind}'=p.profile_kind AND NEW.body#>>'{native_payload,key,kind}'=p.profile_kind AND NEW.body#>>'{native_record_ref,profile_ref,id}'=NEW.profile_id AND NEW.body#>>'{native_record_ref,profile_ref,version}'=NEW.profile_version AND NEW.body#>'{native_record_ref,native_key}'=NEW.body#>'{native_payload,key}') IS NOT TRUE
 THEN RAISE EXCEPTION 'cross-profile native payload'; END IF;
 IF NOT EXISTS(SELECT 1 FROM g2_contract.validated_record WHERE storage_id=NEW.policy_evaluation_storage_id AND record_type='F1.UseEvaluation' AND scope_id=NEW.scope_id AND tenant_id IS NULL)
 OR NOT EXISTS(SELECT 1 FROM g2_contract.validated_record WHERE storage_id=NEW.lineage_storage_id AND record_type='F6.LineageManifest' AND scope_id=NEW.scope_id AND tenant_id IS NULL)
 THEN RAISE EXCEPTION 'wrong policy/lineage owner or shared/private scope'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER record_identity BEFORE INSERT ON platform_contract.record_version FOR EACH ROW EXECUTE FUNCTION platform_contract.check_record_identity();
CREATE FUNCTION platform_contract.check_case_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r platform_contract.record_version%ROWTYPE;
BEGIN
 SELECT * INTO r FROM platform_contract.record_version WHERE storage_id=NEW.storage_id;
 IF (r.body->>'public_id'=NEW.case_public_id AND r.body->>'binding_version'=NEW.binding_version) IS NOT TRUE
 THEN RAISE EXCEPTION 'case/public binding mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER case_identity BEFORE INSERT ON platform_contract.case_version FOR EACH ROW EXECUTE FUNCTION platform_contract.check_case_identity();
CREATE FUNCTION platform_contract.check_event_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r platform_contract.record_version%ROWTYPE; c platform_contract.case_version%ROWTYPE; q g2_contract.validated_record%ROWTYPE;
BEGIN
 SELECT * INTO r FROM platform_contract.record_version WHERE storage_id=NEW.storage_id;
 SELECT * INTO c FROM platform_contract.case_version WHERE storage_id=NEW.case_storage_id;
 SELECT * INTO q FROM g2_contract.validated_record WHERE storage_id=NEW.rule_storage_id;
 IF (r.body#>>'{case_ref,id}'=c.case_id AND r.body#>>'{case_ref,version}'=c.case_version AND r.body->>'occurrence_id'=NEW.occurrence_id
 AND q.record_type='F5.EventRule' AND q.object_id=r.body#>>'{rule_ref,id}' AND q.version_key=r.body#>>'{rule_ref,version}') IS NOT TRUE
 THEN RAISE EXCEPTION 'event case/occurrence/rule mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER event_identity BEFORE INSERT ON platform_contract.event_version FOR EACH ROW EXECUTE FUNCTION platform_contract.check_event_identity();
CREATE FUNCTION platform_contract.check_semantic_head() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM platform_contract.record_version WHERE storage_id=NEW.storage_id AND scope_id=NEW.scope_id)
 THEN RAISE EXCEPTION 'head scope mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER semantic_head_scope BEFORE INSERT OR UPDATE ON platform_contract.semantic_head FOR EACH ROW EXECUTE FUNCTION platform_contract.check_semantic_head();
CREATE FUNCTION platform_contract.check_publication_member() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p platform_contract.publication%ROWTYPE; r platform_contract.record_version%ROWTYPE;
BEGIN
 SELECT * INTO p FROM platform_contract.publication WHERE publication_id=NEW.publication_id AND publication_version=NEW.publication_version FOR UPDATE;
 SELECT * INTO r FROM platform_contract.record_version WHERE storage_id=NEW.case_storage_id;
 IF (p.state='prepared' AND r.body#>>'{publication_ref,id}'=p.publication_id AND r.body#>>'{publication_ref,version}'=p.publication_version AND r.knowledge_sequence<=p.accepted_sequence) IS NOT TRUE
 THEN RAISE EXCEPTION 'membership must belong to exact prepared publication'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER publication_member_identity BEFORE INSERT ON platform_contract.publication_member FOR EACH ROW EXECUTE FUNCTION platform_contract.check_publication_member();
CREATE FUNCTION platform_contract.check_session_scope() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s platform_contract.discovery_session%ROWTYPE;
BEGIN
 SELECT * INTO s FROM platform_contract.discovery_session WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id;
 IF (s.schema_id=NEW.schema_id AND s.schema_version=NEW.schema_version AND s.query_version=NEW.query_version AND s.projection_generation=NEW.projection_generation AND s.policy_generation=NEW.vector_generation) IS NOT TRUE
 OR NOT EXISTS(SELECT 1 FROM platform_contract.policy_vector_member WHERE policy_generation=NEW.vector_generation AND scope_id=NEW.scope_id AND scope_version=NEW.scope_version AND scope_policy_epoch=NEW.policy_generation)
 THEN RAISE EXCEPTION 'window scope/schema/query/current policy vector mismatch'; END IF;
 IF s.predecessor_session_id IS NOT NULL AND NOT EXISTS(
 SELECT 1 FROM platform_contract.session_scope prior WHERE prior.tenant_id=NEW.tenant_id AND prior.session_id=s.predecessor_session_id AND prior.scope_id=NEW.scope_id AND prior.scope_version=NEW.scope_version AND prior.profile_id=NEW.profile_id AND prior.profile_version=NEW.profile_version AND prior.policy_generation=NEW.policy_generation AND prior.projection_generation=NEW.projection_generation AND prior.publication_high_water<=NEW.publication_high_water
 ) THEN RAISE EXCEPTION 'incompatible or regressing predecessor scope window'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER session_scope_identity BEFORE INSERT ON platform_contract.session_scope FOR EACH ROW EXECUTE FUNCTION platform_contract.check_session_scope();
CREATE FUNCTION platform_contract.check_session_publication() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s platform_contract.session_scope%ROWTYPE; p platform_contract.publication%ROWTYPE;
BEGIN
 SELECT * INTO s FROM platform_contract.session_scope WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id AND scope_id=NEW.scope_id AND profile_id=NEW.profile_id AND profile_version=NEW.profile_version;
 SELECT * INTO p FROM platform_contract.publication WHERE publication_id=NEW.publication_id AND publication_version=NEW.publication_version;
 IF (p.state='published' AND p.publication_sequence<=s.publication_high_water AND p.projection_generation=s.projection_generation) IS NOT TRUE
 THEN RAISE EXCEPTION 'publication outside immutable scope window'; END IF;
 -- Historical publication policy_epoch is provenance, not a current grant.
 -- Actual current scope policy/retention is independently rechecked at all release points.
 RETURN NEW;
END $$;
CREATE TRIGGER session_publication_identity BEFORE INSERT ON platform_contract.session_publication FOR EACH ROW EXECUTE FUNCTION platform_contract.check_session_publication();
CREATE FUNCTION platform_contract.check_attention() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM platform_contract.case_version WHERE storage_id=NEW.case_storage_id AND case_public_id=NEW.case_public_id AND scope_id=NEW.scope_id)
 THEN RAISE EXCEPTION 'attention public binding/scope mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER attention_identity BEFORE INSERT ON platform_contract.case_attention_version FOR EACH ROW EXECUTE FUNCTION platform_contract.check_attention();
CREATE FUNCTION platform_contract.check_export() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s platform_contract.discovery_session%ROWTYPE;
BEGIN
 SELECT * INTO s FROM platform_contract.discovery_session WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id;
 IF (s.snapshot_id=NEW.snapshot_id AND s.snapshot_version=NEW.snapshot_version AND s.query_fingerprint=NEW.query_fingerprint AND NEW.expires_at<=s.expires_at AND NEW.record_count<=s.selected_count) IS NOT TRUE
 THEN RAISE EXCEPTION 'export session/snapshot/query mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER export_identity BEFORE INSERT OR UPDATE ON platform_contract.export_manifest FOR EACH ROW EXECUTE FUNCTION platform_contract.check_export();
CREATE FUNCTION platform_contract.check_page_tokens() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (SELECT count(*) FROM platform_contract.cursor_authority WHERE token_digest IN (NEW.input_token_digest,NEW.output_token_digest) AND tenant_id=NEW.tenant_id AND session_id=NEW.session_id) <> (CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END)
 THEN RAISE EXCEPTION 'page token tenant/session mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER page_tokens BEFORE INSERT ON platform_contract.page_result FOR EACH ROW EXECUTE FUNCTION platform_contract.check_page_tokens();
CREATE FUNCTION platform_contract.immutable_session_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(OLD)-'status') IS DISTINCT FROM (to_jsonb(NEW)-'status') THEN RAISE EXCEPTION 'immutable session identity'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER session_identity BEFORE UPDATE ON platform_contract.discovery_session FOR EACH ROW EXECUTE FUNCTION platform_contract.immutable_session_identity();
CREATE FUNCTION platform_contract.publication_lifecycle() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(OLD)-ARRAY['state','publication_sequence','published_at','visibility_observed_at','visibility_evidence']) IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['state','publication_sequence','published_at','visibility_observed_at','visibility_evidence'])
 OR (OLD.publication_sequence IS NOT NULL AND (OLD.publication_sequence IS DISTINCT FROM NEW.publication_sequence OR OLD.published_at IS DISTINCT FROM NEW.published_at))
 OR (OLD.state<>'prepared' AND NEW.state='prepared')
 OR (OLD.state IN ('restricted','erased','unavailable') AND NEW.state='published')
 THEN RAISE EXCEPTION 'publication immutable identity or forbidden resurrection'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER publication_lifecycle BEFORE UPDATE ON platform_contract.publication FOR EACH ROW EXECUTE FUNCTION platform_contract.publication_lifecycle();
CREATE TABLE platform_contract.scope_revision (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 scope_version g2_contract.nonempty NOT NULL,
 projection_generation bigint NOT NULL CHECK(projection_generation>=0),
 PRIMARY KEY(scope_id,scope_version)
);
CREATE TABLE platform_contract.scope_head (
 scope_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.control_scope,
 scope_version g2_contract.nonempty NOT NULL,
 FOREIGN KEY(scope_id,scope_version) REFERENCES platform_contract.scope_revision
);
ALTER TABLE platform_contract.profile_scope ADD COLUMN scope_version g2_contract.nonempty NOT NULL;
ALTER TABLE platform_contract.profile_scope ADD FOREIGN KEY(scope_id,scope_version) REFERENCES platform_contract.scope_revision;
ALTER TABLE platform_contract.policy_vector_member ADD FOREIGN KEY(scope_id,scope_version) REFERENCES platform_contract.scope_revision;
ALTER TABLE platform_contract.session_scope ADD FOREIGN KEY(scope_id,scope_version) REFERENCES platform_contract.scope_revision;
CREATE TABLE platform_contract.public_identity (
 case_public_id g2_contract.nonempty PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 UNIQUE(case_public_id,scope_id)
);
CREATE TABLE platform_contract.binding_version (
 case_public_id g2_contract.nonempty NOT NULL,
 binding_version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('direct','alias','ambiguous','withdrawn','restricted')),
 PRIMARY KEY(case_public_id,binding_version),
 UNIQUE(case_public_id,binding_version,scope_id),
 FOREIGN KEY(case_public_id,scope_id) REFERENCES platform_contract.public_identity(case_public_id,scope_id)
);
CREATE TABLE platform_contract.binding_head (
 case_public_id g2_contract.nonempty PRIMARY KEY,
 binding_version g2_contract.nonempty NOT NULL,
 FOREIGN KEY(case_public_id,binding_version) REFERENCES platform_contract.binding_version
);
ALTER TABLE platform_contract.case_version ADD FOREIGN KEY(case_public_id,binding_version,scope_id) REFERENCES platform_contract.binding_version(case_public_id,binding_version,scope_id);
CREATE TABLE platform_contract.record_edge (
 child_storage_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.record_version,
 parent_storage_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.record_version,
 role text NOT NULL CHECK(role IN ('event','case','support','contrary','coverage','supersedes','corrects')),
 PRIMARY KEY(child_storage_id,parent_storage_id,role),
 CHECK(child_storage_id<>parent_storage_id)
);
-- No reference ID column or reference-case FK occurs in either private head.
-- Private result revisions are not shared case/event records.

CREATE TRIGGER immutable_schema_revision BEFORE UPDATE ON platform_contract.schema_revision FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_profile_registration BEFORE UPDATE ON platform_contract.profile_registration FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_profile_scope BEFORE UPDATE ON platform_contract.profile_scope FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_record_version BEFORE UPDATE ON platform_contract.record_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_case_version BEFORE UPDATE ON platform_contract.case_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_event_occurrence BEFORE UPDATE ON platform_contract.event_occurrence FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_event_version BEFORE UPDATE ON platform_contract.event_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_record_dependency BEFORE UPDATE ON platform_contract.record_dependency FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_publication_member BEFORE UPDATE ON platform_contract.publication_member FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_publication_event_member BEFORE UPDATE ON platform_contract.publication_event_member FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_query_version BEFORE UPDATE ON platform_contract.query_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_policy_vector BEFORE UPDATE ON platform_contract.policy_vector FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_policy_vector_member BEFORE UPDATE ON platform_contract.policy_vector_member FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_session_publication BEFORE UPDATE ON platform_contract.session_publication FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_discovery_member BEFORE UPDATE ON platform_contract.discovery_member FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_saved_filter_version BEFORE UPDATE ON platform_contract.saved_filter_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_case_attention_version BEFORE UPDATE ON platform_contract.case_attention_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_session_filter BEFORE UPDATE ON platform_contract.session_filter FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_cursor_authority BEFORE UPDATE ON platform_contract.cursor_authority FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_page_result BEFORE UPDATE ON platform_contract.page_result FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_scope_revision BEFORE UPDATE ON platform_contract.scope_revision FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_public_identity BEFORE UPDATE ON platform_contract.public_identity FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_binding_version BEFORE UPDATE ON platform_contract.binding_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();

CREATE TRIGGER immutable_record_edge BEFORE UPDATE ON platform_contract.record_edge FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.record_version ADD FOREIGN KEY(retention_disposition_ref) REFERENCES g2_contract.validated_record(storage_id);
ALTER TABLE platform_contract.query_version ADD FOREIGN KEY(retention_disposition_ref) REFERENCES g2_contract.validated_record(storage_id);
ALTER TABLE platform_contract.saved_filter_version ADD FOREIGN KEY(retention_disposition_ref) REFERENCES g2_contract.validated_record(storage_id);
ALTER TABLE platform_contract.case_attention_version ADD FOREIGN KEY(retention_disposition_ref) REFERENCES g2_contract.validated_record(storage_id);
ALTER TABLE platform_contract.schema_revision ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.schema_revision FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.profile_registration ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.profile_registration FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.profile_scope ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.profile_scope FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.record_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.record_version FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.case_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.case_version FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.event_occurrence ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.event_occurrence FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.event_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.event_version FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.record_dependency ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.record_dependency FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_member FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_event_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_event_member FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.query_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.query_version FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.query_version USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.policy_vector ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.policy_vector FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.policy_vector_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.policy_vector_member FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.session_publication ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.session_publication FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.session_publication USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.discovery_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.discovery_member FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.discovery_member USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.saved_filter_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.saved_filter_version FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.saved_filter_version USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.case_attention_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.case_attention_version FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.case_attention_version USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.session_filter ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.session_filter FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.session_filter USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.cursor_authority ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.cursor_authority FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.cursor_authority USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.page_result ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.page_result FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.page_result USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.scope_revision ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.scope_revision FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.public_identity ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.public_identity FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.binding_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.binding_version FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.record_edge ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.record_edge FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.semantic_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.semantic_head FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.discovery_session ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.discovery_session FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.discovery_session USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.saved_filter_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.saved_filter_head FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.saved_filter_head USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.case_attention_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.case_attention_head FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.case_attention_head USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.export_manifest ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.export_manifest FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.export_manifest USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.scope_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.scope_head FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.binding_head ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.binding_head FORCE ROW LEVEL SECURITY;

-- Shared records have no gateway policy. Dedicated validated writers need separately
-- reviewed scoped policies; FORCE RLS is not an authenticated-principal attestation.
REVOKE ALL ON SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
CREATE TABLE platform_contract.publication_coverage (
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 coverage_storage_id g2_contract.nonempty NOT NULL,
 record_kind text NOT NULL DEFAULT 'Coverage' CHECK(record_kind='Coverage'),
 coverage_id g2_contract.nonempty NOT NULL,
 coverage_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(publication_id,publication_version,coverage_storage_id),
 FOREIGN KEY(publication_id,publication_version) REFERENCES platform_contract.publication,
 FOREIGN KEY(coverage_storage_id,record_kind,coverage_id,coverage_version) REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version)
);
CREATE TABLE platform_contract.transport_attempt (
 tenant_id g2_contract.nonempty NOT NULL,
 attempt_id g2_contract.nonempty NOT NULL,
 request_effect_id g2_contract.nonempty NOT NULL,
 export_id text,
 token_digest g2_contract.sha256 REFERENCES platform_contract.cursor_authority,
 state text NOT NULL CHECK(state IN ('prepared','released_before_handoff','handoff_unknown','confirmed_transport')),
 bytes_handed bigint NOT NULL CHECK(bytes_handed>=0),
 PRIMARY KEY(tenant_id,attempt_id),
 FOREIGN KEY(tenant_id,request_effect_id) REFERENCES g2_contract.request_effect(tenant_id,effect_id),
 FOREIGN KEY(tenant_id,export_id) REFERENCES platform_contract.export_manifest,
 CHECK((export_id IS NULL)<>(token_digest IS NULL))
);
CREATE TABLE platform_contract.filter_closure (
 tenant_id g2_contract.nonempty NOT NULL,
 filter_id g2_contract.nonempty NOT NULL,
 prior_revision g2_contract.nonempty NOT NULL,
 next_revision g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,filter_id,prior_revision),
 FOREIGN KEY(tenant_id,filter_id,prior_revision) REFERENCES platform_contract.saved_filter_version,
 FOREIGN KEY(tenant_id,filter_id,next_revision) REFERENCES platform_contract.saved_filter_version,
 CHECK(prior_revision<>next_revision)
);
CREATE TABLE platform_contract.attention_closure (
 tenant_id g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 prior_revision g2_contract.nonempty NOT NULL,
 next_revision g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,case_public_id,prior_revision),
 FOREIGN KEY(tenant_id,case_public_id,prior_revision) REFERENCES platform_contract.case_attention_version,
 FOREIGN KEY(tenant_id,case_public_id,next_revision) REFERENCES platform_contract.case_attention_version,
 CHECK(prior_revision<>next_revision)
);
CREATE TRIGGER immutable_publication_coverage BEFORE UPDATE ON platform_contract.publication_coverage FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_filter_closure BEFORE UPDATE ON platform_contract.filter_closure FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_attention_closure BEFORE UPDATE ON platform_contract.attention_closure FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.publication_coverage ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_coverage FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.transport_attempt ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.transport_attempt FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.transport_attempt USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.filter_closure ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.filter_closure FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.filter_closure USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.attention_closure ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.attention_closure FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.attention_closure USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
CREATE FUNCTION platform_contract.check_related_publication() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p platform_contract.publication%ROWTYPE; r platform_contract.record_version%ROWTYPE; sid text;
BEGIN
 sid:=CASE WHEN TG_TABLE_NAME='publication_coverage' THEN NEW.coverage_storage_id ELSE NEW.event_storage_id END;
 SELECT * INTO p FROM platform_contract.publication WHERE publication_id=NEW.publication_id AND publication_version=NEW.publication_version FOR UPDATE;
 SELECT * INTO r FROM platform_contract.record_version WHERE storage_id=sid;
 IF (p.state='prepared' AND p.scope_id=r.scope_id AND r.knowledge_sequence<=p.accepted_sequence) IS NOT TRUE THEN RAISE EXCEPTION 'publication dependency scope/commit mismatch'; END IF;
 IF r.record_kind='Event' AND (r.body#>>'{publication_ref,id}'=p.publication_id AND r.body#>>'{publication_ref,version}'=p.publication_version) IS NOT TRUE THEN RAISE EXCEPTION 'event publication mismatch'; END IF;
 IF r.record_kind='Coverage' AND (r.body->>'policy_generation'=p.policy_generation::text) IS NOT TRUE THEN RAISE EXCEPTION 'coverage policy mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER publication_event_identity BEFORE INSERT ON platform_contract.publication_event_member FOR EACH ROW EXECUTE FUNCTION platform_contract.check_related_publication();
CREATE TRIGGER publication_coverage_identity BEFORE INSERT ON platform_contract.publication_coverage FOR EACH ROW EXECUTE FUNCTION platform_contract.check_related_publication();
CREATE FUNCTION platform_contract.head_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE mutable_fields text[];
BEGIN
 mutable_fields:=CASE TG_TABLE_NAME WHEN 'semantic_head' THEN ARRAY['version','storage_id'] WHEN 'scope_head' THEN ARRAY['scope_version'] WHEN 'binding_head' THEN ARRAY['binding_version'] ELSE ARRAY['revision'] END;
 IF (to_jsonb(OLD)-mutable_fields) IS DISTINCT FROM (to_jsonb(NEW)-mutable_fields) THEN RAISE EXCEPTION 'head key immutable'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER semantic_head_key BEFORE UPDATE ON platform_contract.semantic_head FOR EACH ROW EXECUTE FUNCTION platform_contract.head_identity();
CREATE TRIGGER filter_head_key BEFORE UPDATE ON platform_contract.saved_filter_head FOR EACH ROW EXECUTE FUNCTION platform_contract.head_identity();
CREATE TRIGGER attention_head_key BEFORE UPDATE ON platform_contract.case_attention_head FOR EACH ROW EXECUTE FUNCTION platform_contract.head_identity();
CREATE TRIGGER scope_head_key BEFORE UPDATE ON platform_contract.scope_head FOR EACH ROW EXECUTE FUNCTION platform_contract.head_identity();
CREATE TRIGGER binding_head_key BEFORE UPDATE ON platform_contract.binding_head FOR EACH ROW EXECUTE FUNCTION platform_contract.head_identity();
CREATE FUNCTION platform_contract.check_record_edge() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM platform_contract.record_version c JOIN platform_contract.record_version p ON (c.scope_id,c.profile_id,c.profile_version)=(p.scope_id,p.profile_id,p.profile_version) WHERE c.storage_id=NEW.child_storage_id AND p.storage_id=NEW.parent_storage_id)
 THEN RAISE EXCEPTION 'cross-profile record edge'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER record_edge_profile BEFORE INSERT ON platform_contract.record_edge FOR EACH ROW EXECUTE FUNCTION platform_contract.check_record_edge();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
ALTER TABLE platform_contract.publication ADD COLUMN bundle_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.staging_bundle;
ALTER TABLE platform_contract.publication ADD COLUMN outbox_id g2_contract.nonempty NOT NULL UNIQUE;
ALTER TABLE platform_contract.publication ADD COLUMN executor_job_id g2_contract.nonempty NOT NULL;
ALTER TABLE platform_contract.publication ADD FOREIGN KEY(outbox_id,executor_job_id) REFERENCES j1_contract.outbox_binding(outbox_id,executor_job_id);
ALTER TABLE platform_contract.export_manifest ADD COLUMN executor_job_id g2_contract.nonempty NOT NULL;
ALTER TABLE platform_contract.export_manifest ADD COLUMN root_ledger_id g2_contract.nonempty NOT NULL;
ALTER TABLE platform_contract.export_manifest ADD FOREIGN KEY(executor_job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id);
CREATE TABLE platform_contract.export_file (
 tenant_id g2_contract.nonempty NOT NULL,
 export_id g2_contract.nonempty NOT NULL,
 name text NOT NULL CHECK(name IN ('cases.csv','events.csv','evidence.csv','permit_profile.csv','licence_profile.csv','coverage.csv','links.csv','assertions.csv','lossless-public.json')),
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 file_sha256 g2_contract.sha256 NOT NULL,
 byte_count bigint NOT NULL CHECK(byte_count BETWEEN 0 AND 10485760),
 row_count bigint NOT NULL CHECK(row_count>=0),
 profile_id text,
 profile_version text,
 PRIMARY KEY(tenant_id,export_id,name),
 FOREIGN KEY(tenant_id,export_id) REFERENCES platform_contract.export_manifest,
 FOREIGN KEY(schema_id,schema_version) REFERENCES platform_contract.schema_revision,
 FOREIGN KEY(profile_id,profile_version) REFERENCES platform_contract.profile_registration MATCH FULL,
 CHECK((name IN ('permit_profile.csv','licence_profile.csv'))=(profile_id IS NOT NULL))
);
CREATE TRIGGER immutable_export_file BEFORE UPDATE ON platform_contract.export_file FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.export_file ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.export_file FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.export_file USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
CREATE FUNCTION platform_contract.check_transport_token() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.token_digest IS NOT NULL AND NOT EXISTS(SELECT 1 FROM platform_contract.cursor_authority WHERE token_digest=NEW.token_digest AND tenant_id=NEW.tenant_id) THEN RAISE EXCEPTION 'foreign tenant transport token'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER transport_token BEFORE INSERT OR UPDATE ON platform_contract.transport_attempt FOR EACH ROW EXECUTE FUNCTION platform_contract.check_transport_token();
CREATE FUNCTION platform_contract.export_immutable_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(OLD)-ARRAY['state','download_state','manifest_sha256','byte_count','record_count']) IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['state','download_state','manifest_sha256','byte_count','record_count']) THEN RAISE EXCEPTION 'export immutable request identity'; END IF;
 IF OLD.state NOT IN ('queued','generating') AND (OLD.manifest_sha256,OLD.byte_count,OLD.record_count) IS DISTINCT FROM (NEW.manifest_sha256,NEW.byte_count,NEW.record_count) THEN RAISE EXCEPTION 'export immutable generated manifest'; END IF;
 IF OLD.state IN ('withdrawn','expired','failed') AND NEW.state IN ('queued','generating','ready') THEN RAISE EXCEPTION 'export resurrection'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER export_immutable BEFORE UPDATE ON platform_contract.export_manifest FOR EACH ROW EXECUTE FUNCTION platform_contract.export_immutable_identity();
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
CREATE FUNCTION platform_contract.check_export_file() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE e platform_contract.export_manifest%ROWTYPE; p platform_contract.profile_registration%ROWTYPE;
BEGIN
 SELECT * INTO e FROM platform_contract.export_manifest WHERE tenant_id=NEW.tenant_id AND export_id=NEW.export_id FOR UPDATE;
 IF e.state NOT IN ('queued','generating') THEN RAISE EXCEPTION 'sealed export file set'; END IF;
 IF NEW.profile_id IS NOT NULL THEN
  SELECT * INTO p FROM platform_contract.profile_registration WHERE profile_id=NEW.profile_id AND profile_version=NEW.profile_version;
  IF ((NEW.name='permit_profile.csv' AND p.profile_kind='synthetic_permit_v1') OR (NEW.name='licence_profile.csv' AND p.profile_kind='synthetic_licence_v1')) IS NOT TRUE THEN RAISE EXCEPTION 'export profile mismatch'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER export_file_identity BEFORE INSERT ON platform_contract.export_file FOR EACH ROW EXECUTE FUNCTION platform_contract.check_export_file();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;

CREATE TRIGGER immutable_semantic_version BEFORE UPDATE ON platform_contract.semantic_version FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.semantic_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.semantic_version FORCE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;

CREATE TRIGGER immutable_session_scope BEFORE UPDATE ON platform_contract.session_scope FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.session_scope ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.session_scope FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.session_scope USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE platform_contract.discovery_session ADD COLUMN window_kind text NOT NULL CHECK(window_kind IN ('baseline','changes'));
ALTER TABLE platform_contract.discovery_session ADD COLUMN predecessor_session_id text;
ALTER TABLE platform_contract.discovery_session ADD COLUMN predecessor_token_digest g2_contract.sha256;
ALTER TABLE platform_contract.discovery_session ADD COLUMN complete_group_count bigint NOT NULL CHECK(complete_group_count BETWEEN 0 AND 10000);
ALTER TABLE platform_contract.discovery_session ADD CHECK((window_kind='baseline')=(predecessor_session_id IS NULL));
ALTER TABLE platform_contract.discovery_session ADD CHECK((predecessor_session_id IS NULL)=(predecessor_token_digest IS NULL));
ALTER TABLE platform_contract.discovery_session ADD CHECK(predecessor_session_id IS NULL OR predecessor_session_id<>session_id);
ALTER TABLE platform_contract.discovery_session ADD FOREIGN KEY(tenant_id,predecessor_session_id) REFERENCES platform_contract.discovery_session(tenant_id,session_id);
ALTER TABLE platform_contract.cursor_authority ADD UNIQUE(tenant_id,session_id,token_digest);
ALTER TABLE platform_contract.discovery_session ADD FOREIGN KEY(tenant_id,predecessor_session_id,predecessor_token_digest) REFERENCES platform_contract.cursor_authority(tenant_id,session_id,token_digest) MATCH SIMPLE;
ALTER TABLE platform_contract.page_result ADD UNIQUE(tenant_id,session_id,output_token_digest);
CREATE TABLE platform_contract.window_completion (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 terminal_token_digest g2_contract.sha256 NOT NULL,
 committed_at timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,session_id),
 UNIQUE(tenant_id,session_id,terminal_token_digest),
 FOREIGN KEY(tenant_id,session_id,terminal_token_digest) REFERENCES platform_contract.page_result(tenant_id,session_id,output_token_digest)
);
ALTER TABLE platform_contract.discovery_session ADD FOREIGN KEY(tenant_id,predecessor_session_id,predecessor_token_digest) REFERENCES platform_contract.window_completion(tenant_id,session_id,terminal_token_digest) MATCH SIMPLE;
CREATE TRIGGER immutable_window_completion BEFORE UPDATE ON platform_contract.window_completion FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.window_completion ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.window_completion FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON platform_contract.window_completion USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
CREATE FUNCTION platform_contract.check_window_completion() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM platform_contract.discovery_session s JOIN platform_contract.cursor_authority c ON c.tenant_id=s.tenant_id AND c.session_id=s.session_id WHERE s.tenant_id=NEW.tenant_id AND s.session_id=NEW.session_id AND c.token_digest=NEW.terminal_token_digest AND c.position=s.complete_group_count AND c.consumed_complete_groups=s.complete_group_count)
 THEN RAISE EXCEPTION 'checkpoint has not completed this window'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER window_completion_guard BEFORE INSERT ON platform_contract.window_completion FOR EACH ROW EXECUTE FUNCTION platform_contract.check_window_completion();
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
-- Relationship classes are closed: reciprocal membership is not derivation.
ALTER TABLE platform_contract.record_edge ADD COLUMN edge_class text GENERATED ALWAYS AS
 (CASE WHEN role IN ('event','case') THEN 'membership' WHEN role IN ('supersedes','corrects') THEN 'successor' ELSE 'dependency' END) STORED;
CREATE OR REPLACE FUNCTION platform_contract.check_record_edge() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c platform_contract.record_version%ROWTYPE; p platform_contract.record_version%ROWTYPE;
BEGIN
 SELECT * INTO c FROM platform_contract.record_version WHERE storage_id=NEW.child_storage_id;
 SELECT * INTO p FROM platform_contract.record_version WHERE storage_id=NEW.parent_storage_id;
 IF (c.scope_id=p.scope_id AND c.profile_id=p.profile_id AND c.profile_version=p.profile_version) IS NOT TRUE THEN RAISE EXCEPTION 'cross-profile record edge'; END IF;
 IF NEW.role='event' THEN
  IF (c.record_kind='Case' AND p.record_kind='Event' AND p.body#>>'{case_ref,id}'=c.object_id AND p.body#>>'{case_ref,version}'=c.version AND c.body->'publication_ref'=p.body->'publication_ref') IS NOT TRUE
  OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(c.body->'event_refs') x JOIN platform_contract.public_projection pr ON pr.projection_id=x#>>'{projection_ref,id}' AND pr.projection_version=x#>>'{projection_ref,version}' WHERE x->>'id'=p.object_id AND x->>'version'=p.version AND pr.storage_id=p.storage_id)
  THEN RAISE EXCEPTION 'invalid Case to Event membership'; END IF;
 ELSIF NEW.role='case' THEN
  IF (c.record_kind='Event' AND p.record_kind='Case' AND c.body#>>'{case_ref,id}'=p.object_id AND c.body#>>'{case_ref,version}'=p.version AND c.body->'publication_ref'=p.body->'publication_ref') IS NOT TRUE
  OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p.body->'event_refs') x JOIN platform_contract.public_projection pr ON pr.projection_id=x#>>'{projection_ref,id}' AND pr.projection_version=x#>>'{projection_ref,version}' WHERE x->>'id'=c.object_id AND x->>'version'=c.version AND pr.storage_id=c.storage_id)
  THEN RAISE EXCEPTION 'invalid Event to Case backreference'; END IF;
 ELSIF NEW.role='coverage' AND p.record_kind<>'Coverage' THEN
  RAISE EXCEPTION 'coverage edge targets wrong kind';
 ELSIF NEW.role IN ('supersedes','corrects') AND (c.record_kind=p.record_kind AND (c.object_id,c.version) IS DISTINCT FROM (p.object_id,p.version)) IS NOT TRUE THEN
  RAISE EXCEPTION 'invalid successor edge';
 END IF;
 -- DAG enforcement consumes ONLY dependency+successor edges, never membership.
 -- Caller must hold the control/scope/semantic graph locks before INSERT to
 -- serialize concurrent edges. This trigger is not a lock-order substitute.
 IF NEW.role NOT IN ('event','case') AND EXISTS(
  WITH RECURSIVE reachable(scope_id,record_kind,object_id,version) AS (
   SELECT p.scope_id::text,p.record_kind,p.object_id::text,p.version::text
   UNION
   SELECT parent.scope_id::text,parent.record_kind,parent.object_id::text,parent.version::text
   FROM reachable r JOIN platform_contract.record_version child
    ON (child.scope_id,child.record_kind,child.object_id,child.version)=(r.scope_id,r.record_kind,r.object_id,r.version)
   JOIN platform_contract.record_edge e ON e.child_storage_id=child.storage_id
   JOIN platform_contract.record_version parent ON parent.storage_id=e.parent_storage_id
   WHERE e.role NOT IN ('event','case')
  ) SELECT 1 FROM reachable WHERE (scope_id,record_kind,object_id,version)=(c.scope_id,c.record_kind,c.object_id,c.version)
 ) THEN RAISE EXCEPTION 'dependency/successor cycle'; END IF;
 RETURN NEW;
END $$;
-- Identity-successor relations are distinct from reciprocal case membership.
CREATE TABLE platform_contract.binding_successor (
 case_public_id g2_contract.nonempty NOT NULL,
 binding_version g2_contract.nonempty NOT NULL,
 successor_public_id g2_contract.nonempty NOT NULL,
 successor_binding_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(case_public_id,binding_version,successor_public_id,successor_binding_version),
 FOREIGN KEY(case_public_id,binding_version) REFERENCES platform_contract.binding_version,
 FOREIGN KEY(successor_public_id,successor_binding_version) REFERENCES platform_contract.binding_version(case_public_id,binding_version),
 CHECK((case_public_id,binding_version)<>(successor_public_id,successor_binding_version))
);
CREATE TRIGGER immutable_binding_successor BEFORE UPDATE ON platform_contract.binding_successor FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.binding_successor ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.binding_successor FORCE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
-- Exact public projection identity is distinct from semantic version/publication.
CREATE TABLE platform_contract.publication_evidence (
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 evidence_storage_id g2_contract.nonempty NOT NULL,
 record_kind text NOT NULL DEFAULT 'Evidence' CHECK(record_kind='Evidence'),
 evidence_id g2_contract.nonempty NOT NULL,
 evidence_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(publication_id,publication_version,evidence_storage_id),
 FOREIGN KEY(publication_id,publication_version) REFERENCES platform_contract.publication,
 FOREIGN KEY(evidence_storage_id,record_kind,evidence_id,evidence_version) REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version)
);
CREATE TABLE platform_contract.public_projection (
 projection_id g2_contract.nonempty NOT NULL,
 projection_version g2_contract.nonempty NOT NULL,
 storage_id g2_contract.nonempty NOT NULL,
 record_kind text NOT NULL CHECK(record_kind IN ('Event','Evidence')),
 object_id g2_contract.nonempty NOT NULL,
 version g2_contract.nonempty NOT NULL,
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(projection_id,projection_version),
 UNIQUE(projection_id,projection_version,storage_id,publication_id,publication_version),
 FOREIGN KEY(storage_id,record_kind,object_id,version) REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version),
 FOREIGN KEY(publication_id,publication_version) REFERENCES platform_contract.publication
);
CREATE FUNCTION platform_contract.check_public_projection() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.record_kind='Event' AND NOT EXISTS(SELECT 1 FROM platform_contract.publication_event_member WHERE publication_id=NEW.publication_id AND publication_version=NEW.publication_version AND event_storage_id=NEW.storage_id) THEN RAISE EXCEPTION 'event projection not in exact publication'; END IF;
 IF NEW.record_kind='Evidence' AND NOT EXISTS(SELECT 1 FROM platform_contract.publication_evidence WHERE publication_id=NEW.publication_id AND publication_version=NEW.publication_version AND evidence_storage_id=NEW.storage_id) THEN RAISE EXCEPTION 'evidence projection not in exact publication'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER public_projection_member BEFORE INSERT ON platform_contract.public_projection FOR EACH ROW EXECUTE FUNCTION platform_contract.check_public_projection();
CREATE FUNCTION platform_contract.check_publication_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM platform_contract.publication p JOIN platform_contract.record_version r ON r.scope_id=p.scope_id WHERE p.publication_id=NEW.publication_id AND p.publication_version=NEW.publication_version AND r.storage_id=NEW.evidence_storage_id AND p.state='prepared' AND r.knowledge_sequence<=p.accepted_sequence) THEN RAISE EXCEPTION 'evidence publication scope/commit mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER publication_evidence_guard BEFORE INSERT ON platform_contract.publication_evidence FOR EACH ROW EXECUTE FUNCTION platform_contract.check_publication_evidence();
CREATE TRIGGER immutable_public_projection BEFORE UPDATE ON platform_contract.public_projection FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_publication_evidence BEFORE UPDATE ON platform_contract.publication_evidence FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.public_projection ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.public_projection FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.publication_evidence FORCE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.schema_revision ADD COLUMN schema_root_id g2_contract.nonempty NOT NULL;
ALTER TABLE platform_contract.schema_revision ADD COLUMN json_pointer text NOT NULL CHECK(json_pointer='' OR json_pointer LIKE '/%');
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;

ALTER TABLE platform_contract.discovery_session ADD UNIQUE(tenant_id,session_id,query_fingerprint,query_version,schema_id,schema_version,policy_generation,projection_generation,auth_generation);
ALTER TABLE platform_contract.discovery_session ADD FOREIGN KEY(tenant_id,predecessor_session_id,query_fingerprint,query_version,schema_id,schema_version,policy_generation,projection_generation,auth_generation) REFERENCES platform_contract.discovery_session(tenant_id,session_id,query_fingerprint,query_version,schema_id,schema_version,policy_generation,projection_generation,auth_generation) MATCH SIMPLE;
-- Closed Platform semantic definitions are explicit successors, never relabelled F4 records.
CREATE TABLE platform_contract.semantic_definition (
 definition_kind text NOT NULL CHECK(definition_kind IN ('MappingProfile','Predicate','Materiality','ActivityFamily')),
 definition_id g2_contract.nonempty NOT NULL,
 definition_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL,
 schema_version g2_contract.nonempty NOT NULL,
 schema_selector text GENERATED ALWAYS AS ('/$defs/'||definition_kind) STORED,
 instance_artifact_sha256 g2_contract.sha256 NOT NULL,
 instance_selector g2_contract.nonempty NOT NULL,
 body_sha256 g2_contract.sha256 NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 PRIMARY KEY(definition_kind,definition_id,definition_version),
 FOREIGN KEY(schema_id,schema_version) REFERENCES platform_contract.schema_revision,
 CHECK((body#>>'{ref,id}'=definition_id AND body#>>'{ref,version}'=definition_version) IS TRUE),
 CHECK(octet_length(body::text)<=1048576)
);
CREATE TABLE platform_contract.profile_semantic_binding (
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 mapping_kind text NOT NULL DEFAULT 'MappingProfile' CHECK(mapping_kind='MappingProfile'),
 mapping_id g2_contract.nonempty NOT NULL, mapping_version g2_contract.nonempty NOT NULL,
 materiality_kind text NOT NULL DEFAULT 'Materiality' CHECK(materiality_kind='Materiality'),
 materiality_id g2_contract.nonempty NOT NULL, materiality_version g2_contract.nonempty NOT NULL,
 activity_kind text NOT NULL DEFAULT 'ActivityFamily' CHECK(activity_kind='ActivityFamily'),
 activity_id g2_contract.nonempty NOT NULL, activity_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(profile_id,profile_version),
 FOREIGN KEY(profile_id,profile_version) REFERENCES platform_contract.profile_registration,
 FOREIGN KEY(mapping_kind,mapping_id,mapping_version) REFERENCES platform_contract.semantic_definition,
 FOREIGN KEY(materiality_kind,materiality_id,materiality_version) REFERENCES platform_contract.semantic_definition,
 FOREIGN KEY(activity_kind,activity_id,activity_version) REFERENCES platform_contract.semantic_definition
);
CREATE TABLE platform_contract.profile_rule_registration (
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 rule_storage_id g2_contract.nonempty NOT NULL,
 record_type text NOT NULL DEFAULT 'F5.EventRule' CHECK(record_type='F5.EventRule'),
 rule_id g2_contract.nonempty NOT NULL,
 rule_version g2_contract.nonempty NOT NULL,
 rule_body_sha256 g2_contract.sha256 NOT NULL,
 instance_artifact_sha256 g2_contract.sha256 NOT NULL,
 instance_selector g2_contract.nonempty NOT NULL,
 PRIMARY KEY(profile_id,profile_version,rule_id,rule_version),
 UNIQUE(profile_id,profile_version,rule_storage_id),
 FOREIGN KEY(profile_id,profile_version) REFERENCES platform_contract.profile_semantic_binding,
 FOREIGN KEY(rule_storage_id,record_type,rule_id,rule_version) REFERENCES g2_contract.validated_record(storage_id,record_type,object_id,version_key)
);
CREATE TABLE platform_contract.mapping_predicate (
 mapping_kind text NOT NULL DEFAULT 'MappingProfile' CHECK(mapping_kind='MappingProfile'),
 mapping_id g2_contract.nonempty NOT NULL, mapping_version g2_contract.nonempty NOT NULL,
 predicate_kind text NOT NULL DEFAULT 'Predicate' CHECK(predicate_kind='Predicate'),
 predicate_id g2_contract.nonempty NOT NULL, predicate_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(mapping_id,mapping_version,predicate_id,predicate_version),
 FOREIGN KEY(mapping_kind,mapping_id,mapping_version) REFERENCES platform_contract.semantic_definition,
 FOREIGN KEY(predicate_kind,predicate_id,predicate_version) REFERENCES platform_contract.semantic_definition
);
CREATE FUNCTION platform_contract.check_registered_event_rule() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE sid text;
BEGIN
 sid:=CASE WHEN TG_TABLE_NAME='event_occurrence' THEN NEW.original_rule_storage_id ELSE NEW.rule_storage_id END;
 IF NOT EXISTS(SELECT 1 FROM platform_contract.profile_rule_registration r JOIN g2_contract.validated_record d ON d.storage_id=r.rule_storage_id WHERE r.profile_id=NEW.profile_id AND r.profile_version=NEW.profile_version AND r.rule_storage_id=sid AND d.body_sha256=r.rule_body_sha256)
 THEN RAISE EXCEPTION 'event rule not registered for exact profile/digest'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER event_rule_profile BEFORE INSERT ON platform_contract.event_version FOR EACH ROW EXECUTE FUNCTION platform_contract.check_registered_event_rule();
CREATE TRIGGER occurrence_rule_profile BEFORE INSERT ON platform_contract.event_occurrence FOR EACH ROW EXECUTE FUNCTION platform_contract.check_registered_event_rule();

CREATE TRIGGER immutable_semantic_definition BEFORE UPDATE ON platform_contract.semantic_definition FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.semantic_definition ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.semantic_definition FORCE ROW LEVEL SECURITY;

CREATE TRIGGER immutable_profile_semantic_binding BEFORE UPDATE ON platform_contract.profile_semantic_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.profile_semantic_binding ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.profile_semantic_binding FORCE ROW LEVEL SECURITY;

CREATE TRIGGER immutable_profile_rule_registration BEFORE UPDATE ON platform_contract.profile_rule_registration FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.profile_rule_registration ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.profile_rule_registration FORCE ROW LEVEL SECURITY;

CREATE TRIGGER immutable_mapping_predicate BEFORE UPDATE ON platform_contract.mapping_predicate FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE platform_contract.mapping_predicate ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_contract.mapping_predicate FORCE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;

ALTER TABLE platform_contract.schema_revision ADD COLUMN selected_sha256 g2_contract.sha256 NOT NULL;
