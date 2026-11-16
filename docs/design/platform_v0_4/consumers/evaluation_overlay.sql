-- DESIGN ONLY; apply after exact J1 SQL and platform_overlay.sql. Never executed here.
-- Existing legacy evaluation rows, FK domains, checks and documents remain unchanged.
CREATE TABLE platform_contract.evaluation_document_type (
 record_type g2_contract.nonempty PRIMARY KEY,
 schema_uri g2_contract.nonempty NOT NULL,
 schema_sha256 g2_contract.sha256 NOT NULL,
 UNIQUE(record_type,schema_uri,schema_sha256),
 CHECK(record_type IN ('Platform.Task','Platform.Snapshot','Platform.EvaluationUnit','Platform.EvaluationLabel','Platform.Followup','Platform.LabelManifest','Platform.ReadoutBinding'))
);
-- Closed schema validation and equality to projected body fields are mandatory writer guards.
-- The CHECK above is not itself a JSON Schema engine.
CREATE TABLE platform_contract.evaluation_document (
 document_id g2_contract.nonempty PRIMARY KEY,
 record_type g2_contract.nonempty NOT NULL,
 schema_uri g2_contract.nonempty NOT NULL,
 schema_sha256 g2_contract.sha256 NOT NULL,
 FOREIGN KEY(document_id,record_type) REFERENCES j1_contract.document(document_id,record_type),
 FOREIGN KEY(record_type,schema_uri,schema_sha256) REFERENCES platform_contract.evaluation_document_type,
 UNIQUE(document_id,record_type)
);
CREATE TABLE platform_contract.evaluation_task (
 task_id g2_contract.nonempty NOT NULL, task_version g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL,
 record_type text NOT NULL DEFAULT 'Platform.Task' CHECK(record_type='Platform.Task'),
 PRIMARY KEY(task_id,task_version),
 FOREIGN KEY(document_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type)
);
CREATE TABLE platform_contract.evaluation_unit (
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 unit_id g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL,
 record_type text NOT NULL DEFAULT 'Platform.EvaluationUnit' CHECK(record_type='Platform.EvaluationUnit'),
 task_id g2_contract.nonempty NOT NULL, task_version g2_contract.nonempty NOT NULL,
 tenant_id g2_contract.nonempty NOT NULL,
 query_fingerprint g2_contract.sha256 NOT NULL,
 query_version g2_contract.nonempty NOT NULL,
 schema_id g2_contract.nonempty NOT NULL, schema_version g2_contract.nonempty NOT NULL,
 session_id text,
 input_snapshot_id g2_contract.nonempty NOT NULL,
 gold_snapshot_id g2_contract.nonempty NOT NULL,
 output_snapshot_id g2_contract.nonempty NOT NULL,
 analytic_role text NOT NULL CHECK(analytic_role IN ('development_training','calibration_development_validation','untouched_representative_test','purposive_challenge')),
 evidence_tier text NOT NULL CHECK(evidence_tier IN ('synthetic','native','human','mixed')),
 decision_cutoff timestamptz NOT NULL, source_evidence_cutoff timestamptz NOT NULL,
 PRIMARY KEY(charter_id,frame_id,unit_id), UNIQUE(charter_id,unit_id),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id),
 FOREIGN KEY(document_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type),
 FOREIGN KEY(task_id,task_version) REFERENCES platform_contract.evaluation_task,
 FOREIGN KEY(tenant_id,query_fingerprint,query_version,schema_id,schema_version) REFERENCES platform_contract.query_version(tenant_id,query_fingerprint,query_version,schema_id,schema_version),
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session
);
CREATE TABLE platform_contract.evaluation_snapshot (
 snapshot_id g2_contract.nonempty PRIMARY KEY,
 charter_id g2_contract.nonempty NOT NULL, frame_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 phase text NOT NULL CHECK(phase IN ('input','gold','output')),
 document_id g2_contract.nonempty NOT NULL,
 record_type text NOT NULL DEFAULT 'Platform.Snapshot' CHECK(record_type='Platform.Snapshot'),
 manifest_sha256 g2_contract.sha256 NOT NULL,
 UNIQUE(snapshot_id,charter_id,frame_id,unit_id,phase), UNIQUE(charter_id,frame_id,unit_id,phase),
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES platform_contract.evaluation_unit DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(document_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type)
);
-- Phase and owning unit equality is additionally checked by the atomic evaluation writer.
ALTER TABLE platform_contract.evaluation_unit ADD FOREIGN KEY(input_snapshot_id) REFERENCES platform_contract.evaluation_snapshot DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE platform_contract.evaluation_unit ADD FOREIGN KEY(gold_snapshot_id) REFERENCES platform_contract.evaluation_snapshot DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE platform_contract.evaluation_unit ADD FOREIGN KEY(output_snapshot_id) REFERENCES platform_contract.evaluation_snapshot DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE platform_contract.evaluation_snapshot_member (
 snapshot_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_snapshot,
 storage_id g2_contract.nonempty NOT NULL,
 record_kind text NOT NULL CHECK(record_kind IN ('Case','Event','Evidence','Coverage')),
 object_id g2_contract.nonempty NOT NULL, version g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, profile_id g2_contract.nonempty NOT NULL, profile_version g2_contract.nonempty NOT NULL,
 body_sha256 g2_contract.sha256 NOT NULL, semantic_sha256 g2_contract.sha256 NOT NULL,
 publication_id text, publication_version text,
 PRIMARY KEY(snapshot_id,storage_id),
 FOREIGN KEY(storage_id,record_kind,object_id,version) REFERENCES platform_contract.record_version(storage_id,record_kind,object_id,version),
 FOREIGN KEY(storage_id,scope_id,profile_id,profile_version) REFERENCES platform_contract.record_version(storage_id,scope_id,profile_id,profile_version),
 FOREIGN KEY(publication_id,publication_version) REFERENCES platform_contract.publication MATCH FULL
);
CREATE TABLE platform_contract.evaluation_label (
 label_id g2_contract.nonempty PRIMARY KEY,
 record_type text NOT NULL DEFAULT 'Platform.EvaluationLabel' CHECK(record_type='Platform.EvaluationLabel'),
 charter_id g2_contract.nonempty NOT NULL, frame_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 dimension g2_contract.nonempty NOT NULL, rater_id g2_contract.nonempty NOT NULL, round bigint NOT NULL CHECK(round>=0),
 human_evidence_id text REFERENCES j1_contract.document,
 input_snapshot_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_snapshot,
 gold_snapshot_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_snapshot,
 output_snapshot_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_snapshot,
 UNIQUE(charter_id,unit_id,dimension,rater_id,round), UNIQUE(label_id,charter_id,frame_id,unit_id,dimension),
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES platform_contract.evaluation_unit,
 FOREIGN KEY(label_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type)
);
CREATE TABLE platform_contract.evaluation_label_prior (
 label_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_label,
 prior_label_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_label,
 PRIMARY KEY(label_id,prior_label_id), CHECK(label_id<>prior_label_id)
);
CREATE TABLE platform_contract.evaluation_followup (
 followup_id g2_contract.nonempty PRIMARY KEY,
 record_type text NOT NULL DEFAULT 'Platform.Followup' CHECK(record_type='Platform.Followup'),
 charter_id g2_contract.nonempty NOT NULL, frame_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 revision bigint NOT NULL CHECK(revision>=0), prior_followup_id text REFERENCES platform_contract.evaluation_followup,
 observed_at timestamptz NOT NULL, evidence_cutoff timestamptz NOT NULL,
 UNIQUE(charter_id,unit_id,revision),
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES platform_contract.evaluation_unit,
 FOREIGN KEY(followup_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type)
);
CREATE TABLE platform_contract.label_manifest (
 manifest_id g2_contract.nonempty PRIMARY KEY,
 record_type text NOT NULL DEFAULT 'Platform.LabelManifest' CHECK(record_type='Platform.LabelManifest'),
 charter_id g2_contract.nonempty NOT NULL, frame_id g2_contract.nonempty NOT NULL,
 digest g2_contract.sha256 NOT NULL, frozen_at timestamptz NOT NULL,
 UNIQUE(manifest_id,charter_id,frame_id),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id),
 FOREIGN KEY(manifest_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type)
);
CREATE TABLE platform_contract.label_manifest_member (
 manifest_id g2_contract.nonempty NOT NULL, charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 dimension g2_contract.nonempty NOT NULL, label_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(manifest_id,unit_id,dimension),
 FOREIGN KEY(manifest_id,charter_id,frame_id) REFERENCES platform_contract.label_manifest(manifest_id,charter_id,frame_id),
 FOREIGN KEY(label_id,charter_id,frame_id,unit_id,dimension) REFERENCES platform_contract.evaluation_label(label_id,charter_id,frame_id,unit_id,dimension)
);
CREATE TABLE platform_contract.evaluation_readout_binding (
 readout_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.evaluation_readout,
 document_id g2_contract.nonempty NOT NULL,
 record_type text NOT NULL DEFAULT 'Platform.ReadoutBinding' CHECK(record_type='Platform.ReadoutBinding'),
 charter_id g2_contract.nonempty NOT NULL, frame_id g2_contract.nonempty NOT NULL,
 manifest_id g2_contract.nonempty NOT NULL,
 input_manifest_sha256 g2_contract.sha256 NOT NULL,
 gold_manifest_sha256 g2_contract.sha256 NOT NULL,
 output_manifest_sha256 g2_contract.sha256 NOT NULL,
 FOREIGN KEY(manifest_id,charter_id,frame_id) REFERENCES platform_contract.label_manifest(manifest_id,charter_id,frame_id),
 FOREIGN KEY(document_id,record_type) REFERENCES platform_contract.evaluation_document(document_id,record_type)
);
CREATE TABLE platform_contract.evaluation_readout_unit (
 readout_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_readout_binding,
 charter_id g2_contract.nonempty NOT NULL, frame_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(readout_id,unit_id),
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES platform_contract.evaluation_unit
);
CREATE TABLE platform_contract.evaluation_readout_followup (
 readout_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_readout_binding,
 followup_id g2_contract.nonempty NOT NULL REFERENCES platform_contract.evaluation_followup,
 PRIMARY KEY(readout_id,followup_id)
);
-- No runtime grants here. Writer only after explicit schema/role admission, immutable insert discipline,
-- document-to-row equality, existing F1/G3/G4/G5 gates and evaluation-binding.md guards.
-- Explicit scoped successor to legacy readout NOT NULL. Deferred guard restores the
-- historical requirement for every non-platform readout at transaction commit.
ALTER TABLE j1_contract.evaluation_readout ALTER COLUMN policy_id DROP NOT NULL;
CREATE FUNCTION platform_contract.guard_readout_policy_binding() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
 target_id text := NEW.readout_id;
 rr j1_contract.evaluation_readout%ROWTYPE;
 rb platform_contract.evaluation_readout_binding%ROWTYPE;
 rd j1_contract.document%ROWTYPE;
 bd j1_contract.document%ROWTYPE;
 lm platform_contract.label_manifest%ROWTYPE;
