-- ADDITIVE DESIGN ARTIFACT, NOT EXECUTED. Compose AFTER corrected activation.sql,
-- J1 and retained platform evaluation overlay. No runtime grants are supplied.
CREATE SCHEMA evaluation_extension;
CREATE TABLE evaluation_extension.catalog (
 record_type text PRIMARY KEY CHECK(record_type IN ('Evaluation.ProductThresholdBinding','Evaluation.ArmTimingRecord','Evaluation.ProfileBuildPlan','Evaluation.ProfileBuildRecord','Evaluation.ReadoutPolicyContext')),
 schema_uri text NOT NULL UNIQUE, schema_digest g2_contract.sha256 NOT NULL,
 UNIQUE(record_type,schema_uri,schema_digest)
);
CREATE FUNCTION evaluation_extension.install_catalog(artifact_digest g2_contract.sha256)
RETURNS void LANGUAGE plpgsql AS $$ DECLARE n text; BEGIN
 FOREACH n IN ARRAY ARRAY['ProductThresholdBinding','ArmTimingRecord','ProfileBuildPlan','ProfileBuildRecord','ReadoutPolicyContext'] LOOP
  INSERT INTO evaluation_extension.catalog VALUES('Evaluation.'||n,'urn:enargeia:evaluation-extension:0.1#/$defs/'||n,artifact_digest);
  INSERT INTO j1_contract.schema_catalog VALUES('Evaluation.'||n,'urn:enargeia:evaluation-extension:0.1#/$defs/'||n,artifact_digest);
 END LOOP;
END $$;
ALTER TABLE j1_contract.document ADD UNIQUE(document_id,record_type,body_sha256);
CREATE TABLE evaluation_extension.document (
 document_id text PRIMARY KEY, record_type text NOT NULL, body_sha256 g2_contract.sha256 NOT NULL,
 schema_uri text NOT NULL, schema_digest g2_contract.sha256 NOT NULL,
 FOREIGN KEY(document_id,record_type,body_sha256) REFERENCES j1_contract.document(document_id,record_type,body_sha256),
 FOREIGN KEY(record_type,schema_uri,schema_digest) REFERENCES evaluation_extension.catalog
);
CREATE FUNCTION evaluation_extension.document_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE; c j1_contract.schema_catalog%ROWTYPE;
BEGIN
 SELECT * INTO STRICT d FROM j1_contract.document WHERE document_id=NEW.document_id;
 SELECT * INTO STRICT c FROM j1_contract.schema_catalog WHERE record_type=NEW.record_type;
 IF d.schema_uri IS DISTINCT FROM NEW.schema_uri OR c.schema_uri IS DISTINCT FROM NEW.schema_uri
 OR c.schema_artifact_digest IS DISTINCT FROM NEW.schema_digest THEN RAISE EXCEPTION 'extension catalog mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER extension_document_guard BEFORE INSERT ON evaluation_extension.document FOR EACH ROW EXECUTE FUNCTION evaluation_extension.document_guard();
