-- The policy-registry schema (operator decision B71, ADR-219): the journal of every accepted
-- PolicyRegistry write, beside the pinned core schemas without changing them. One row per write,
-- in epoch order per registry control scope: the record the write created (an F1 record body, or
-- the registry's own closed form of a delegation, hold, entitlement or source identity) and the
-- registry's facts about it (actor, a decision's purpose class, a qualification's reviewer).
-- A write that also stores a core validated record names that record and its commit point.
-- Rows are only inserted. The row-security policies for the validated writer and every grant are
-- not here: the installer generates the policies for the bound writer role; grants belong to the
-- first writer (F-018, D-OPS02-1).
CREATE SCHEMA policy_registry;
REVOKE ALL ON SCHEMA policy_registry FROM PUBLIC;
CREATE FUNCTION policy_registry.refuse_change() RETURNS trigger
 LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
 RAISE EXCEPTION 'policy_registry.% is append-only (% refused)', TG_TABLE_NAME, TG_OP
  USING ERRCODE = 'restrict_violation';
END;
$$;
REVOKE ALL ON FUNCTION policy_registry.refuse_change() FROM PUBLIC;
CREATE TABLE policy_registry.registry_write (
 scope_id text NOT NULL REFERENCES g2_contract.control_scope (scope_id),
 epoch bigint NOT NULL CHECK (epoch >= 1),
 previous_epoch bigint,
 record_kind text NOT NULL CHECK (record_kind IN ('F1.SourceResource', 'F1.LifecycleTransition',
  'F1.FieldPolicy', 'F1.AdmissionDecision', 'F1.ExceptionCase', 'registry.Delegation',
  'registry.SourceHold', 'registry.CustomerEntitlement', 'registry.SourceIdentity')),
 object_id text NOT NULL CHECK (object_id <> ''),
 version_key text NOT NULL CHECK (version_key <> ''),
 body jsonb NOT NULL CHECK (jsonb_typeof(body) = 'object'),
 body_sha256 text NOT NULL CHECK (body_sha256 ~ '^[0-9a-f]{64}$'),
 storage_id text REFERENCES g2_contract.validated_record (storage_id),
 knowledge_sequence bigint,
 actor text NOT NULL CHECK (actor <> ''),
 purpose_class text CHECK (purpose_class <> ''),
 reviewer text CHECK (reviewer <> ''),
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY (scope_id, epoch),
 UNIQUE (scope_id, record_kind, object_id, version_key),
 UNIQUE (scope_id, knowledge_sequence),
 FOREIGN KEY (scope_id, previous_epoch) REFERENCES policy_registry.registry_write (scope_id, epoch),
 FOREIGN KEY (scope_id, knowledge_sequence) REFERENCES g2_contract.commit_point (scope_id, sequence),
 CHECK ((epoch = 1) = (previous_epoch IS NULL)),
 CHECK (previous_epoch IS NULL OR previous_epoch = epoch - 1),
 CHECK ((purpose_class IS NOT NULL) = (record_kind = 'F1.AdmissionDecision')),
 CHECK (reviewer IS NULL OR record_kind = 'F1.LifecycleTransition'),
 CHECK ((storage_id IS NOT NULL) = (record_kind IN ('F1.SourceResource', 'F1.FieldPolicy',
  'F1.AdmissionDecision'))),
 CHECK ((knowledge_sequence IS NOT NULL) = (storage_id IS NOT NULL))
);
REVOKE USAGE ON TYPE policy_registry.registry_write FROM PUBLIC;
CREATE TRIGGER registry_write_append_only BEFORE UPDATE OR DELETE ON policy_registry.registry_write
 FOR EACH ROW EXECUTE FUNCTION policy_registry.refuse_change();
CREATE TRIGGER registry_write_no_truncate BEFORE TRUNCATE ON policy_registry.registry_write
 FOR EACH STATEMENT EXECUTE FUNCTION policy_registry.refuse_change();
ALTER TABLE policy_registry.registry_write ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_registry.registry_write FORCE ROW LEVEL SECURITY;
COMMENT ON TABLE policy_registry.registry_write IS 'One row per accepted PolicyRegistry write, append-only (ADR-219).';