BEGIN
 SELECT * INTO STRICT rr FROM j1_contract.evaluation_readout WHERE readout_id=target_id FOR KEY SHARE;
 SELECT * INTO STRICT rd FROM j1_contract.document WHERE document_id=rr.readout_id FOR KEY SHARE;
 SELECT * INTO rb FROM platform_contract.evaluation_readout_binding WHERE readout_id=target_id FOR KEY SHARE;
 IF NOT FOUND THEN
   IF rr.policy_id IS NULL THEN RAISE EXCEPTION 'legacy readout requires policy'; END IF;
   RETURN NULL;
 END IF;
 SELECT * INTO STRICT bd FROM j1_contract.document WHERE document_id=rb.document_id FOR KEY SHARE;
 SELECT * INTO STRICT lm FROM platform_contract.label_manifest WHERE manifest_id=rb.manifest_id FOR KEY SHARE;
 IF rd.record_type<>'J1.LockedReadout' OR bd.record_type<>'Platform.ReadoutBinding'
 OR rr.charter_id<>rb.charter_id OR rr.frame_id<>rb.frame_id
 OR rr.label_manifest_id<>rb.manifest_id
 OR lm.charter_id<>rb.charter_id OR lm.frame_id<>rb.frame_id
 OR rr.input_manifest_digest<>rb.input_manifest_sha256
 OR rd.body->>'readout_id' IS DISTINCT FROM rr.readout_id
 OR rd.body->>'charter_id' IS DISTINCT FROM rr.charter_id
 OR rd.body->>'frame_id' IS DISTINCT FROM rr.frame_id
 OR rd.body->>'label_manifest_id' IS DISTINCT FROM rr.label_manifest_id
 OR rd.body->>'input_digest' IS DISTINCT FROM rr.input_manifest_digest::text
 OR rd.body->>'population_digest' IS DISTINCT FROM rr.population_digest::text
 OR rd.body->>'policy_ref' IS DISTINCT FROM rr.policy_id
 OR bd.body->>'readout_id' IS DISTINCT FROM rr.readout_id
 OR bd.body->>'charter_id' IS DISTINCT FROM rr.charter_id
 OR bd.body->>'frame_id' IS DISTINCT FROM rr.frame_id
 OR bd.body->>'platform_manifest_id' IS DISTINCT FROM rr.label_manifest_id THEN
   RAISE EXCEPTION 'platform readout typed identity mismatch';
 END IF;
 IF rr.policy_id IS NULL AND bd.body->>'threshold_disposition' IS DISTINCT FROM 'not_adopted_descriptive_only' THEN
   RAISE EXCEPTION 'null platform policy requires descriptive binding';
 END IF;
 IF rr.policy_id IS NOT NULL AND bd.body->>'threshold_disposition' IS DISTINCT FROM 'scoped_adopted_policy' THEN
   RAISE EXCEPTION 'policy-backed readout requires scoped adopted policy';
 END IF;
 IF rr.policy_id IS NULL AND EXISTS (
   SELECT 1 FROM j1_contract.reliance_decision d WHERE d.readout_id=target_id
   AND d.decision='allow' AND d.stage IN ('D-QUALITY','D-LAUNCH','D-SCALE')
 ) THEN RAISE EXCEPTION 'descriptive report cannot grant quality launch scale'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER platform_readout_policy_guard
 AFTER INSERT OR UPDATE ON j1_contract.evaluation_readout
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
 EXECUTE FUNCTION platform_contract.guard_readout_policy_binding();
