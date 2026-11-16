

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
