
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