CREATE CONSTRAINT TRIGGER platform_readout_binding_guard
 AFTER INSERT OR UPDATE ON platform_contract.evaluation_readout_binding
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
 EXECUTE FUNCTION platform_contract.guard_readout_policy_binding();
CREATE CONSTRAINT TRIGGER platform_reliance_policy_guard
 AFTER INSERT OR UPDATE ON j1_contract.reliance_decision
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
 EXECUTE FUNCTION platform_contract.guard_readout_policy_binding();
-- Writer role remains unable to UPDATE/DELETE frozen readout/manifest/unit/snapshot,
-- document or binding rows. Permitted retention disposition is a separate F6 action
-- whose invalidation first contains every dependent reliance; no direct SQL role grant.

-- R6 exact document catalog registrations.
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.Task','urn:enargeia:platform-evaluation:0.1#/$defs/Task','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.Task','urn:enargeia:platform-evaluation:0.1#/$defs/Task','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.Snapshot','urn:enargeia:platform-evaluation:0.1#/$defs/Snapshot','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.Snapshot','urn:enargeia:platform-evaluation:0.1#/$defs/Snapshot','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.EvaluationUnit','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformEvaluationUnit','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.EvaluationUnit','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformEvaluationUnit','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.EvaluationLabel','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformEvaluationLabel','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.EvaluationLabel','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformEvaluationLabel','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.Followup','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformFollowup','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.Followup','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformFollowup','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.LabelManifest','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformLabelManifest','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.LabelManifest','urn:enargeia:platform-evaluation:0.1#/$defs/PlatformLabelManifest','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO j1_contract.schema_catalog(record_type,schema_uri,schema_artifact_digest) VALUES ('Platform.ReadoutBinding','urn:enargeia:platform-evaluation:0.1#/$defs/ReadoutBinding','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
INSERT INTO platform_contract.evaluation_document_type(record_type,schema_uri,schema_sha256) VALUES ('Platform.ReadoutBinding','urn:enargeia:platform-evaluation:0.1#/$defs/ReadoutBinding','4579d6ffa5028686b2659c045d2ca1bc454aef8e159634c078c13d76cb2322a0');
-- R6 complete discriminated manifest authority. This is not an arbitrary document union.
CREATE TABLE platform_contract.evaluation_manifest_authority (
 manifest_id g2_contract.nonempty NOT NULL,
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 namespace text NOT NULL CHECK(namespace IN ('legacy','platform')),
 legacy_manifest_id text,
 platform_manifest_id text,
 PRIMARY KEY(manifest_id,charter_id,frame_id),
 UNIQUE(manifest_id),
 CHECK((namespace='legacy' AND legacy_manifest_id=manifest_id AND legacy_manifest_id IS NOT NULL AND platform_manifest_id IS NULL)
 OR (namespace='platform' AND platform_manifest_id=manifest_id AND platform_manifest_id IS NOT NULL AND legacy_manifest_id IS NULL)),
 FOREIGN KEY(legacy_manifest_id,charter_id,frame_id) REFERENCES j1_contract.label_manifest(manifest_id,charter_id,frame_id),
 FOREIGN KEY(platform_manifest_id,charter_id,frame_id) REFERENCES platform_contract.label_manifest(manifest_id,charter_id,frame_id)
);
CREATE FUNCTION platform_contract.check_manifest_authority_type() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO STRICT d FROM j1_contract.document WHERE document_id=NEW.manifest_id FOR KEY SHARE;
 IF d.record_type IS DISTINCT FROM CASE NEW.namespace WHEN 'legacy' THEN 'J1.LabelManifest' ELSE 'Platform.LabelManifest' END
 OR d.body->>'manifest_id' IS DISTINCT FROM NEW.manifest_id
 OR d.body->>'charter_id' IS DISTINCT FROM NEW.charter_id
 OR d.body->>'frame_id' IS DISTINCT FROM NEW.frame_id THEN
   RAISE EXCEPTION 'manifest namespace type or frame mismatch';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER manifest_authority_type BEFORE INSERT OR UPDATE ON platform_contract.evaluation_manifest_authority
 FOR EACH ROW EXECUTE FUNCTION platform_contract.check_manifest_authority_type();
