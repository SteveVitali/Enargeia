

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
