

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