-- Preserve already-existing legitimate legacy readouts during this additive design amendment.
INSERT INTO platform_contract.evaluation_manifest_authority(manifest_id,charter_id,frame_id,namespace,legacy_manifest_id,platform_manifest_id)
 SELECT manifest_id,charter_id,frame_id,'legacy',manifest_id,NULL FROM j1_contract.label_manifest;
-- Remove exactly the original three-column FK, without assuming PG's generated name.
-- Abort on absent/ambiguous original rather than dropping any broader constraint.
DO $$
DECLARE names text[];
BEGIN
 SELECT array_agg(c.conname) INTO names FROM pg_constraint c
 WHERE c.contype='f' AND c.conrelid='j1_contract.evaluation_readout'::regclass
 AND c.confrelid='j1_contract.label_manifest'::regclass
 AND c.conkey=ARRAY[
  (SELECT attnum FROM pg_attribute WHERE attrelid=c.conrelid AND attname='label_manifest_id'),
  (SELECT attnum FROM pg_attribute WHERE attrelid=c.conrelid AND attname='charter_id'),
  (SELECT attnum FROM pg_attribute WHERE attrelid=c.conrelid AND attname='frame_id')
 ]::smallint[]
 AND c.confkey=ARRAY[
  (SELECT attnum FROM pg_attribute WHERE attrelid=c.confrelid AND attname='manifest_id'),
  (SELECT attnum FROM pg_attribute WHERE attrelid=c.confrelid AND attname='charter_id'),
  (SELECT attnum FROM pg_attribute WHERE attrelid=c.confrelid AND attname='frame_id')
 ]::smallint[];
 IF coalesce(array_length(names,1),0)<>1 THEN RAISE EXCEPTION 'exact original manifest FK not uniquely found'; END IF;
 EXECUTE format('ALTER TABLE j1_contract.evaluation_readout DROP CONSTRAINT %I',names[1]);
