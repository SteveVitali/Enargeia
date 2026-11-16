-- D201 candidate PostgreSQL18/PostGIS physical design. NOT installed or runtime tested.
-- Install AFTER exact J1 and platform baseline. PostGIS extension is a prerequisite.
-- Retains g2/J1 control, commit, tenant, lease, job, root budget and outbox authorities.
-- All tables have PUBLIC revoked; no runtime grants are implied by this DDL.
-- JSON payloads require exact registered schema + semantic validator before owner write.
-- Writer methods in D201.md are normative for current-policy, DAG, body/edge equality,
-- expected heads, full impact, semantic validation, retention and publisher fencing.
CREATE SCHEMA engine_p2;
CREATE DOMAIN engine_p2.id AS text CHECK (VALUE <> '' AND octet_length(VALUE)<=512);
CREATE DOMAIN engine_p2.digest AS text CHECK (VALUE ~ '^[a-f0-9]{64}$');

CREATE TABLE engine_p2.schema_revision (
 schema_uri engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 schema_digest engine_p2.digest NOT NULL, validator_digest engine_p2.digest NOT NULL,
 identity_shape text NOT NULL CHECK(identity_shape IN ('id','id_version','public_id_version')),
 PRIMARY KEY(schema_uri,version), UNIQUE(schema_uri,version,schema_digest,validator_digest)
);
CREATE TABLE engine_p2.module_revision (
 module_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 family text NOT NULL CHECK(family IN ('kernel','H1','H2','H3','H4','H5','H6','H7','H8')),
 schema_uri engine_p2.id NOT NULL, schema_version engine_p2.id NOT NULL,
 definition_digest engine_p2.digest NOT NULL,
 PRIMARY KEY(module_id,version), FOREIGN KEY(schema_uri,schema_version) REFERENCES engine_p2.schema_revision
);
CREATE TABLE engine_p2.entity_type (
 type_id engine_p2.id PRIMARY KEY, owner_module engine_p2.id NOT NULL,
 type_class text NOT NULL CHECK(type_class IN ('source_record','entity')), 
 identity_scope_kind text NOT NULL CHECK(identity_scope_kind IN ('issuer_program','source_occurrence','jurisdiction_epoch','real_world_candidate','reference'))
);
CREATE TABLE engine_p2.type_revision (
 type_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_type,
 version engine_p2.id NOT NULL, module_id engine_p2.id NOT NULL, module_version engine_p2.id NOT NULL,
 definition_digest engine_p2.digest NOT NULL, PRIMARY KEY(type_id,version),
 FOREIGN KEY(module_id,module_version) REFERENCES engine_p2.module_revision
);
CREATE TABLE engine_p2.concept_revision (
 concept_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 module_id engine_p2.id NOT NULL, module_version engine_p2.id NOT NULL,
 scheme_id engine_p2.id NOT NULL, definition_digest engine_p2.digest NOT NULL,
 PRIMARY KEY(concept_id,version),
 FOREIGN KEY(module_id,module_version) REFERENCES engine_p2.module_revision
);
CREATE TABLE engine_p2.unit_definition (
 unit_id engine_p2.id PRIMARY KEY, dimension engine_p2.id NOT NULL,
 definition_digest engine_p2.digest NOT NULL
);
CREATE TABLE engine_p2.predicate_revision (
 predicate_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 module_id engine_p2.id NOT NULL, module_version engine_p2.id NOT NULL,
 value_kind text NOT NULL CHECK(value_kind IN ('object','text','decimal','boolean','concept','temporal','geometry','identifier','native','source_link')),
 relation_semantics text NOT NULL CHECK(relation_semantics IN ('literal','native_relation','association','identity','candidate')),
 multiplicity text NOT NULL CHECK(multiplicity IN ('one','many','unknown')),
 unit_rule text NOT NULL CHECK(unit_rule IN ('none','explicit_unit','explicit_currency','source_quantity_scope')),
 unit_dimension engine_p2.id, allowed_temporal_role engine_p2.id NOT NULL, definition_digest engine_p2.digest NOT NULL,
 PRIMARY KEY(predicate_id,version), UNIQUE(predicate_id,version,value_kind),
 FOREIGN KEY(module_id,module_version) REFERENCES engine_p2.module_revision,
 CHECK((value_kind IN ('object','source_link'))=(relation_semantics<>'literal'))
);
CREATE TABLE engine_p2.predicate_domain (
 predicate_id engine_p2.id NOT NULL, predicate_version engine_p2.id NOT NULL,
 type_id engine_p2.id NOT NULL, type_version engine_p2.id NOT NULL,
 PRIMARY KEY(predicate_id,predicate_version,type_id,type_version),
 FOREIGN KEY(predicate_id,predicate_version) REFERENCES engine_p2.predicate_revision,
 FOREIGN KEY(type_id,type_version) REFERENCES engine_p2.type_revision
);
CREATE TABLE engine_p2.predicate_range (
 predicate_id engine_p2.id NOT NULL, predicate_version engine_p2.id NOT NULL,
 type_id engine_p2.id NOT NULL, type_version engine_p2.id NOT NULL,
 PRIMARY KEY(predicate_id,predicate_version,type_id,type_version),
 FOREIGN KEY(predicate_id,predicate_version) REFERENCES engine_p2.predicate_revision,
 FOREIGN KEY(type_id,type_version) REFERENCES engine_p2.type_revision
);

