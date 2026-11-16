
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