END $$;
ALTER TABLE j1_contract.evaluation_readout ADD CONSTRAINT evaluation_readout_discriminated_manifest_fk
 FOREIGN KEY(label_manifest_id,charter_id,frame_id)
 REFERENCES platform_contract.evaluation_manifest_authority(manifest_id,charter_id,frame_id);
DROP TRIGGER type_evaluation_readout_label_manifest_id ON j1_contract.evaluation_readout;
CREATE FUNCTION platform_contract.check_readout_manifest_dispatch() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE a platform_contract.evaluation_manifest_authority%ROWTYPE; d j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO STRICT a FROM platform_contract.evaluation_manifest_authority
 WHERE manifest_id=NEW.label_manifest_id AND charter_id=NEW.charter_id AND frame_id=NEW.frame_id FOR KEY SHARE;
 SELECT * INTO STRICT d FROM j1_contract.document WHERE document_id=a.manifest_id FOR KEY SHARE;
 IF d.record_type IS DISTINCT FROM CASE a.namespace WHEN 'legacy' THEN 'J1.LabelManifest' ELSE 'Platform.LabelManifest' END
 THEN RAISE EXCEPTION 'wrong discriminated readout manifest type'; END IF;
 IF a.namespace='legacy' AND NEW.policy_id IS NULL THEN RAISE EXCEPTION 'legacy readout requires policy'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER type_evaluation_readout_label_manifest_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout
 FOR EACH ROW EXECUTE FUNCTION platform_contract.check_readout_manifest_dispatch();