-- Artifact rows pin admitted local artifacts/methods; they carry no permission or
-- executable evaluator. The typed writer resolves exact local schema/byte authority.
CREATE TABLE evaluation_extension.artifact (
 artifact_id text NOT NULL, version text NOT NULL, digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(artifact_id,version), UNIQUE(artifact_id,version,digest)
);
CREATE TABLE evaluation_extension.product_threshold (
 binding_id text PRIMARY KEY REFERENCES evaluation_extension.document,
 product_type text NOT NULL DEFAULT 'Product.ProductPolicy' CHECK(product_type='Product.ProductPolicy'),
 policy_id text NOT NULL, policy_version bigint NOT NULL, policy_digest g2_contract.sha256 NOT NULL,
 threshold_id text NOT NULL UNIQUE REFERENCES j1_contract.document,
 product_adoption_id text NOT NULL REFERENCES j1_contract.document,
 threshold_adoption_id text NOT NULL REFERENCES j1_contract.document,
 charter_id text NOT NULL, frame_id text NOT NULL,
 method_id text NOT NULL, method_version text NOT NULL, method_digest g2_contract.sha256 NOT NULL,
 limits_digest g2_contract.sha256 NOT NULL, canonical_preimage bytea NOT NULL CHECK(octet_length(canonical_preimage)<=1048576),
 FOREIGN KEY(product_type,policy_id,policy_version,policy_digest) REFERENCES activation_contract.policy_document(record_type,policy_id,version,digest),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id),
 FOREIGN KEY(method_id,method_version,method_digest) REFERENCES evaluation_extension.artifact(artifact_id,version,digest),
 UNIQUE(binding_id,charter_id,frame_id,threshold_id),
 CHECK(encode(sha256(canonical_preimage),'hex')=limits_digest)
);
-- Exact pinned document/profile/child references are immutable projections of the
-- closed body, never a substitute for whole-body schema and reference-set validation.
CREATE TABLE evaluation_extension.document_pin (
 owner_id text NOT NULL REFERENCES evaluation_extension.document, field_path text[] NOT NULL,
 target_id text NOT NULL,target_type text NOT NULL,target_digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(owner_id,field_path),
 FOREIGN KEY(target_id,target_type,target_digest) REFERENCES j1_contract.document(document_id,record_type,body_sha256)
);
CREATE FUNCTION evaluation_extension.pin_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r jsonb;
BEGIN
 SELECT body#>NEW.field_path INTO r FROM j1_contract.document WHERE document_id=NEW.owner_id;
 IF ROW(r->>'document_id',r->>'record_type',r->>'body_sha256') IS DISTINCT FROM ROW(NEW.target_id,NEW.target_type,NEW.target_digest::text)
 THEN RAISE EXCEPTION 'exact document pin mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER pin_guard BEFORE INSERT ON evaluation_extension.document_pin FOR EACH ROW EXECUTE FUNCTION evaluation_extension.pin_guard();
