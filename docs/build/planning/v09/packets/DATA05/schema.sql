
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