-- Platform binding is inserted after readout; deferred commit guard requires it for
-- platform namespace even when policy is non-null. Legacy cannot acquire a platform binding.
CREATE FUNCTION platform_contract.guard_complete_readout_dispatch() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE rr j1_contract.evaluation_readout%ROWTYPE; a platform_contract.evaluation_manifest_authority%ROWTYPE;
 b platform_contract.evaluation_readout_binding%ROWTYPE; d j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO STRICT rr FROM j1_contract.evaluation_readout WHERE readout_id=NEW.readout_id FOR KEY SHARE;
 SELECT * INTO STRICT a FROM platform_contract.evaluation_manifest_authority
 WHERE manifest_id=rr.label_manifest_id AND charter_id=rr.charter_id AND frame_id=rr.frame_id FOR KEY SHARE;
 SELECT * INTO b FROM platform_contract.evaluation_readout_binding WHERE readout_id=rr.readout_id FOR KEY SHARE;
 IF (a.namespace='platform') IS DISTINCT FROM FOUND THEN RAISE EXCEPTION 'readout namespace binding mismatch'; END IF;
 IF a.namespace='legacy' THEN RETURN NULL; END IF;
 IF b.charter_id<>rr.charter_id OR b.frame_id<>rr.frame_id OR b.manifest_id<>rr.label_manifest_id
 THEN RAISE EXCEPTION 'platform readout binding frame mismatch'; END IF;
 SELECT * INTO STRICT d FROM j1_contract.document WHERE document_id=b.document_id FOR KEY SHARE;
 IF EXISTS (SELECT 1 FROM platform_contract.evaluation_readout_unit u WHERE u.readout_id=rr.readout_id
 AND (u.charter_id<>rr.charter_id OR u.frame_id<>rr.frame_id)) THEN RAISE EXCEPTION 'mixed readout unit frame'; END IF;
 IF EXISTS (SELECT 1 FROM platform_contract.label_manifest_member m WHERE m.manifest_id=rr.label_manifest_id
 AND NOT EXISTS(SELECT 1 FROM platform_contract.evaluation_readout_unit u WHERE u.readout_id=rr.readout_id
 AND u.charter_id=m.charter_id AND u.frame_id=m.frame_id AND u.unit_id=m.unit_id)) THEN RAISE EXCEPTION 'label unit absent from assigned frame'; END IF;
 IF EXISTS (SELECT 1 FROM platform_contract.evaluation_readout_followup rf JOIN platform_contract.evaluation_followup f USING(followup_id)
 WHERE rf.readout_id=rr.readout_id AND (f.charter_id<>rr.charter_id OR f.frame_id<>rr.frame_id
 OR NOT EXISTS(SELECT 1 FROM platform_contract.evaluation_readout_unit u WHERE u.readout_id=rr.readout_id AND u.unit_id=f.unit_id)))
 THEN RAISE EXCEPTION 'mixed followup frame'; END IF;
 IF (SELECT coalesce(jsonb_agg(u.unit_id ORDER BY u.unit_id),'[]'::jsonb) FROM platform_contract.evaluation_readout_unit u WHERE u.readout_id=rr.readout_id)
 IS DISTINCT FROM (SELECT coalesce(jsonb_agg(v ORDER BY v),'[]'::jsonb) FROM jsonb_array_elements_text(d.body->'unit_ids') v)
 THEN RAISE EXCEPTION 'readout unit list mismatch'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER complete_readout_dispatch AFTER INSERT ON j1_contract.evaluation_readout
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform_contract.guard_complete_readout_dispatch();
CREATE CONSTRAINT TRIGGER complete_readout_binding_dispatch AFTER INSERT ON platform_contract.evaluation_readout_binding
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform_contract.guard_complete_readout_dispatch();
CREATE CONSTRAINT TRIGGER complete_readout_unit_dispatch AFTER INSERT ON platform_contract.evaluation_readout_unit
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform_contract.guard_complete_readout_dispatch();
CREATE CONSTRAINT TRIGGER complete_readout_followup_dispatch AFTER INSERT ON platform_contract.evaluation_readout_followup
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION platform_contract.guard_complete_readout_dispatch();
-- The manifest authority preserves referenced-row deletion protection through both
-- concrete branch FKs. No legacy table/frame/policy check has been globally bypassed.
CREATE TRIGGER immutable_manifest_authority BEFORE UPDATE ON platform_contract.evaluation_manifest_authority
 FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA platform_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