CREATE TABLE evaluation_extension.profile_pin (
 binding_id text NOT NULL REFERENCES evaluation_extension.product_threshold,
 profile_id text NOT NULL, version text NOT NULL, digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(binding_id,profile_id,version),
 FOREIGN KEY(profile_id,version,digest) REFERENCES activation_contract.production_profile(profile_id,version,digest)
);
CREATE FUNCTION evaluation_extension.assert_binding(target text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE x evaluation_extension.product_threshold%ROWTYPE; b jsonb; p jsonb; t jsonb; ca jsonb; fa jsonb; pa jsonb; ta jsonb; r jsonb; k text; typ text; path text[]; got jsonb;
BEGIN
 SELECT * INTO STRICT x FROM evaluation_extension.product_threshold WHERE binding_id=target FOR KEY SHARE;
 SELECT d.body INTO STRICT b FROM j1_contract.document d JOIN evaluation_extension.document e USING(document_id) WHERE d.document_id=target AND e.record_type='Evaluation.ProductThresholdBinding';
 IF convert_from(x.canonical_preimage,'UTF8')::jsonb IS DISTINCT FROM b->'preimage' OR b->>'limits_digest' IS DISTINCT FROM x.limits_digest::text THEN RAISE EXCEPTION 'preimage mismatch'; END IF;
 b:=b->'preimage';
 SELECT d.body INTO STRICT p FROM activation_contract.policy_document q JOIN activation_contract.document d ON d.document_id=q.document_id WHERE q.record_type=x.product_type AND q.policy_id=x.policy_id AND q.version=x.policy_version AND q.digest=x.policy_digest;
 IF b->'product_policy_ref' IS DISTINCT FROM jsonb_build_object('id',x.policy_id,'version',x.policy_version,'sha256',x.policy_digest)
 OR b->'buyer_job' IS DISTINCT FROM p->'buyer_job' OR b->'production_profile_refs' IS DISTINCT FROM p->'production_profile_refs'
 OR b->'frame_scope_ref' IS DISTINCT FROM p#>'{quality,frame_scope_ref}'
 OR b->'method_ref' IS DISTINCT FROM p#>'{quality,method_ref}'
 OR b->'method_ref' IS DISTINCT FROM jsonb_build_object('id',x.method_id,'version',x.method_version,'digest',x.method_digest)
 THEN RAISE EXCEPTION 'product job/profile/frame/method binding mismatch'; END IF;
 FOREACH k IN ARRAY ARRAY['loss_policy_ref','yield_policy_ref','work_budget_ref','uncertainty_policy_ref'] LOOP
  path:=CASE WHEN k IN ('loss_policy_ref','yield_policy_ref') THEN ARRAY['quality',k] ELSE ARRAY[k] END;
  IF b->k IS DISTINCT FROM p#>path THEN RAISE EXCEPTION 'policy child mismatch'; END IF;
 END LOOP;
 PERFORM activation_contract.assert_policy_closure(x.policy_id,x.policy_version::text);
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',profile_id,'version',version,'digest',digest) ORDER BY profile_id COLLATE "C",version COLLATE "C"),'[]'::jsonb) INTO got FROM evaluation_extension.profile_pin WHERE binding_id=target;
 -- Profile vectors must be sorted by (id,version), no duplicate logical identity.
 IF got IS DISTINCT FROM b->'production_profile_refs' THEN RAISE EXCEPTION 'profile projection set mismatch'; END IF;
 SELECT body INTO STRICT t FROM j1_contract.document WHERE document_id=x.threshold_id AND record_type='J1.ThresholdPolicy';
 SELECT body INTO STRICT ca FROM j1_contract.document WHERE document_id=x.charter_id AND record_type='J1.EvaluationCharter';
 SELECT body INTO STRICT fa FROM j1_contract.document WHERE document_id=x.frame_id AND record_type='J1.EvaluationFrame';
 SELECT body INTO STRICT pa FROM j1_contract.document WHERE document_id=x.product_adoption_id AND record_type='J1.AdoptionDecision';
 SELECT body INTO STRICT ta FROM j1_contract.document WHERE document_id=x.threshold_adoption_id AND record_type='J1.AdoptionDecision';
 IF ROW(t->>'policy_id',t->>'revision',t->>'owner_id',t->>'scope_ref',t->>'method_ref',t->>'limits_digest',t->>'adoption_ref',t->>'expires_at')
 IS DISTINCT FROM ROW(b->>'threshold_policy_id',b->>'threshold_revision',b->>'threshold_owner_id',b->>'scope_ref',x.method_id,x.limits_digest::text,x.threshold_adoption_id,b->>'threshold_expires_at')
 OR x.threshold_id IS DISTINCT FROM b->>'threshold_policy_id'
 OR ca->>'scope_ref' IS DISTINCT FROM b->>'scope_ref' OR ca->>'threshold_ref' IS DISTINCT FROM x.threshold_id
 OR fa->>'charter_id' IS DISTINCT FROM x.charter_id OR b#>>'{frame_scope_ref,id}' IS DISTINCT FROM x.frame_id
 OR b#>>'{frame_scope_ref,version}' IS DISTINCT FROM ca->>'frame_version'
 OR b#>>'{frame_scope_ref,digest}' IS DISTINCT FROM (SELECT body_sha256::text FROM j1_contract.document WHERE document_id=x.frame_id)
 OR pa->>'decision' IS DISTINCT FROM 'adopt' OR pa->>'artifact_digest' IS DISTINCT FROM x.policy_digest::text
 OR pa->>'scope_ref' IS DISTINCT FROM b->>'scope_ref'
 OR ta->>'decision' IS DISTINCT FROM 'adopt' OR ta->>'artifact_digest' IS DISTINCT FROM x.limits_digest::text
 OR ta->>'scope_ref' IS DISTINCT FROM b->>'scope_ref' OR ta->>'owner_id' IS DISTINCT FROM t->>'owner_id'
 THEN RAISE EXCEPTION 'threshold/adoption/charter/frame mismatch'; END IF;
 -- Require every binding DocumentRef, including its exact body digest, projected.
 FOREACH k IN ARRAY ARRAY['charter_ref','frame_ref','product_adoption_ref'] LOOP
  r:=b->k;
  IF NOT EXISTS(SELECT 1 FROM evaluation_extension.document_pin WHERE owner_id=target AND field_path=ARRAY['preimage',k] AND target_id=r->>'document_id' AND target_type=r->>'record_type' AND target_digest=r->>'body_sha256') THEN RAISE EXCEPTION 'missing preimage document pin'; END IF;
 END LOOP;
 IF b#>>'{charter_ref,document_id}' IS DISTINCT FROM x.charter_id OR b#>>'{frame_ref,document_id}' IS DISTINCT FROM x.frame_id OR b#>>'{product_adoption_ref,document_id}' IS DISTINCT FROM x.product_adoption_id THEN RAISE EXCEPTION 'projection identity mismatch'; END IF;
 FOREACH k IN ARRAY ARRAY['threshold_ref','threshold_adoption_ref'] LOOP
  IF NOT EXISTS(SELECT 1 FROM evaluation_extension.document_pin WHERE owner_id=target AND field_path=ARRAY[k] AND target_id=CASE k WHEN 'threshold_ref' THEN x.threshold_id ELSE x.threshold_adoption_id END) THEN RAISE EXCEPTION 'missing threshold document pin'; END IF;
 END LOOP;
END $$;
CREATE FUNCTION evaluation_extension.binding_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN PERFORM evaluation_extension.assert_binding(NEW.binding_id); RETURN NULL; END $$;
CREATE CONSTRAINT TRIGGER binding_guard AFTER INSERT ON evaluation_extension.product_threshold DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.binding_guard();
CREATE TABLE evaluation_extension.readout_policy (
 readout_id text PRIMARY KEY REFERENCES platform_contract.evaluation_readout_binding,
 context_id text NOT NULL UNIQUE REFERENCES evaluation_extension.document,
 context text NOT NULL CHECK(context IN ('noncommercial_threshold','product_policy')),
 binding_id text, charter_id text NOT NULL,frame_id text NOT NULL,threshold_id text NOT NULL,
 CHECK((context='product_policy')=(binding_id IS NOT NULL)),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id),
 FOREIGN KEY(threshold_id) REFERENCES j1_contract.document,
 FOREIGN KEY(binding_id,charter_id,frame_id,threshold_id) REFERENCES evaluation_extension.product_threshold(binding_id,charter_id,frame_id,threshold_id)
);
CREATE FUNCTION evaluation_extension.assert_readout(target text,expected_binding text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE rr j1_contract.evaluation_readout%ROWTYPE; x evaluation_extension.product_threshold%ROWTYPE; b jsonb; rb text; t jsonb; cx evaluation_extension.readout_policy%ROWTYPE; cb jsonb;
BEGIN
 SELECT * INTO STRICT rr FROM j1_contract.evaluation_readout WHERE readout_id=target FOR KEY SHARE;
 SELECT * INTO cx FROM evaluation_extension.readout_policy WHERE readout_id=target AND charter_id=rr.charter_id AND frame_id=rr.frame_id AND threshold_id=rr.policy_id;
 rb:=cx.binding_id;
 IF rr.policy_id IS NULL THEN
  IF expected_binding IS NOT NULL OR EXISTS(SELECT 1 FROM evaluation_extension.readout_policy WHERE readout_id=target) THEN RAISE EXCEPTION 'descriptive branch has product threshold'; END IF;
  RETURN; -- retained overlay enforces platform-only null and no QUALITY/LAUNCH/SCALE allow
 END IF;
 IF cx.readout_id IS NULL THEN RAISE EXCEPTION 'explicit threshold context missing'; END IF;
 SELECT body INTO STRICT cb FROM j1_contract.document WHERE document_id=cx.context_id AND record_type='Evaluation.ReadoutPolicyContext';
 IF ROW(cb->>'context_id',cb->>'readout_id',cb->>'context',cb->>'binding_id') IS DISTINCT FROM ROW(cx.context_id,target,cx.context,cx.binding_id) THEN RAISE EXCEPTION 'readout context projection mismatch'; END IF;
 IF cb->>'scope_ref' IS DISTINCT FROM (SELECT body->>'scope_ref' FROM j1_contract.document WHERE document_id=rr.charter_id) THEN RAISE EXCEPTION 'context scope mismatch'; END IF;
 IF cx.context='noncommercial_threshold' THEN
  IF expected_binding IS NOT NULL THEN RAISE EXCEPTION 'noncommercial result cannot satisfy product policy'; END IF;
  RETURN; -- original J1 threshold/adoption/current-scope guards remain mandatory
 END IF;
 IF rb IS NULL OR rb IS DISTINCT FROM expected_binding THEN RAISE EXCEPTION 'readout product-policy binding missing/stale'; END IF;
 PERFORM evaluation_extension.assert_binding(rb);
 SELECT * INTO STRICT x FROM evaluation_extension.product_threshold WHERE binding_id=rb;
 SELECT body INTO STRICT b FROM j1_contract.document WHERE document_id=target;
 IF b->>'method_ref' IS DISTINCT FROM x.method_id OR b->>'policy_ref' IS DISTINCT FROM x.threshold_id THEN RAISE EXCEPTION 'readout method/threshold mismatch'; END IF;
 -- Fresh adoption/expiry is necessary, never sufficient for current authority.
 IF EXISTS(SELECT 1 FROM j1_contract.document WHERE document_id IN(x.threshold_id,x.product_adoption_id,x.threshold_adoption_id) AND (body->>'expires_at')::timestamptz<=clock_timestamp()) THEN RAISE EXCEPTION 'expired threshold/adoption'; END IF;
END $$;
CREATE FUNCTION evaluation_extension.readout_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target text:=NEW.readout_id; b text;
BEGIN
 IF EXISTS(SELECT 1 FROM platform_contract.evaluation_readout_binding WHERE readout_id=target) THEN
  SELECT binding_id INTO b FROM evaluation_extension.readout_policy WHERE readout_id=target;
  PERFORM evaluation_extension.assert_readout(target,b);
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER product_readout_guard AFTER INSERT OR UPDATE ON j1_contract.evaluation_readout DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.readout_guard();
CREATE CONSTRAINT TRIGGER product_readout_link_guard AFTER INSERT ON evaluation_extension.readout_policy DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.readout_guard();
CREATE CONSTRAINT TRIGGER product_platform_binding_guard AFTER INSERT ON platform_contract.evaluation_readout_binding DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.readout_guard();
CREATE CONSTRAINT TRIGGER product_reliance_guard AFTER INSERT OR UPDATE ON j1_contract.reliance_decision DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.readout_guard();
CREATE TABLE evaluation_extension.profile_build_plan (
 build_id text PRIMARY KEY REFERENCES evaluation_extension.document,
 source_id text NOT NULL, platform_family_id text NOT NULL, semantic_domain_id text NOT NULL,
 assigned_at timestamptz NOT NULL
);
CREATE TABLE evaluation_extension.sequence_assignment (
 build_id text NOT NULL REFERENCES evaluation_extension.profile_build_plan,
 axis text NOT NULL CHECK(axis IN ('source','platform','domain')),
 sequence_id text NOT NULL, ordinal bigint NOT NULL CHECK(ordinal>0),
 PRIMARY KEY(build_id,axis), UNIQUE(axis,sequence_id,ordinal)
);
CREATE FUNCTION evaluation_extension.sequence_key(axis text,scope text,plan_id text,plan_version text,plan_digest text)
RETURNS text LANGUAGE plpgsql IMMUTABLE STRICT AS $$
DECLARE s text:='PBS-1'||chr(10); v text;
BEGIN
 FOREACH v IN ARRAY ARRAY[axis,scope,plan_id,plan_version,plan_digest] LOOP
  s:=s||octet_length(convert_to(v,'UTF8'))::text||':'||v||',';
 END LOOP;
 RETURN encode(sha256(convert_to(s,'UTF8')),'hex');
END $$;
CREATE TABLE evaluation_extension.profile_build_record (
 record_id text PRIMARY KEY REFERENCES evaluation_extension.document,
 build_id text NOT NULL REFERENCES evaluation_extension.profile_build_plan,
 revision bigint NOT NULL CHECK(revision>0), prior_record_id text REFERENCES evaluation_extension.profile_build_record,
 status text NOT NULL CHECK(status IN ('in_progress','succeeded','failed','withdrawn','inconclusive')),
 frozen_at timestamptz NOT NULL, UNIQUE(build_id,revision), UNIQUE(prior_record_id),
 CHECK((revision=1)=(prior_record_id IS NULL))
);
CREATE TABLE evaluation_extension.build_artifact (
 record_id text NOT NULL REFERENCES evaluation_extension.profile_build_record,
 role text NOT NULL CHECK(role IN ('new','reused')),artifact_id text NOT NULL,version text NOT NULL,digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(record_id,artifact_id,version),
 FOREIGN KEY(artifact_id,version,digest) REFERENCES evaluation_extension.artifact
);
CREATE TABLE evaluation_extension.accounting_member (
 record_id text NOT NULL REFERENCES evaluation_extension.profile_build_record,
 kind text NOT NULL CHECK(kind IN ('work','cash')), document_id text NOT NULL,
 record_type text NOT NULL, document_digest g2_contract.sha256 NOT NULL,
 allocation_view_id text NOT NULL, allocation_scope_id text NOT NULL,
 PRIMARY KEY(record_id,kind,document_id,allocation_view_id,allocation_scope_id),
 FOREIGN KEY(document_id,record_type,document_digest) REFERENCES j1_contract.document(document_id,record_type,body_sha256),
 CHECK(record_type=CASE kind WHEN 'work' THEN 'J1.WorkEntry' ELSE 'J1.CashEntry' END)
);
CREATE FUNCTION evaluation_extension.accounting_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE b jsonb; total numeric;
BEGIN
 SELECT body INTO STRICT b FROM j1_contract.document WHERE document_id=NEW.document_id;
 IF NEW.kind='work' AND NOT EXISTS(SELECT 1 FROM j1_contract.work_activity WHERE evidence_id=NEW.document_id) THEN RAISE EXCEPTION 'missing existing work authority'; END IF;
 IF NEW.kind='cash' AND NOT EXISTS(SELECT 1 FROM j1_contract.cash_entry WHERE entry_id=NEW.document_id) THEN RAISE EXCEPTION 'missing existing cash authority'; END IF;
 IF (SELECT count(*) FROM jsonb_array_elements(b->'allocation') a WHERE a->>'view'=NEW.allocation_view_id AND a->>'target'=NEW.allocation_scope_id)<>1 THEN RAISE EXCEPTION 'exact allocation scope absent/duplicate'; END IF;
 SELECT sum((a->>'weight')::numeric) INTO total FROM jsonb_array_elements(b->'allocation') a WHERE a->>'view'=NEW.allocation_view_id;
 IF total IS DISTINCT FROM 1::numeric THEN RAISE EXCEPTION 'allocation view does not conserve whole work/cash'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER accounting_guard BEFORE INSERT ON evaluation_extension.accounting_member FOR EACH ROW EXECUTE FUNCTION evaluation_extension.accounting_guard();
CREATE TABLE evaluation_extension.arm_timing (
 timing_id text PRIMARY KEY REFERENCES evaluation_extension.document,
 charter_id text NOT NULL,frame_id text NOT NULL,unit_id text NOT NULL,
 arm_id text NOT NULL,job_id text NOT NULL,buyer_purchasing_unit_id text NOT NULL,output_version_id text NOT NULL,
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES platform_contract.evaluation_unit,
 UNIQUE(charter_id,frame_id,unit_id,arm_id,job_id,buyer_purchasing_unit_id,output_version_id)
);
-- All four document types: typed writer performs closed-schema, exact body/row,
-- complete reference-set and semantic checks in evaluation-extension.md atomically.
-- Build/timing freeze guards below bind every immutable identity at commit.
CREATE FUNCTION evaluation_extension.build_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE b jsonb; p evaluation_extension.profile_build_plan%ROWTYPE; k text; a record; expected jsonb; got jsonb; prev evaluation_extension.profile_build_record%ROWTYPE;
BEGIN
 IF TG_TABLE_NAME='profile_build_plan' THEN
  SELECT body INTO STRICT b FROM j1_contract.document WHERE document_id=NEW.build_id AND record_type='Evaluation.ProfileBuildPlan';
  IF ROW(b->>'build_id',b->>'source_id',b->>'platform_family_id',b->>'semantic_domain_id',(b->>'assigned_at')::timestamptz) IS DISTINCT FROM ROW(NEW.build_id,NEW.source_id,NEW.platform_family_id,NEW.semantic_domain_id,NEW.assigned_at) THEN RAISE EXCEPTION 'build plan identity mismatch'; END IF;
  IF (SELECT count(*) FROM evaluation_extension.sequence_assignment WHERE build_id=NEW.build_id)<>3 THEN RAISE EXCEPTION 'three independent ordinals required'; END IF;
  FOR a IN SELECT * FROM evaluation_extension.sequence_assignment WHERE build_id=NEW.build_id LOOP
   IF a.sequence_id IS DISTINCT FROM evaluation_extension.sequence_key(a.axis,CASE a.axis WHEN 'source' THEN 'all_sources' WHEN 'platform' THEN NEW.platform_family_id ELSE NEW.semantic_domain_id END,b#>>'{comparison_plan_ref,id}',b#>>'{comparison_plan_ref,version}',b#>>'{comparison_plan_ref,digest}') THEN RAISE EXCEPTION 'arbitrary sequence identity'; END IF;
   IF b->(a.axis||'_order') IS DISTINCT FROM jsonb_build_object('sequence_id',a.sequence_id,'ordinal',a.ordinal) THEN RAISE EXCEPTION 'sequence projection mismatch'; END IF;
  END LOOP;
 ELSE
  SELECT body INTO STRICT b FROM j1_contract.document WHERE document_id=NEW.record_id AND record_type='Evaluation.ProfileBuildRecord';
  SELECT * INTO STRICT p FROM evaluation_extension.profile_build_plan WHERE build_id=NEW.build_id;
  IF ROW(b->>'record_id',b->>'build_id',(b->>'revision')::bigint,b->>'prior_record_id',b->>'status',(b->>'frozen_at')::timestamptz) IS DISTINCT FROM ROW(NEW.record_id,NEW.build_id,NEW.revision,NEW.prior_record_id,NEW.status,NEW.frozen_at) OR NEW.frozen_at<p.assigned_at THEN RAISE EXCEPTION 'build record identity/order mismatch'; END IF;
  IF NEW.prior_record_id IS NOT NULL THEN
   SELECT * INTO STRICT prev FROM evaluation_extension.profile_build_record WHERE record_id=NEW.prior_record_id;
   IF prev.build_id<>NEW.build_id OR prev.revision+1<>NEW.revision OR prev.frozen_at>NEW.frozen_at THEN RAISE EXCEPTION 'build correction lineage mismatch'; END IF;
  END IF;
  FOREACH k IN ARRAY ARRAY['work','cash'] LOOP
   SELECT coalesce(jsonb_agg(jsonb_build_object('ref',jsonb_build_object('document_id',document_id,'record_type',record_type,'body_sha256',document_digest),'allocation_view_id',allocation_view_id,'allocation_scope_id',allocation_scope_id) ORDER BY document_id COLLATE "C",allocation_view_id COLLATE "C",allocation_scope_id COLLATE "C"),'[]'::jsonb) INTO got FROM evaluation_extension.accounting_member WHERE record_id=NEW.record_id AND kind=k;
   IF got IS DISTINCT FROM b->(k||'_members') THEN RAISE EXCEPTION 'accounting membership set mismatch'; END IF;
  END LOOP;
  FOREACH k IN ARRAY ARRAY['new','reused'] LOOP
   SELECT coalesce(jsonb_agg(jsonb_build_object('id',artifact_id,'version',version,'digest',digest) ORDER BY artifact_id COLLATE "C",version COLLATE "C"),'[]'::jsonb) INTO got FROM evaluation_extension.build_artifact WHERE record_id=NEW.record_id AND role=k;
   IF got IS DISTINCT FROM b->(k||'_artifact_refs') THEN RAISE EXCEPTION 'artifact set mismatch'; END IF;
  END LOOP;
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER build_plan_guard AFTER INSERT ON evaluation_extension.profile_build_plan DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.build_guard();
CREATE CONSTRAINT TRIGGER build_record_guard AFTER INSERT ON evaluation_extension.profile_build_record DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evaluation_extension.build_guard();
-- Frozen rows and their projections are INSERT only. Disposal is a separate F6
-- controlled operation after reliance containment, never an ordinary writer DELETE.
DO $$ DECLARE n text; BEGIN
 FOREACH n IN ARRAY ARRAY['catalog','document','artifact','product_threshold','document_pin','profile_pin','readout_policy','profile_build_plan','sequence_assignment','profile_build_record','build_artifact','accounting_member','arm_timing'] LOOP
  EXECUTE format('CREATE TRIGGER immutable_evaluation_extension BEFORE UPDATE OR DELETE ON evaluation_extension.%I FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update()',n);
 END LOOP;
END $$;
REVOKE ALL ON SCHEMA evaluation_extension FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA evaluation_extension FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA evaluation_extension FROM PUBLIC;
