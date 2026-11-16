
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