-- R6 snapshot phases and same-unit ownership are relational, not only narrative.
ALTER TABLE platform_contract.evaluation_unit
 ADD COLUMN input_phase text NOT NULL DEFAULT 'input' CHECK(input_phase='input'),
 ADD COLUMN gold_phase text NOT NULL DEFAULT 'gold' CHECK(gold_phase='gold'),
 ADD COLUMN output_phase text NOT NULL DEFAULT 'output' CHECK(output_phase='output'),
 ADD FOREIGN KEY(input_snapshot_id,charter_id,frame_id,unit_id,input_phase)
 REFERENCES platform_contract.evaluation_snapshot(snapshot_id,charter_id,frame_id,unit_id,phase) DEFERRABLE INITIALLY DEFERRED,
 ADD FOREIGN KEY(gold_snapshot_id,charter_id,frame_id,unit_id,gold_phase)
 REFERENCES platform_contract.evaluation_snapshot(snapshot_id,charter_id,frame_id,unit_id,phase) DEFERRABLE INITIALLY DEFERRED,
 ADD FOREIGN KEY(output_snapshot_id,charter_id,frame_id,unit_id,output_phase)
 REFERENCES platform_contract.evaluation_snapshot(snapshot_id,charter_id,frame_id,unit_id,phase) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE platform_contract.evaluation_label
 ADD COLUMN input_phase text NOT NULL DEFAULT 'input' CHECK(input_phase='input'),
 ADD COLUMN gold_phase text NOT NULL DEFAULT 'gold' CHECK(gold_phase='gold'),
 ADD COLUMN output_phase text NOT NULL DEFAULT 'output' CHECK(output_phase='output'),
 ADD FOREIGN KEY(input_snapshot_id,charter_id,frame_id,unit_id,input_phase)
 REFERENCES platform_contract.evaluation_snapshot(snapshot_id,charter_id,frame_id,unit_id,phase),
 ADD FOREIGN KEY(gold_snapshot_id,charter_id,frame_id,unit_id,gold_phase)
 REFERENCES platform_contract.evaluation_snapshot(snapshot_id,charter_id,frame_id,unit_id,phase),
 ADD FOREIGN KEY(output_snapshot_id,charter_id,frame_id,unit_id,output_phase)
 REFERENCES platform_contract.evaluation_snapshot(snapshot_id,charter_id,frame_id,unit_id,phase);