CREATE TABLE engine_p2.artifact_version (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 kind engine_p2.id NOT NULL, artifact_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 schema_uri engine_p2.id NOT NULL, schema_version engine_p2.id NOT NULL,
 body jsonb CHECK(jsonb_typeof(body)='object' AND octet_length(body::text)<=1048576),
 body_object_id engine_p2.id,
 CHECK(num_nonnulls(body,body_object_id)=1),
 digest engine_p2.digest NOT NULL, digest_subject engine_p2.id NOT NULL, digest_codec engine_p2.id NOT NULL,
 producer_ref jsonb NOT NULL CHECK(jsonb_typeof(producer_ref)='object'), retention_ref engine_p2.id NOT NULL,
 recorded_at timestamptz NOT NULL, producer engine_p2.id NOT NULL,
 PRIMARY KEY(scope_id,kind,artifact_id,version),
 UNIQUE(kind,artifact_id,version),
 FOREIGN KEY(schema_uri,schema_version) REFERENCES engine_p2.schema_revision
);
CREATE TABLE engine_p2.artifact_dependency (
 child_scope g2_contract.nonempty NOT NULL, child_kind engine_p2.id NOT NULL,
 child_id engine_p2.id NOT NULL, child_version engine_p2.id NOT NULL,
 parent_scope g2_contract.nonempty NOT NULL, parent_kind engine_p2.id NOT NULL,
 parent_id engine_p2.id NOT NULL, parent_version engine_p2.id NOT NULL,
 role text NOT NULL CHECK(role IN ('value','selection','join','membership','inference','feature','label','model','contrary_evidence','control','schema','activation')),
 PRIMARY KEY(child_scope,child_kind,child_id,child_version,parent_scope,parent_kind,parent_id,parent_version,role),
 FOREIGN KEY(child_scope,child_kind,child_id,child_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(parent_scope,parent_kind,parent_id,parent_version) REFERENCES engine_p2.artifact_version,
 CHECK((child_scope,child_kind,child_id,child_version)<>(parent_scope,parent_kind,parent_id,parent_version))
);
CREATE INDEX artifact_reverse ON engine_p2.artifact_dependency(parent_scope,parent_kind,parent_id,parent_version);
CREATE TABLE engine_p2.artifact_head (
 scope_id g2_contract.nonempty NOT NULL, kind engine_p2.id NOT NULL,
 artifact_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,kind,artifact_id),
 FOREIGN KEY(scope_id,kind,artifact_id,version) REFERENCES engine_p2.artifact_version
);
-- Exact C202 artifact bodies stay in artifact_version. This is a relational sidecar,
-- not a second ActivationBinding or mutable copy of its authored state.
CREATE TABLE engine_p2.activation_binding (
 activation_id engine_p2.id NOT NULL, activation_version engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 artifact_kind engine_p2.id NOT NULL CHECK(artifact_kind='ActivationBinding'),
 program_kind engine_p2.id NOT NULL CHECK(program_kind='SemanticProgram'),
 program_scope g2_contract.nonempty NOT NULL,
 program_id engine_p2.id NOT NULL, program_version engine_p2.id NOT NULL,
 dependency_kind engine_p2.id NOT NULL CHECK(dependency_kind='DependencyManifest'),
 dependency_scope g2_contract.nonempty NOT NULL,
 dependency_id engine_p2.id NOT NULL, dependency_version engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 effective_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 outbox_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.outbox,
 PRIMARY KEY(activation_id,activation_version), UNIQUE(scope_id,effect_key),
 UNIQUE(scope_id,activation_id,activation_version),
 FOREIGN KEY(scope_id,artifact_kind,activation_id,activation_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(program_scope,program_kind,program_id,program_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(dependency_scope,dependency_kind,dependency_id,dependency_version) REFERENCES engine_p2.artifact_version,
 CHECK(expires_at>effective_at)
);
CREATE TABLE engine_p2.activation_head (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 activation_class engine_p2.id NOT NULL,
 activation_id engine_p2.id NOT NULL, activation_version engine_p2.id NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,activation_class),
 FOREIGN KEY(scope_id,activation_id,activation_version) REFERENCES engine_p2.activation_binding(scope_id,activation_id,activation_version)
);
-- Writer binds compile/profile-review/evaluation/replay-impact/promotion/task-policy/
-- authority/environment/state exactly through the C202 body and DependencyManifest.
-- Current invocation UseEvaluation is independently evaluated, never cached in its digest.

CREATE TABLE engine_p2.object_representation (
 object_id engine_p2.id PRIMARY KEY, scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 digest engine_p2.digest NOT NULL, digest_subject text NOT NULL CHECK(digest_subject IN ('original_bytes','selected_projection','extraction','canonical_segment','index_segment','result','manifest','logical_artifact')),
 byte_length bigint NOT NULL CHECK(byte_length>=0), media_type engine_p2.id NOT NULL,
 retention_ref engine_p2.id NOT NULL, observed_at timestamptz NOT NULL,
 state text NOT NULL CHECK(state IN ('verified','restricted','unavailable','erased')),
 UNIQUE(object_id,scope_id)
);
ALTER TABLE engine_p2.artifact_version ADD FOREIGN KEY(body_object_id) REFERENCES engine_p2.object_representation;
CREATE TABLE engine_p2.object_copy (
 copy_id engine_p2.id PRIMARY KEY, object_id engine_p2.id NOT NULL REFERENCES engine_p2.object_representation,
 store_id engine_p2.id NOT NULL, opaque_location engine_p2.id NOT NULL,
 provider_version text, verified_at timestamptz, last_checked_at timestamptz,
 state text NOT NULL CHECK(state IN ('staged','verified','restricted','delete_pending','deleted','missing','unknown')),
 retention_ref engine_p2.id NOT NULL, UNIQUE NULLS NOT DISTINCT(store_id,opaque_location,provider_version)
);
CREATE TABLE engine_p2.object_disposition (
 disposition_id engine_p2.id PRIMARY KEY, copy_id engine_p2.id NOT NULL REFERENCES engine_p2.object_copy,
 directive_ref engine_p2.id NOT NULL, job_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.job,
 action text NOT NULL CHECK(action IN ('restrict','delete','retain','verify','rewrite')),
 outcome text NOT NULL CHECK(outcome IN ('pending','completed','failed','requires_decision','unknown')),
 requested_at timestamptz NOT NULL, observed_at timestamptz,
 evidence_ref engine_p2.id, CHECK(outcome<>'completed' OR (observed_at IS NOT NULL AND evidence_ref IS NOT NULL))
);
CREATE TABLE engine_p2.native_observation (
 observation_id engine_p2.id PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 schema_digest engine_p2.digest NOT NULL, validator_digest engine_p2.digest NOT NULL,
 object_id engine_p2.id NOT NULL REFERENCES engine_p2.object_representation,
 origin_observation_id engine_p2.id NOT NULL,
 supersedes_observation_id engine_p2.id REFERENCES engine_p2.native_observation,
 native_preservation_ref jsonb NOT NULL CHECK(jsonb_typeof(native_preservation_ref)='object'),
 extraction_ref jsonb NOT NULL CHECK(jsonb_typeof(extraction_ref)='object'),
 observed_clock jsonb NOT NULL CHECK(jsonb_typeof(observed_clock)='object'),
 interpretation_created_at timestamptz NOT NULL,
 CHECK(body->>'kind'='NativeObservationV2' AND body->>'id'=observation_id),
 CHECK(body->>'canonical_semantics_status'='not_asserted_by_native_layer'),
 CHECK(body#>>'{policy_binding,gate_act}'='extract'),
 CHECK(body#>>'{policy_binding,f1_evaluation,request_scope,act}'='extract')
);
CREATE TABLE engine_p2.native_batch (
 batch_id engine_p2.id PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 acceptance_policy_body jsonb NOT NULL CHECK(jsonb_typeof(acceptance_policy_body)='object'),
 schema_digest engine_p2.digest NOT NULL, validator_digest engine_p2.digest NOT NULL,
 manifest_digest engine_p2.digest NOT NULL, accepted_at timestamptz NOT NULL,
 outbox_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.outbox,
 prior_batch_id engine_p2.id REFERENCES engine_p2.native_batch,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 UNIQUE(scope_id,effect_key),
 CHECK(body->>'kind'='NativeAcceptedBatchV2' AND body->>'id'=batch_id),
 CHECK(acceptance_policy_body->>'batch_id'=batch_id),
 CHECK(acceptance_policy_body->>'acceptance_decision_ref'=body->>'acceptance_decision_ref'),
 CHECK(acceptance_policy_body#>>'{policy_binding,gate_act}'='store'),
 CHECK(acceptance_policy_body#>>'{policy_binding,f1_evaluation,request_scope,act}'='store')
);
CREATE TABLE engine_p2.native_batch_member (
 batch_id engine_p2.id NOT NULL REFERENCES engine_p2.native_batch,
 observation_id engine_p2.id NOT NULL REFERENCES engine_p2.native_observation,
 PRIMARY KEY(batch_id,observation_id)
);
CREATE TABLE engine_p2.native_intake_adapter (
 adapter_id engine_p2.id PRIMARY KEY,
 target_observation_id engine_p2.id NOT NULL REFERENCES engine_p2.native_observation,
 legacy_storage_id g2_contract.nonempty REFERENCES g2_contract.validated_record,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 schema_digest engine_p2.digest NOT NULL, validator_digest engine_p2.digest NOT NULL,
 CHECK(body->>'id'=adapter_id AND body->>'target_native_observation_id'=target_observation_id),
 CHECK(body->>'changes_canonical_authority'='false')
);
-- Exact member/body set equality, native profile Ref digest subject, original clocks,
-- resource epoch, expected native head, actual accept/store evaluation and lineage are
-- revalidated by the C201 owner writer. Legacy F2 storage_id cannot be a V2 record.

CREATE TABLE engine_p2.canonical_segment (
 segment_id engine_p2.id PRIMARY KEY, scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 object_id engine_p2.id NOT NULL, schema_uri engine_p2.id NOT NULL, schema_version engine_p2.id NOT NULL,
 kind text NOT NULL CHECK(kind IN ('entities','assertions','closures','relations','lineage','key_index','reverse_index','native','coverage')),
 record_count bigint NOT NULL CHECK(record_count>=0), semantic_digest engine_p2.digest NOT NULL,
 validator_digest engine_p2.digest NOT NULL, index_manifest_digest engine_p2.digest NOT NULL,
 validation_receipt_id engine_p2.id NOT NULL, sealed_at timestamptz NOT NULL,
 FOREIGN KEY(object_id,scope_id) REFERENCES engine_p2.object_representation(object_id,scope_id),
 FOREIGN KEY(schema_uri,schema_version) REFERENCES engine_p2.schema_revision,
 UNIQUE(segment_id,scope_id)
);
CREATE TABLE engine_p2.segment_member (
 scope_id g2_contract.nonempty NOT NULL, knowledge_sequence bigint NOT NULL,
 segment_id engine_p2.id NOT NULL, membership text NOT NULL CHECK(membership IN ('add','replace_physical')),
 PRIMARY KEY(scope_id,knowledge_sequence,segment_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(segment_id,scope_id) REFERENCES engine_p2.canonical_segment(segment_id,scope_id)
);

CREATE TABLE engine_p2.entity_anchor (
 entity_id engine_p2.id PRIMARY KEY,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 type_id engine_p2.id NOT NULL, type_version engine_p2.id NOT NULL,
 identity_scope engine_p2.id NOT NULL,
 evidence_basis text NOT NULL CHECK(evidence_basis IN ('source_described','candidate_real_world','independently_supported')),
 created_sequence bigint NOT NULL,
 FOREIGN KEY(type_id,type_version) REFERENCES engine_p2.type_revision,
 FOREIGN KEY(scope_id,created_sequence) REFERENCES g2_contract.commit_point,
 UNIQUE(entity_id,type_id,type_version)
);
-- No second native-occurrence authority: use exact g2_contract.native_occurrence identity tuple.
CREATE TABLE engine_p2.native_entity_link (
 source_record_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.native_occurrence,
 entity_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_anchor,
 scope_id g2_contract.nonempty NOT NULL, knowledge_sequence bigint NOT NULL,
 basis_ref engine_p2.id NOT NULL, PRIMARY KEY(source_record_id,entity_id,scope_id,knowledge_sequence),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point
);

-- Explicit successor registration capability; original F1..F6 schemas/rows remain unchanged.
ALTER TABLE g2_contract.schema_catalog DROP CONSTRAINT schema_catalog_semantic_owner_check;
ALTER TABLE g2_contract.schema_catalog ADD CONSTRAINT schema_catalog_semantic_owner_check
 CHECK(semantic_owner IN ('F1','F2','F3','F4','F5','F6','D201'));
-- Installer registers D201.SourceRecordHandleV2, owner D201, identity_shape=id,
-- tenant_private=false, exact D201 schema URI/digest; no guessed hardcoded file digest.
ALTER TABLE g2_contract.native_occurrence ADD UNIQUE(source_record_id,storage_id);
ALTER TABLE g2_contract.validated_record ADD CHECK(record_type<>'D201.SourceRecordHandleV2' OR
 (version_key='' AND body->>'kind'='SourceRecordHandleV2' AND body->>'id'=object_id AND
 body#>>'{created_commit,scope_id}'=scope_id AND
 (body#>>'{created_commit,sequence}')::bigint=knowledge_sequence));
CREATE TABLE engine_p2.native_handle_v2 (
 source_record_id g2_contract.nonempty PRIMARY KEY,
 storage_id g2_contract.nonempty NOT NULL UNIQUE,
 record_type g2_contract.nonempty NOT NULL CHECK(record_type='D201.SourceRecordHandleV2'),
 version_key text NOT NULL CHECK(version_key=''),
 scope_id g2_contract.nonempty NOT NULL, created_sequence bigint NOT NULL CHECK(created_sequence>0),
 FOREIGN KEY(source_record_id,storage_id) REFERENCES g2_contract.native_occurrence(source_record_id,storage_id),
 FOREIGN KEY(storage_id,record_type,source_record_id,version_key)
 REFERENCES g2_contract.validated_record(storage_id,record_type,object_id,version_key),
 FOREIGN KEY(scope_id,created_sequence) REFERENCES g2_contract.commit_point
);
CREATE TABLE engine_p2.native_handle_attachment (
 scope_id g2_contract.nonempty NOT NULL,
 artifact_kind engine_p2.id NOT NULL CHECK(artifact_kind='NativeHandleAttachment'),
 attachment_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 source_record_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.native_occurrence,
 observation_id engine_p2.id NOT NULL, batch_id engine_p2.id NOT NULL,
 accepted_sequence bigint NOT NULL,
 PRIMARY KEY(scope_id,attachment_id,version),
 FOREIGN KEY(scope_id,artifact_kind,attachment_id,version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(batch_id,observation_id) REFERENCES engine_p2.native_batch_member,
 FOREIGN KEY(scope_id,accepted_sequence) REFERENCES g2_contract.commit_point
);
-- Registration transaction: verify V2 batch membership/current derive+store guards,
-- exact complete native tuple and one registry ID; assign actual positive commit;
-- insert exact validated_record body, native_occurrence, native_handle_v2, attachment,
-- source_subject and observation_subject with one outbox. No canonical activation/fact.
-- Existing legacy tuple keeps its original F3 validated_record/storage_id and ID;
-- V2 attachment proves exact adaptation without rewriting the original F3 body.
CREATE TABLE engine_p2.source_subject (
 source_record_id g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.native_occurrence,
 registered_type engine_p2.id NOT NULL, type_version engine_p2.id NOT NULL,
 identity_scope engine_p2.id NOT NULL,
 FOREIGN KEY(registered_type,type_version) REFERENCES engine_p2.type_revision,
 UNIQUE(source_record_id,registered_type,type_version)
);
CREATE TABLE engine_p2.observation_subject (
 observation_id engine_p2.id NOT NULL REFERENCES engine_p2.native_observation,
 source_record_id g2_contract.nonempty NOT NULL REFERENCES engine_p2.source_subject,
 binding_body jsonb NOT NULL CHECK(jsonb_typeof(binding_body)='object'),
 PRIMARY KEY(observation_id,source_record_id),
 CHECK(binding_body->>'observation_id'=observation_id),
 CHECK(binding_body#>>'{source_subject,id}'=source_record_id),
 CHECK(binding_body#>>'{source_subject,kind}'='source_record'),
 CHECK(binding_body->>'basis'='source_described_only')
);

CREATE TABLE engine_p2.temporal_extent (
 extent_id engine_p2.id PRIMARY KEY,
 shape text NOT NULL CHECK(shape IN ('point','state_interval','change_window','unknown')),
 domain text NOT NULL CHECK(domain IN ('date','local','instant','unknown')),
 precision text NOT NULL CHECK(precision IN ('year','month','day','second','fractional_second','unknown')),
 timezone_basis text,
 lower_state text NOT NULL CHECK(lower_state IN ('known','unknown','unbounded')),
 upper_state text NOT NULL CHECK(upper_state IN ('known','unknown','unbounded')),
 lower_date date, upper_date date, lower_local timestamp, upper_local timestamp,
 lower_instant timestamptz, upper_instant timestamptz,
 bounds text NOT NULL CHECK(bounds IN ('[)', '[]', '(]', '()', 'closed_point','unknown')),
 native_literal text, uncertainty_reason text,
 CHECK((lower_state='known')=(num_nonnulls(lower_date,lower_local,lower_instant)=1)),
 CHECK((upper_state='known')=(num_nonnulls(upper_date,upper_local,upper_instant)=1)),
 CHECK(domain='date' OR (lower_date IS NULL AND upper_date IS NULL)),
 CHECK(domain='local' OR (lower_local IS NULL AND upper_local IS NULL)),
 CHECK(domain='instant' OR (lower_instant IS NULL AND upper_instant IS NULL)),
 CHECK(domain<>'instant' OR timezone_basis IS NOT NULL),
 CHECK(lower_date IS NULL OR upper_date IS NULL OR lower_date<=upper_date),
 CHECK(lower_local IS NULL OR upper_local IS NULL OR lower_local<=upper_local),
 CHECK(lower_instant IS NULL OR upper_instant IS NULL OR lower_instant<=upper_instant),
 CHECK(shape<>'point' OR (lower_state='known' AND upper_state='known' AND bounds='closed_point' AND lower_date IS NOT DISTINCT FROM upper_date AND lower_local IS NOT DISTINCT FROM upper_local AND lower_instant IS NOT DISTINCT FROM upper_instant)),
 CHECK(shape<>'unknown' OR uncertainty_reason IS NOT NULL)
);
CREATE TABLE engine_p2.geometry_value (
 geometry_id engine_p2.id PRIMARY KEY,
 original_crs engine_p2.id NOT NULL, original_wkb bytea NOT NULL,
 normalized_geom geometry(Geometry,4326), transform_ref engine_p2.id,
 geometry_role engine_p2.id NOT NULL,
 precision_kind text NOT NULL CHECK(precision_kind IN ('surveyed','rooftop','parcel','centroid','address_interpolated','publisher_unspecified','unknown')),
 accuracy_m numeric CHECK(accuracy_m>=0), uncertainty_reason text,
 CHECK(normalized_geom IS NULL OR transform_ref IS NOT NULL)
);
CREATE INDEX geometry_gist ON engine_p2.geometry_value USING gist(normalized_geom);
CREATE TABLE engine_p2.identifier_value (
 identifier_id engine_p2.id PRIMARY KEY, literal text NOT NULL,
 issuer engine_p2.id, namespace engine_p2.id, program engine_p2.id,
 epoch engine_p2.id, unknown_reason text,
 CHECK((issuer IS NOT NULL AND namespace IS NOT NULL) OR unknown_reason IS NOT NULL)
);
CREATE INDEX identifier_lookup ON engine_p2.identifier_value(issuer,namespace,program,epoch,literal);
-- Sole row-mode canonical body: full C202 AssertionProposalV2 plus acceptance sidecar.
-- Proposal knowledge_commit remains null; actual acceptance lives in these columns.
CREATE TABLE engine_p2.assertion_version (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, known_from bigint NOT NULL,
 proposal_effect_id engine_p2.id NOT NULL,
 proposal_body jsonb NOT NULL CHECK(jsonb_typeof(proposal_body)='object'),
 schema_digest engine_p2.digest NOT NULL, validator_digest engine_p2.digest NOT NULL,
 semantic_digest engine_p2.digest NOT NULL, retention_ref engine_p2.id NOT NULL,
 subject_kind text NOT NULL CHECK(subject_kind IN ('source_record','entity')),
 source_record_id g2_contract.nonempty REFERENCES engine_p2.source_subject,
 entity_id engine_p2.id REFERENCES engine_p2.entity_anchor,
 predicate_id engine_p2.id NOT NULL, predicate_version engine_p2.id NOT NULL,
 polarity text NOT NULL CHECK(polarity IN ('asserts','denies','unknown')),
 origin text NOT NULL CHECK(origin IN ('native_field','source_semantic_mapping','inference','adjudication')),
 activation_id engine_p2.id NOT NULL, activation_version engine_p2.id NOT NULL,
 PRIMARY KEY(assertion_id,version), UNIQUE(assertion_id,version,scope_id,known_from),
 FOREIGN KEY(scope_id,known_from) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(predicate_id,predicate_version) REFERENCES engine_p2.predicate_revision,
 FOREIGN KEY(activation_id,activation_version) REFERENCES engine_p2.activation_binding,
 CHECK((subject_kind='source_record')=(source_record_id IS NOT NULL)),
 CHECK((subject_kind='entity')=(entity_id IS NOT NULL)),
 CHECK(proposal_body->>'effect_id'=proposal_effect_id),
 CHECK(proposal_body->'knowledge_commit'='null'::jsonb),
 CHECK(proposal_body#>>'{subject,kind}'=subject_kind),
 CHECK(proposal_body#>>'{subject,id}'=coalesce(source_record_id::text,entity_id::text)),
 CHECK(proposal_body#>>'{predicate,id}'=predicate_id AND proposal_body#>>'{predicate,version}'=predicate_version),
 CHECK(proposal_body->>'polarity'=polarity AND proposal_body->>'origin'=origin)
);
-- assertion_index is derived and may not represent all F3 native payloads. Native body
-- is never narrowed/coerced to fit it. Query capability coverage prevents silent omission.
CREATE TABLE engine_p2.assertion_index (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, known_from bigint NOT NULL,
 subject_id engine_p2.id, source_record_id g2_contract.nonempty, subject_type engine_p2.id NOT NULL, subject_type_version engine_p2.id NOT NULL,
 predicate_id engine_p2.id NOT NULL, predicate_version engine_p2.id NOT NULL,
 value_kind text NOT NULL,
 value_state text NOT NULL CHECK(value_state IN ('present','explicit_null','empty_string','source_omitted','not_in_schema','policy_omitted','xml_nil','unavailable','unknown')),
 object_id engine_p2.id, object_type engine_p2.id, object_type_version engine_p2.id,
 text_value text, decimal_value numeric, boolean_value boolean,
 concept_id engine_p2.id, concept_version engine_p2.id,
 temporal_value engine_p2.id REFERENCES engine_p2.temporal_extent,
 geometry_id engine_p2.id REFERENCES engine_p2.geometry_value,
 identifier_id engine_p2.id REFERENCES engine_p2.identifier_value,
 unit_id engine_p2.id REFERENCES engine_p2.unit_definition, currency_code text, quantity_scope engine_p2.id,
 valid_extent_id engine_p2.id REFERENCES engine_p2.temporal_extent,
 temporal_role engine_p2.id NOT NULL,
 origin text NOT NULL CHECK(origin IN ('native_field','source_semantic_mapping','inference','adjudication')),
 polarity text NOT NULL CHECK(polarity IN ('asserts','denies','unknown')),
 projection_version engine_p2.id NOT NULL,
 projection_status text NOT NULL CHECK(projection_status IN ('lossless','native_only','unavailable')),
 projection_receipt_ref engine_p2.id NOT NULL,
 support_state text NOT NULL CHECK(support_state IN ('supported','contradicted','unresolved','unavailable')),
 conflict_group engine_p2.id, unknown_reason text,
 activation_id engine_p2.id NOT NULL, activation_version engine_p2.id NOT NULL,
 lineage_ref engine_p2.id NOT NULL, semantic_digest engine_p2.digest NOT NULL,
 PRIMARY KEY(assertion_id,version),
 FOREIGN KEY(assertion_id,version,scope_id,known_from) REFERENCES engine_p2.assertion_version(assertion_id,version,scope_id,known_from),
 FOREIGN KEY(activation_id,activation_version) REFERENCES engine_p2.activation_binding,
 CHECK(num_nonnulls(subject_id,source_record_id)=1),
 FOREIGN KEY(source_record_id,subject_type,subject_type_version) REFERENCES engine_p2.source_subject(source_record_id,registered_type,type_version),
 FOREIGN KEY(scope_id,known_from) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(subject_id,subject_type,subject_type_version) REFERENCES engine_p2.entity_anchor(entity_id,type_id,type_version),
 FOREIGN KEY(predicate_id,predicate_version,subject_type,subject_type_version) REFERENCES engine_p2.predicate_domain,
 FOREIGN KEY(predicate_id,predicate_version,value_kind) REFERENCES engine_p2.predicate_revision(predicate_id,version,value_kind),
 FOREIGN KEY(concept_id,concept_version) REFERENCES engine_p2.concept_revision,
 FOREIGN KEY(object_id,object_type,object_type_version) REFERENCES engine_p2.entity_anchor(entity_id,type_id,type_version) MATCH FULL,
 FOREIGN KEY(predicate_id,predicate_version,object_type,object_type_version) REFERENCES engine_p2.predicate_range,
 CHECK((object_id IS NULL)=(object_type IS NULL)), CHECK((object_id IS NULL)=(object_type_version IS NULL)),
 CHECK((concept_id IS NULL)=(concept_version IS NULL)),
 CHECK(currency_code IS NULL OR currency_code ~ '^[A-Z]{3}$'),
 CHECK(projection_status<>'lossless' OR ((value_state IN ('present','empty_string'))=(num_nonnulls(object_id,text_value,decimal_value,boolean_value,concept_id,temporal_value,geometry_id,identifier_id)=1))),
 CHECK(projection_status='lossless' OR num_nonnulls(object_id,text_value,decimal_value,boolean_value,concept_id,temporal_value,geometry_id,identifier_id)=0),
 CHECK(value_kind='object' OR object_id IS NULL), CHECK(value_kind='text' OR text_value IS NULL),
 CHECK(value_kind='decimal' OR decimal_value IS NULL), CHECK(value_kind='boolean' OR boolean_value IS NULL),
 CHECK(value_kind='concept' OR concept_id IS NULL), CHECK(value_kind='temporal' OR temporal_value IS NULL),
 CHECK(value_kind='geometry' OR geometry_id IS NULL), CHECK(value_kind='identifier' OR identifier_id IS NULL),
 CHECK(projection_status<>'lossless' OR value_kind<>'native'),
 CHECK(projection_status<>'lossless' OR value_state<>'empty_string' OR (value_kind='text' AND text_value='')),
 CHECK(value_state NOT IN ('unknown','unavailable') OR unknown_reason IS NOT NULL)
);
CREATE INDEX assertion_subject ON engine_p2.assertion_index(subject_id,predicate_id,predicate_version,known_from,assertion_id,version);
CREATE INDEX assertion_object ON engine_p2.assertion_index(object_id,predicate_id,predicate_version,known_from,assertion_id,version) WHERE object_id IS NOT NULL;
CREATE INDEX assertion_population ON engine_p2.assertion_index(scope_id,subject_type,predicate_id,known_from,subject_id);
CREATE INDEX assertion_decimal ON engine_p2.assertion_index(predicate_id,predicate_version,unit_id,currency_code,decimal_value,subject_id) WHERE decimal_value IS NOT NULL;
CREATE INDEX assertion_concept ON engine_p2.assertion_index(predicate_id,predicate_version,concept_id,concept_version,subject_id) WHERE concept_id IS NOT NULL;
-- Derived exact F3 EntityLinkValue source_record branch, never fake entity anchors.
CREATE TABLE engine_p2.source_link_index (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, known_from bigint NOT NULL,
 source_record_id g2_contract.nonempty, subject_id engine_p2.id,
 subject_type engine_p2.id NOT NULL, subject_type_version engine_p2.id NOT NULL,
 target_record_id g2_contract.nonempty NOT NULL,
 target_type engine_p2.id NOT NULL, target_type_version engine_p2.id NOT NULL,
 predicate_id engine_p2.id NOT NULL, predicate_version engine_p2.id NOT NULL,
 support_state text NOT NULL CHECK(support_state IN ('supported','contradicted','unresolved','unavailable')),
 projection_receipt_ref engine_p2.id NOT NULL, semantic_digest engine_p2.digest NOT NULL,
 PRIMARY KEY(assertion_id,version),
 FOREIGN KEY(assertion_id,version,scope_id,known_from) REFERENCES engine_p2.assertion_version(assertion_id,version,scope_id,known_from),
 CHECK(num_nonnulls(source_record_id,subject_id)=1),
 FOREIGN KEY(source_record_id,subject_type,subject_type_version) REFERENCES engine_p2.source_subject(source_record_id,registered_type,type_version),
 FOREIGN KEY(subject_id,subject_type,subject_type_version) REFERENCES engine_p2.entity_anchor(entity_id,type_id,type_version),
 FOREIGN KEY(target_record_id,target_type,target_type_version) REFERENCES engine_p2.source_subject(source_record_id,registered_type,type_version),
 FOREIGN KEY(predicate_id,predicate_version,subject_type,subject_type_version) REFERENCES engine_p2.predicate_domain,
 FOREIGN KEY(predicate_id,predicate_version,target_type,target_type_version) REFERENCES engine_p2.predicate_range
);
CREATE INDEX source_link_out ON engine_p2.source_link_index(source_record_id,predicate_id,predicate_version,known_from);
CREATE INDEX source_link_in ON engine_p2.source_link_index(target_record_id,predicate_id,predicate_version,known_from);
CREATE TABLE engine_p2.assertion_closure (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, known_from bigint NOT NULL, known_to bigint NOT NULL,
 cause text NOT NULL CHECK(cause IN ('superseded','semantic_retracted','semantic_withdrawn')),
 decision_ref engine_p2.id NOT NULL, PRIMARY KEY(assertion_id,version),
 FOREIGN KEY(assertion_id,version,scope_id,known_from) REFERENCES engine_p2.assertion_version(assertion_id,version,scope_id,known_from),
 FOREIGN KEY(scope_id,known_to) REFERENCES g2_contract.commit_point,
 CHECK(known_to>known_from)
);
CREATE TABLE engine_p2.assertion_dependency (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 parent_kind engine_p2.id NOT NULL, parent_id engine_p2.id NOT NULL,
 parent_version text NOT NULL, -- '' exclusively for actual unversioned identity; body never receives fake version.
 parent_scope g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 role text NOT NULL CHECK(role IN ('value','selection','join','membership','inference','feature','label','model','contrary_evidence','control')),
 dependency_kind text NOT NULL CHECK(dependency_kind IN ('evidence','negative_coverage','mapping','ontology','calibration','policy','publication','projection','identity','other_registered')),
 field_selector engine_p2.id NOT NULL,
 PRIMARY KEY(assertion_id,version,parent_kind,parent_id,parent_version,role,field_selector),
 FOREIGN KEY(assertion_id,version) REFERENCES engine_p2.assertion_version
);
-- Typed parent resolution and same-scope/body equality are checked against exact source schema catalog.
-- A generic FK to a guessed parent body version would violate F1/F2 identity semantics.
CREATE INDEX assertion_reverse ON engine_p2.assertion_dependency(parent_scope,parent_kind,parent_id,parent_version);

-- D202 immutable manifest/decision/support acceptance follows the same g2 commit.
CREATE TABLE engine_p2.accepted_artifact (
 scope_id g2_contract.nonempty NOT NULL,
 kind engine_p2.id NOT NULL, artifact_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 knowledge_sequence bigint NOT NULL,
 PRIMARY KEY(scope_id,kind,artifact_id,version),
 FOREIGN KEY(scope_id,kind,artifact_id,version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 UNIQUE(scope_id,kind,artifact_id,version,knowledge_sequence)
);
CREATE TABLE engine_p2.operation_effect (
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 operation_kind engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 subject_scope g2_contract.nonempty NOT NULL, subject_kind engine_p2.id NOT NULL,
 subject_id engine_p2.id NOT NULL, subject_version engine_p2.id NOT NULL,
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY(root_ledger_id,operation_kind,effect_key),
 UNIQUE(root_ledger_id,operation_kind,effect_key,fingerprint),
 FOREIGN KEY(subject_scope,subject_kind,subject_id,subject_version) REFERENCES engine_p2.artifact_version
);
CREATE TABLE engine_p2.operation_effect_outcome (
 root_ledger_id g2_contract.nonempty NOT NULL, operation_kind engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, outcome_id engine_p2.id NOT NULL,
 outcome_ref jsonb NOT NULL CHECK(jsonb_typeof(outcome_ref)='object'),
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY(root_ledger_id,operation_kind,effect_key,outcome_id),
 FOREIGN KEY(root_ledger_id,operation_kind,effect_key) REFERENCES engine_p2.operation_effect
);
-- Immutable idempotency history; replan registers a new key, never overwrites old subject.
CREATE TABLE engine_p2.commit_group (
 group_id engine_p2.id PRIMARY KEY,
 operation_kind engine_p2.id NOT NULL CHECK(operation_kind='canonical_change'),
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 receipt_scope g2_contract.nonempty NOT NULL,
 receipt_kind engine_p2.id NOT NULL CHECK(receipt_kind='CommitGroupReceipt'),
 receipt_id engine_p2.id NOT NULL, receipt_version engine_p2.id NOT NULL,
 accepted_at timestamptz NOT NULL,
 UNIQUE(root_ledger_id,effect_key),
 FOREIGN KEY(root_ledger_id,operation_kind,effect_key,fingerprint) REFERENCES engine_p2.operation_effect(root_ledger_id,operation_kind,effect_key,fingerprint),
 FOREIGN KEY(receipt_scope,receipt_kind,receipt_id,receipt_version) REFERENCES engine_p2.artifact_version,
 UNIQUE(group_id,root_ledger_id)
);
CREATE TABLE engine_p2.commit_group_member (
 group_id engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, knowledge_sequence bigint NOT NULL,
 job_id g2_contract.nonempty NOT NULL, root_ledger_id g2_contract.nonempty NOT NULL,
 fence bigint NOT NULL CHECK(fence>0),
 participant_effect_key engine_p2.id NOT NULL,
 outbox_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.outbox,
 PRIMARY KEY(group_id,scope_id), UNIQUE(scope_id,knowledge_sequence),
 UNIQUE(group_id,scope_id,knowledge_sequence),
 FOREIGN KEY(group_id,root_ledger_id) REFERENCES engine_p2.commit_group(group_id,root_ledger_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(job_id,scope_id) REFERENCES j1_contract.job(job_id,scope_id),
 FOREIGN KEY(job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id)
);
CREATE TABLE engine_p2.commit_requirement (
 scope_id g2_contract.nonempty NOT NULL, knowledge_sequence bigint NOT NULL,
 required_scope_id g2_contract.nonempty NOT NULL, required_sequence bigint NOT NULL CHECK(required_sequence>0),
 PRIMARY KEY(scope_id,knowledge_sequence,required_scope_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(required_scope_id,required_sequence) REFERENCES g2_contract.commit_point DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX commit_requirement_target ON engine_p2.commit_requirement(required_scope_id,required_sequence);
-- Exact cumulative prefix frontier: prior prefix + all accepted parents + every
-- member of this atomic group, transitive max per scope. Completeness is writer-validated.
-- All group/member/commit/effect/heads/frontier/outbox writes occur in ONE PG transaction.
CREATE TABLE engine_p2.change_set (
 change_set_id engine_p2.id PRIMARY KEY, scope_id g2_contract.nonempty NOT NULL,
 group_id engine_p2.id NOT NULL,
 knowledge_sequence bigint NOT NULL,
 manifest_kind engine_p2.id NOT NULL CHECK(manifest_kind IN ('ContentManifest','NativeHandlePlan')),
 manifest_id engine_p2.id NOT NULL, manifest_version engine_p2.id NOT NULL,
 manifest_scope g2_contract.nonempty NOT NULL, manifest_knowledge_sequence bigint NOT NULL,
 job_id g2_contract.nonempty NOT NULL, root_ledger_id g2_contract.nonempty NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 proposal_body jsonb NOT NULL CHECK(jsonb_typeof(proposal_body)='object'),
 UNIQUE(scope_id,effect_key),
 FOREIGN KEY(group_id,scope_id,knowledge_sequence) REFERENCES engine_p2.commit_group_member(group_id,scope_id,knowledge_sequence),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(manifest_scope,manifest_kind,manifest_id,manifest_version,manifest_knowledge_sequence) REFERENCES engine_p2.accepted_artifact(scope_id,kind,artifact_id,version,knowledge_sequence),
 FOREIGN KEY(group_id,manifest_scope,manifest_knowledge_sequence) REFERENCES engine_p2.commit_group_member(group_id,scope_id,knowledge_sequence),
 FOREIGN KEY(job_id,scope_id) REFERENCES j1_contract.job(job_id,scope_id),
 FOREIGN KEY(job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id)
);
CREATE TABLE engine_p2.canonical_head (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 kind engine_p2.id NOT NULL, object_id engine_p2.id NOT NULL,
 version engine_p2.id NOT NULL, knowledge_sequence bigint NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,kind,object_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point
);
-- Canonical logical ref resolution is exact body/segment lookup. This head never owns
-- legacy g2 semantic records; a checked import has one recorded authoritative lane.
CREATE TABLE engine_p2.resolution_view_version (
 scope_id g2_contract.nonempty NOT NULL, view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 plan_kind engine_p2.id NOT NULL CHECK(plan_kind='MembershipPlan'),
 plan_id engine_p2.id NOT NULL, plan_version engine_p2.id NOT NULL, knowledge_sequence bigint NOT NULL,
 policy_ref jsonb NOT NULL CHECK(jsonb_typeof(policy_ref)='object'),
 representative_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_anchor,
 PRIMARY KEY(scope_id,view_id,version),
 FOREIGN KEY(scope_id,plan_kind,plan_id,plan_version,knowledge_sequence) REFERENCES engine_p2.accepted_artifact(scope_id,kind,artifact_id,version,knowledge_sequence)
);
CREATE TABLE engine_p2.resolution_member (
 scope_id g2_contract.nonempty NOT NULL, view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 entity_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_anchor,
 PRIMARY KEY(scope_id,view_id,version,entity_id),
 FOREIGN KEY(scope_id,view_id,version) REFERENCES engine_p2.resolution_view_version
);
CREATE INDEX resolution_entity ON engine_p2.resolution_member(entity_id,scope_id,view_id,version);
CREATE TABLE engine_p2.resolution_head (
 scope_id g2_contract.nonempty NOT NULL, view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,view_id),
 FOREIGN KEY(scope_id,view_id,version) REFERENCES engine_p2.resolution_view_version
);
CREATE TABLE engine_p2.resolution_member_head (
 scope_id g2_contract.nonempty NOT NULL,
 entity_id engine_p2.id NOT NULL,
 view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,entity_id),
 FOREIGN KEY(scope_id,view_id,version,entity_id) REFERENCES engine_p2.resolution_member
);
-- Lock all before/after anchors and current member-head rows in deterministic order;
-- compare complete assignment partition, never just one newly invented view ID.
CREATE TABLE engine_p2.support_attachment (
 scope_id g2_contract.nonempty NOT NULL,
 kind engine_p2.id NOT NULL CHECK(kind='SupportAttachment'),
 attachment_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 knowledge_sequence bigint NOT NULL,
 assertion_id engine_p2.id NOT NULL, assertion_version engine_p2.id NOT NULL,
 PRIMARY KEY(scope_id,attachment_id,version),
 FOREIGN KEY(scope_id,kind,attachment_id,version,knowledge_sequence) REFERENCES engine_p2.accepted_artifact(scope_id,kind,artifact_id,version,knowledge_sequence),
 FOREIGN KEY(assertion_id,assertion_version) REFERENCES engine_p2.assertion_version
);
CREATE INDEX support_at_cut ON engine_p2.support_attachment(assertion_id,assertion_version,scope_id,knowledge_sequence);
CREATE TABLE engine_p2.support_observation (
 scope_id g2_contract.nonempty NOT NULL, attachment_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 observation_id engine_p2.id NOT NULL REFERENCES engine_p2.native_observation,
 PRIMARY KEY(scope_id,attachment_id,version,observation_id),
 FOREIGN KEY(scope_id,attachment_id,version) REFERENCES engine_p2.support_attachment
);
CREATE TABLE engine_p2.repair_run (
 run_id engine_p2.id PRIMARY KEY,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 state_revision bigint NOT NULL CHECK(state_revision>=0),
 last_transition_revision bigint NOT NULL,
 CHECK(last_transition_revision=state_revision),
 job_id g2_contract.nonempty NOT NULL, root_ledger_id g2_contract.nonempty NOT NULL,
 plan_scope g2_contract.nonempty NOT NULL, plan_kind engine_p2.id NOT NULL CHECK(plan_kind='RepairPlan'),
 plan_id engine_p2.id NOT NULL, plan_version engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 state text NOT NULL CHECK(state IN ('requested','contained','planning','planned','staging','ready','committed','propagating','completed','blocked_authority','blocked_evidence','deferred_budget','stale','failed','cancelled')),
 containment text NOT NULL CHECK(containment IN ('installed','not_required','pending')),
 frontier_ref jsonb, processed_count bigint NOT NULL CHECK(processed_count>=0),
 remaining_count bigint CHECK(remaining_count>=0),
 commit_scope g2_contract.nonempty, commit_sequence bigint,
 commit_group_id engine_p2.id REFERENCES engine_p2.commit_group,
 commit_vector jsonb CHECK(jsonb_typeof(commit_vector)='array'),
 completion_kind text CHECK(completion_kind IN ('semantic_commit','control_only','no_change')),
 completion_receipt_ref jsonb, control_receipt_ref jsonb, barrier_ref jsonb,
 owner_ref engine_p2.id NOT NULL, next_action text,
 UNIQUE(plan_scope,effect_key),
 FOREIGN KEY(job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id),
 FOREIGN KEY(plan_scope,plan_kind,plan_id,plan_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(commit_scope,commit_sequence) REFERENCES g2_contract.commit_point MATCH FULL,
 CHECK(state<>'committed' OR (commit_group_id IS NOT NULL AND commit_vector IS NOT NULL)),
 CHECK(completion_kind IS DISTINCT FROM 'semantic_commit' OR (commit_group_id IS NOT NULL AND commit_vector IS NOT NULL)),
 CHECK(completion_kind IS NULL OR completion_kind='semantic_commit' OR (commit_sequence IS NULL AND commit_group_id IS NULL AND commit_vector IS NULL)),
 CHECK(state<>'completed' OR (completion_kind IS NOT NULL AND completion_receipt_ref IS NOT NULL)),
 CHECK(completion_kind IS DISTINCT FROM 'control_only' OR (control_receipt_ref IS NOT NULL AND barrier_ref IS NOT NULL))
);
CREATE TABLE engine_p2.repair_transition (
 run_id engine_p2.id NOT NULL REFERENCES engine_p2.repair_run DEFERRABLE INITIALLY DEFERRED,
 revision bigint NOT NULL CHECK(revision>=0),
 transition_scope g2_contract.nonempty NOT NULL,
 transition_kind engine_p2.id NOT NULL CHECK(transition_kind='RepairTransition'),
 transition_id engine_p2.id NOT NULL, transition_version engine_p2.id NOT NULL,
 root_ledger_id g2_contract.nonempty NOT NULL,
 operation_kind engine_p2.id NOT NULL CHECK(operation_kind='repair'),
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 from_state text, to_state text NOT NULL,
 fence bigint NOT NULL CHECK(fence>0),
 evidence_refs jsonb NOT NULL CHECK(jsonb_typeof(evidence_refs)='array'),
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY(run_id,revision),
 FOREIGN KEY(transition_scope,transition_kind,transition_id,transition_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(root_ledger_id,operation_kind,effect_key,fingerprint) REFERENCES engine_p2.operation_effect(root_ledger_id,operation_kind,effect_key,fingerprint)
);
ALTER TABLE engine_p2.repair_run ADD FOREIGN KEY(run_id,last_transition_revision)
 REFERENCES engine_p2.repair_transition(run_id,revision) DEFERRABLE INITIALLY DEFERRED;
-- Transition body is exact D202 RepairTransition. Writer verifies prior revision,
-- from/to legality, same plan/job/root/current fence and evidence, appends transition
-- and CAS-updates current RepairRun body/columns together. Initial event has no prior.
CREATE TABLE engine_p2.repair_action (
 run_id engine_p2.id NOT NULL REFERENCES engine_p2.repair_run,
 layer text NOT NULL CHECK(layer IN ('P01','P02','P03','P04','P05','P06','P07','P08','P09','P10','P11','P12')),
 action_id engine_p2.id NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 state text NOT NULL CHECK(state IN ('pending','running','completed','restricted_retained','failed','requires_decision','unavailable','uncontrolled','not_applicable')),
 PRIMARY KEY(run_id,layer,action_id),
 CHECK(body->>'layer'=layer AND body->>'action_id'=action_id AND body->>'state'=state)
);
CREATE TABLE engine_p2.repair_outbox (
 run_id engine_p2.id NOT NULL REFERENCES engine_p2.repair_run,
 outbox_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.outbox,
 PRIMARY KEY(run_id,outbox_id)
);
-- Writer rejects resolution representative outside member set, incompatible type/policy,
-- incomplete before/after partition, failed pair/authority proof, or stale heads. Support
-- attachments require unchanged meaning and current retained observations; they are not
-- mutations of assertion support. Repair completion requires every declared P01..P12
-- action's exact scoped disposition/evidence, and no unresolved required controlled act.

CREATE TABLE engine_p2.generation (
 generation_id engine_p2.id PRIMARY KEY,
 storage_mode text NOT NULL CHECK(storage_mode IN ('relational_rows','canonical_segments')),
 manifest_digest engine_p2.digest NOT NULL,
 query_compiler engine_p2.id NOT NULL,
 semantic_vector_digest engine_p2.digest NOT NULL,
 state text NOT NULL CHECK(state IN ('building','validated','failed','abandoned')),
 validation_receipt_id engine_p2.id,
 created_at timestamptz NOT NULL,
 CHECK(state<>'validated' OR validation_receipt_id IS NOT NULL)
);
CREATE TABLE engine_p2.generation_component (
 generation_id engine_p2.id NOT NULL REFERENCES engine_p2.generation,
 component_id engine_p2.id NOT NULL, required boolean NOT NULL,
 kind text NOT NULL CHECK(kind IN ('canonical_manifest','pg_serving','parquet_analytics','iceberg_table','lineage_index','key_index','text','spatial','vector')),
 schema_uri engine_p2.id NOT NULL, schema_version engine_p2.id NOT NULL,
 digest engine_p2.digest NOT NULL, snapshot_id engine_p2.id NOT NULL,
 safe_locator_ref engine_p2.id NOT NULL, validation_receipt_id engine_p2.id NOT NULL,
 PRIMARY KEY(generation_id,component_id),
 FOREIGN KEY(schema_uri,schema_version) REFERENCES engine_p2.schema_revision
);
CREATE TABLE engine_p2.engine_release (
 release_id engine_p2.id PRIMARY KEY,
 generation_id engine_p2.id NOT NULL REFERENCES engine_p2.generation,
 publication_scope g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 ordinal bigint NOT NULL CHECK(ordinal>0), prior_release_id engine_p2.id REFERENCES engine_p2.engine_release,
 publisher_job_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.job,
 publisher_fence bigint NOT NULL CHECK(publisher_fence>0),
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 published_lower_bound timestamptz NOT NULL, visibility_observed_at timestamptz,
 manifest_scope g2_contract.nonempty NOT NULL,
 manifest_kind engine_p2.id NOT NULL CHECK(manifest_kind='EngineReleaseManifest'),
 manifest_id engine_p2.id NOT NULL, manifest_version engine_p2.id NOT NULL,
 FOREIGN KEY(manifest_scope,manifest_kind,manifest_id,manifest_version) REFERENCES engine_p2.artifact_version,
 projection_manifest_digest engine_p2.digest NOT NULL,
 vector_validation_ref jsonb NOT NULL CHECK(jsonb_typeof(vector_validation_ref)='object'),
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 UNIQUE(publication_scope,ordinal), UNIQUE(publication_scope,effect_key), UNIQUE(release_id,publication_scope),
 CHECK(visibility_observed_at IS NULL OR visibility_observed_at>=published_lower_bound)
);
CREATE TABLE engine_p2.release_scope (
 release_id engine_p2.id NOT NULL REFERENCES engine_p2.engine_release,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 knowledge_sequence bigint NOT NULL CHECK(knowledge_sequence>=0),
 policy_epoch_at_build bigint NOT NULL CHECK(policy_epoch_at_build>=0),
 native_acceptance_vector_digest engine_p2.digest NOT NULL,
 ontology_vector_digest engine_p2.digest NOT NULL, mapping_vector_digest engine_p2.digest NOT NULL,
 resolution_vector_digest engine_p2.digest NOT NULL, coverage_manifest_ref engine_p2.id NOT NULL,
 PRIMARY KEY(release_id,scope_id)
);
-- knowledge_sequence=0 is explicit before-first-commit; >0 must resolve actual commit_point.
CREATE TABLE engine_p2.release_head (
 publication_scope g2_contract.nonempty PRIMARY KEY REFERENCES g2_contract.control_scope,
 release_id engine_p2.id NOT NULL, revision bigint NOT NULL CHECK(revision>0),
 FOREIGN KEY(release_id,publication_scope) REFERENCES engine_p2.engine_release(release_id,publication_scope)
);
CREATE TABLE engine_p2.search_projection (
 generation_id engine_p2.id NOT NULL REFERENCES engine_p2.generation,
 entity_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_anchor,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 language engine_p2.id NOT NULL, configuration_ref engine_p2.id NOT NULL,
 search_vector tsvector NOT NULL, lineage_ref engine_p2.id NOT NULL,
 PRIMARY KEY(generation_id,entity_id,scope_id,language)
);
CREATE INDEX search_gin ON engine_p2.search_projection USING gin(search_vector);

CREATE TABLE engine_p2.query_session (
 query_id engine_p2.id PRIMARY KEY,
 tenant_id g2_contract.nonempty REFERENCES g2_contract.tenant,
 principal_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 purpose engine_p2.id NOT NULL,
 query_version engine_p2.id NOT NULL, compiler_version engine_p2.id NOT NULL,
 ast jsonb NOT NULL CHECK(jsonb_typeof(ast)='object'), ast_digest engine_p2.digest NOT NULL,
 mode text NOT NULL CHECK(mode IN ('currently_asserted','observed','known','as_published','as_delivered','recomputed_history','availability')),
 release_id engine_p2.id REFERENCES engine_p2.engine_release,
 job_id g2_contract.nonempty REFERENCES j1_contract.job,
 policy_vector_digest engine_p2.digest NOT NULL,
 vector_validation_ref jsonb NOT NULL CHECK(jsonb_typeof(vector_validation_ref)='object'),
 result_state text NOT NULL CHECK(result_state IN ('accepted','queued','running','materializing','ready','cancel_requested','cancelled','failed','blocked_policy','expired','reconciliation_hold')),
 idempotency_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 created_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 UNIQUE NULLS NOT DISTINCT(tenant_id,principal_id,idempotency_key),
 CHECK(expires_at>created_at)
);
CREATE TABLE engine_p2.query_scope (
 query_id engine_p2.id NOT NULL REFERENCES engine_p2.query_session,
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 knowledge_sequence bigint NOT NULL CHECK(knowledge_sequence>=0),
 policy_epoch_at_creation bigint NOT NULL CHECK(policy_epoch_at_creation>=0),
 PRIMARY KEY(query_id,scope_id)
);
CREATE TABLE engine_p2.query_result (
 query_id engine_p2.id PRIMARY KEY REFERENCES engine_p2.query_session,
 manifest_object_id engine_p2.id NOT NULL REFERENCES engine_p2.object_representation,
 digest engine_p2.digest NOT NULL, row_count bigint NOT NULL CHECK(row_count>=0),
 byte_length bigint NOT NULL CHECK(byte_length>=0),
 completeness text NOT NULL CHECK(completeness IN ('complete_in_frame','partial','budget_truncated','ambiguous','qualified_empty')),
 coverage_ref engine_p2.id NOT NULL, lineage_ref engine_p2.id NOT NULL,
 ready_at timestamptz NOT NULL
);
CREATE TABLE engine_p2.query_page (
 query_id engine_p2.id NOT NULL REFERENCES engine_p2.query_session,
 ordinal bigint NOT NULL CHECK(ordinal>=0),
 cursor_digest engine_p2.digest NOT NULL UNIQUE,
 result_object_id engine_p2.id NOT NULL REFERENCES engine_p2.object_representation,
 result_digest engine_p2.digest NOT NULL, row_count integer NOT NULL CHECK(row_count BETWEEN 0 AND 500),
 byte_length integer NOT NULL CHECK(byte_length BETWEEN 0 AND 2097152),
 terminal boolean NOT NULL, PRIMARY KEY(query_id,ordinal)
);
CREATE TABLE engine_p2.engine_result (
 result_id engine_p2.id PRIMARY KEY,
 query_id engine_p2.id NOT NULL UNIQUE REFERENCES engine_p2.query_session,
 artifact_scope g2_contract.nonempty NOT NULL,
 artifact_kind engine_p2.id NOT NULL CHECK(artifact_kind='EngineResultManifest'),
 artifact_id engine_p2.id NOT NULL, artifact_version engine_p2.id NOT NULL,
 generated_at timestamptz NOT NULL,
 FOREIGN KEY(artifact_scope,artifact_kind,artifact_id,artifact_version) REFERENCES engine_p2.artifact_version,
 UNIQUE(query_id,result_id)
);
CREATE TABLE engine_p2.engine_result_part (
 result_id engine_p2.id NOT NULL REFERENCES engine_p2.engine_result,
 ordinal bigint NOT NULL CHECK(ordinal>=0),
 object_id engine_p2.id NOT NULL REFERENCES engine_p2.object_representation,
 byte_sha256 engine_p2.digest NOT NULL, byte_length bigint NOT NULL CHECK(byte_length>=0),
 row_count bigint NOT NULL CHECK(row_count>=0), media_type engine_p2.id NOT NULL,
 PRIMARY KEY(result_id,ordinal)
);
ALTER TABLE engine_p2.query_result ADD COLUMN result_id engine_p2.id NOT NULL UNIQUE;
ALTER TABLE engine_p2.query_result ADD FOREIGN KEY(query_id,result_id) REFERENCES engine_p2.engine_result(query_id,result_id);
ALTER TABLE engine_p2.query_page ADD COLUMN result_id engine_p2.id NOT NULL;
ALTER TABLE engine_p2.query_page ADD FOREIGN KEY(query_id,result_id) REFERENCES engine_p2.engine_result(query_id,result_id);
ALTER TABLE engine_p2.query_page ADD FOREIGN KEY(result_id,ordinal) REFERENCES engine_p2.engine_result_part;
CREATE TABLE engine_p2.engine_delivery (
 delivery_id engine_p2.id PRIMARY KEY,
 result_id engine_p2.id NOT NULL REFERENCES engine_p2.engine_result,
 query_id engine_p2.id NOT NULL,
 principal_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.principal,
 tenant_id g2_contract.nonempty REFERENCES g2_contract.tenant,
 artifact_scope g2_contract.nonempty NOT NULL,
 artifact_kind engine_p2.id NOT NULL CHECK(artifact_kind='D201.EngineDeliveryRecord'),
 artifact_id engine_p2.id NOT NULL, artifact_version engine_p2.id NOT NULL,
 transport_attempt_id engine_p2.id NOT NULL UNIQUE,
 prepared_at timestamptz NOT NULL,
 replay_of engine_p2.id REFERENCES engine_p2.engine_delivery,
 FOREIGN KEY(query_id,result_id) REFERENCES engine_p2.engine_result(query_id,result_id),
 FOREIGN KEY(artifact_scope,artifact_kind,artifact_id,artifact_version) REFERENCES engine_p2.artifact_version,
 UNIQUE(delivery_id,result_id)
);
CREATE TABLE engine_p2.engine_delivery_part (
 delivery_id engine_p2.id NOT NULL, result_id engine_p2.id NOT NULL,
 selection_ordinal bigint NOT NULL CHECK(selection_ordinal>=0), part_ordinal bigint NOT NULL,
 PRIMARY KEY(delivery_id,selection_ordinal), UNIQUE(delivery_id,part_ordinal),
 FOREIGN KEY(delivery_id,result_id) REFERENCES engine_p2.engine_delivery(delivery_id,result_id),
 FOREIGN KEY(result_id,part_ordinal) REFERENCES engine_p2.engine_result_part(result_id,ordinal)
);
CREATE TABLE engine_p2.engine_delivery_receipt (
 receipt_id engine_p2.id PRIMARY KEY,
 delivery_id engine_p2.id NOT NULL REFERENCES engine_p2.engine_delivery,
 artifact_scope g2_contract.nonempty NOT NULL,
 artifact_kind engine_p2.id NOT NULL CHECK(artifact_kind='EngineDeliveryReceipt'),
 artifact_id engine_p2.id NOT NULL, artifact_version engine_p2.id NOT NULL,
 event text NOT NULL CHECK(event IN ('available','response_started','response_completed','download_observed','acknowledged','human_received','failed','cancelled','outcome_unknown')),
 recorded_at timestamptz NOT NULL, occurred_at timestamptz,
 clock_unknown_reason text, bytes_observed bigint CHECK(bytes_observed>=0),
 FOREIGN KEY(artifact_scope,artifact_kind,artifact_id,artifact_version) REFERENCES engine_p2.artifact_version,
 CHECK((occurred_at IS NULL)=(clock_unknown_reason IS NOT NULL)),
 CHECK(occurred_at IS NULL OR recorded_at>=occurred_at)
);
CREATE INDEX delivery_receipts ON engine_p2.engine_delivery_receipt(delivery_id,recorded_at,receipt_id);
-- Result/part/receipt body-column equality, actor/tenant/purpose, selected byte membership,
-- truthful transport evidence and current retention/read authority are trusted-owner guards.
-- ready_at/generated_at never imply response completion or client/human acknowledgement.
CREATE TABLE engine_p2.maintenance_operation (
 operation_id engine_p2.id PRIMARY KEY, job_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.job,
 kind text NOT NULL CHECK(kind IN ('compact','verify','purge','migration','restore','index_rebuild','compatibility')),
 expected_generation engine_p2.id REFERENCES engine_p2.generation,
 result_generation engine_p2.id REFERENCES engine_p2.generation,
 plan_digest engine_p2.digest NOT NULL, outcome_ref engine_p2.id,
 state text NOT NULL CHECK(state IN ('planned','approved','running','validated','completed','failed','cancelled','blocked','unknown')),
 CHECK(state<>'completed' OR outcome_ref IS NOT NULL)
);

-- Critical relational checks not safely expressible as isolated CHECK constraints.
CREATE FUNCTION engine_p2.check_assertion_semantics() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p engine_p2.predicate_revision%ROWTYPE; e engine_p2.temporal_extent%ROWTYPE;
BEGIN
 SELECT * INTO STRICT p FROM engine_p2.predicate_revision WHERE predicate_id=NEW.predicate_id AND version=NEW.predicate_version;
 IF NEW.temporal_role<>p.allowed_temporal_role THEN RAISE EXCEPTION 'temporal role mismatch'; END IF;
 IF NEW.unit_id IS NOT NULL AND p.unit_dimension IS NOT NULL AND NOT EXISTS(SELECT 1 FROM engine_p2.unit_definition WHERE unit_id=NEW.unit_id AND dimension=p.unit_dimension) THEN RAISE EXCEPTION 'unit dimension mismatch'; END IF;
 IF NEW.projection_status='lossless' AND NEW.value_state='present' AND p.unit_rule='explicit_unit' AND NEW.unit_id IS NULL THEN RAISE EXCEPTION 'unit required'; END IF;
 IF NEW.projection_status='lossless' AND NEW.value_state='present' AND p.unit_rule='explicit_currency' AND NEW.currency_code IS NULL THEN RAISE EXCEPTION 'currency required'; END IF;
 IF NEW.projection_status='lossless' AND NEW.value_state='present' AND p.unit_rule='source_quantity_scope' AND NEW.quantity_scope IS NULL THEN RAISE EXCEPTION 'quantity scope required'; END IF;
 IF p.relation_semantics='identity' AND (NEW.source_record_id IS NOT NULL OR NEW.subject_type IS DISTINCT FROM NEW.object_type) THEN RAISE EXCEPTION 'cross-type identity'; END IF;
 IF NEW.valid_extent_id IS NOT NULL THEN
  SELECT * INTO STRICT e FROM engine_p2.temporal_extent WHERE extent_id=NEW.valid_extent_id;
  IF e.shape='point' AND (e.lower_date IS DISTINCT FROM e.upper_date OR e.lower_local IS DISTINCT FROM e.upper_local OR e.lower_instant IS DISTINCT FROM e.upper_instant) THEN RAISE EXCEPTION 'invalid temporal point'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER assertion_semantics BEFORE INSERT OR UPDATE ON engine_p2.assertion_index FOR EACH ROW EXECUTE FUNCTION engine_p2.check_assertion_semantics();
CREATE FUNCTION engine_p2.check_release_scope() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.knowledge_sequence>0 AND NOT EXISTS(SELECT 1 FROM g2_contract.commit_point WHERE scope_id=NEW.scope_id AND sequence=NEW.knowledge_sequence) THEN RAISE EXCEPTION 'unknown knowledge sequence'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER release_known BEFORE INSERT OR UPDATE ON engine_p2.release_scope FOR EACH ROW EXECUTE FUNCTION engine_p2.check_release_scope();
CREATE TRIGGER query_known BEFORE INSERT OR UPDATE ON engine_p2.query_scope FOR EACH ROW EXECUTE FUNCTION engine_p2.check_release_scope();

REVOKE ALL ON SCHEMA engine_p2 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA engine_p2 FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA engine_p2 FROM PUBLIC;
-- Runtime role installation: gateway only typed read/command functions, no base-table DML;
-- validated writer INSERT canonical/version/closure, guarded head commands only;
-- scheduler only existing G4/J1 lifecycle; publisher only generation/release commands;
-- retention custodian alone explicit lawful erasure command, independently current-gated;
-- analytics read-only registered generation projections and no credentials to control tables.
-- Immutable-row UPDATE/DELETE denied to normal roles; lawful erasure uses separately audited
-- custody functions. Never grant broad table owner/superuser to application processes.
-- Actual role/function/RLS and race proof are owed at Foundation/Integration gates.