CREATE FUNCTION platform_contract.check_evaluation_document_catalog() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE; c j1_contract.schema_catalog%ROWTYPE;
BEGIN
 SELECT * INTO STRICT d FROM j1_contract.document WHERE document_id=NEW.document_id FOR KEY SHARE;
 SELECT * INTO STRICT c FROM j1_contract.schema_catalog WHERE record_type=NEW.record_type FOR KEY SHARE;
 IF d.record_type<>NEW.record_type OR d.schema_uri<>NEW.schema_uri
 OR c.schema_uri<>NEW.schema_uri OR c.schema_artifact_digest<>NEW.schema_sha256
 THEN RAISE EXCEPTION 'unregistered or mismatched evaluation schema'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER evaluation_document_catalog BEFORE INSERT OR UPDATE ON platform_contract.evaluation_document
 FOR EACH ROW EXECUTE FUNCTION platform_contract.check_evaluation_document_catalog();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA platform_contract FROM PUBLIC;
-- R3 exact public projection is separate from semantic and publication identity.
ALTER TABLE platform_contract.evaluation_snapshot_member
 ADD COLUMN projection_id text,
 ADD COLUMN projection_version text,
 ADD CHECK((projection_id IS NULL)=(projection_version IS NULL)),
 ADD CHECK(projection_id IS NULL OR (record_kind IN ('Event','Evidence') AND publication_id IS NOT NULL AND publication_version IS NOT NULL)),
 ADD FOREIGN KEY(projection_id,projection_version,storage_id,publication_id,publication_version)
 REFERENCES platform_contract.public_projection(projection_id,projection_version,storage_id,publication_id,publication_version);
-- Public Event/Evidence members require projection_ref; unpublished internal pins
-- may omit it only under declared phase/use and cannot be dereferenced as public evidence.
