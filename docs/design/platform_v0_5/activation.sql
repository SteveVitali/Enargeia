-- Enargeia v0.5 ADDITIVE DESIGN DDL; not executed or an installed upgrade.
-- Compose after exact J1 + platform storage + registrations + evaluation overlay.
-- Trusted writer performs full offline schema validation, digest recomputation,
-- reference-set equality and current F1/G3/G4/G5 checks. SQL checks are additional.
-- The only mutable activation writer is the remote controller. No runtime grants
-- are supplied here: gateway/agent/general writer MUST NOT receive these grants.
CREATE SCHEMA activation_contract;
CREATE TABLE activation_contract.schema_catalog (
 record_type text PRIMARY KEY CHECK(record_type IN
 ('Activation.ProductionProfile','Activation.ProductPolicyBinding','Activation.ProductionInstallation',
  'Activation.ActivationPrerequisites','Activation.CurrentAuthorityCheck','Activation.ActivationTransition','Activation.ValidationEvidence','Activation.VersionLifecycleTransition','Activation.ReplacementPlan','Activation.ReplacementBinding','Product.ProductPolicy','Policy.LossPolicy','Policy.YieldPolicy','Policy.UncertaintyPolicy','Policy.ExperimentEnvelope','Policy.WorkBudget','Policy.CashBudget','Policy.UsageBudget','Policy.SupportPolicy','Policy.CompatibilityPolicy','Policy.RefundPolicy')),
 schema_uri text NOT NULL UNIQUE, artifact_sha256 g2_contract.sha256 NOT NULL,
 UNIQUE(record_type,schema_uri,artifact_sha256)
);
-- Install these finite rows from the final packet's exact artifact digests. Values
-- are mandatory psql deployment-manifest inputs, not network schema resolution.
-- Invocation is an installation operation, never available to customer/runtime.
CREATE FUNCTION activation_contract.install_catalog(activation_digest g2_contract.sha256,policy_digest g2_contract.sha256,security_digest g2_contract.sha256)
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog,activation_contract AS $$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['ProductionProfile','ProductPolicyBinding','ProductionInstallation','ActivationPrerequisites','CurrentAuthorityCheck','ActivationTransition','ValidationEvidence','VersionLifecycleTransition','ReplacementPlan','ReplacementBinding'] LOOP
  INSERT INTO activation_contract.schema_catalog VALUES('Activation.'||n,'urn:enargeia:activation:0.1#/$defs/'||n,activation_digest);
 END LOOP;
 INSERT INTO activation_contract.schema_catalog VALUES('Product.ProductPolicy','urn:enargeia:product-policy:0.1#/$defs/ProductPolicy',policy_digest);
 FOREACH n IN ARRAY ARRAY['LossPolicy','YieldPolicy','UncertaintyPolicy','ExperimentEnvelope','WorkBudget','CashBudget','UsageBudget','SupportPolicy','CompatibilityPolicy','RefundPolicy'] LOOP
  INSERT INTO activation_contract.schema_catalog VALUES('Policy.'||n,'urn:enargeia:product-policy:0.1#/$defs/'||n,policy_digest);
 END LOOP;
 INSERT INTO j1_contract.schema_catalog VALUES('Platform.CredentialMetadata','urn:enargeia:platform-security:0.1#/$defs/CredentialMetadata',security_digest);
END $$;
CREATE TABLE activation_contract.document (
 document_id g2_contract.nonempty PRIMARY KEY,
 record_type text NOT NULL, schema_uri text NOT NULL, schema_digest g2_contract.sha256 NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object' AND octet_length(body::text)<=1048576),
 body_sha256 g2_contract.sha256 NOT NULL,
 policy_binding_id text NOT NULL REFERENCES g2_contract.validated_record,
 retention_disposition_id text NOT NULL REFERENCES g2_contract.validated_record,
 created_at timestamptz NOT NULL,
 FOREIGN KEY(record_type,schema_uri,schema_digest) REFERENCES activation_contract.schema_catalog,
 UNIQUE(document_id,record_type)
);
CREATE TRIGGER immutable_document BEFORE UPDATE ON activation_contract.document
 FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE FUNCTION activation_contract.typed_ref() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k text; b jsonb;
BEGIN
 SELECT record_type,body INTO k,b FROM activation_contract.document WHERE document_id=to_jsonb(NEW)->>TG_ARGV[0];
 IF k IS DISTINCT FROM TG_ARGV[1] THEN RAISE EXCEPTION 'activation document type mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TABLE activation_contract.production_profile (
 profile_id text NOT NULL, version text NOT NULL, digest g2_contract.sha256 NOT NULL,
 document_id text NOT NULL UNIQUE REFERENCES activation_contract.document,
 realm_id text NOT NULL, owner_id text NOT NULL REFERENCES j1_contract.principal,
 expires_at timestamptz NOT NULL,
 PRIMARY KEY(profile_id,version), UNIQUE(profile_id,version,digest), UNIQUE(profile_id,version,realm_id)
);
CREATE TRIGGER profile_type BEFORE INSERT ON activation_contract.production_profile FOR EACH ROW
 EXECUTE FUNCTION activation_contract.typed_ref('document_id','Activation.ProductionProfile');
CREATE TRIGGER immutable_profile BEFORE UPDATE ON activation_contract.production_profile FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.profile_scope (
 profile_id text NOT NULL, profile_version text NOT NULL,
 scope_id text NOT NULL REFERENCES g2_contract.control_scope,
 PRIMARY KEY(profile_id,profile_version,scope_id),
 FOREIGN KEY(profile_id,profile_version) REFERENCES activation_contract.production_profile
);
CREATE TABLE activation_contract.profile_evidence (
 profile_id text NOT NULL, profile_version text NOT NULL,
 storage_id text NOT NULL REFERENCES g2_contract.validated_record,
 role text NOT NULL CHECK(role IN ('admission','retention')),
 PRIMARY KEY(profile_id,profile_version,storage_id,role),
 FOREIGN KEY(profile_id,profile_version) REFERENCES activation_contract.production_profile
);
CREATE FUNCTION activation_contract.check_profile_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k text;
BEGIN
 SELECT record_type INTO k FROM g2_contract.validated_record WHERE storage_id=NEW.storage_id;
 IF k IS DISTINCT FROM CASE NEW.role WHEN 'admission' THEN 'F1.UseEvaluation' ELSE 'F6.RetentionDisposition' END
 THEN RAISE EXCEPTION 'wrong native evidence type'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER profile_evidence_type BEFORE INSERT ON activation_contract.profile_evidence FOR EACH ROW EXECUTE FUNCTION activation_contract.check_profile_evidence();
-- Separate production registration, NEVER an UPDATE of synthetic_only or a row
-- in the closed synthetic profile_registration. It certifies an actually installed
-- reviewed exact schema/interpreter/projection namespace. Actual native schemas
-- stay closed, locally catalogued and digest-pinned; no arbitrary JSON branch.
CREATE TABLE activation_contract.production_installation (
 installation_id text PRIMARY KEY REFERENCES activation_contract.document,
 profile_id text NOT NULL, profile_version text NOT NULL, profile_digest g2_contract.sha256 NOT NULL,
 realm_id text NOT NULL, incarnation text NOT NULL,
 registration_digest g2_contract.sha256 NOT NULL,
 migration_digest g2_contract.sha256 NOT NULL, runtime_digest g2_contract.sha256 NOT NULL,
 schema_catalog_digest g2_contract.sha256 NOT NULL, query_digest g2_contract.sha256 NOT NULL,
 projection_digest g2_contract.sha256 NOT NULL,
 runtime_namespace text NOT NULL CHECK(runtime_namespace ~ '^/platform/v[0-9]+\.[0-9]+$'),
 engineering_decision_id text NOT NULL REFERENCES j1_contract.reliance_decision,
 installed_at timestamptz NOT NULL,
 FOREIGN KEY(profile_id,profile_version,profile_digest) REFERENCES activation_contract.production_profile(profile_id,version,digest),
 FOREIGN KEY(profile_id,profile_version,realm_id) REFERENCES activation_contract.production_profile(profile_id,version,realm_id),
 UNIQUE(installation_id,profile_id,profile_version,realm_id)
);
CREATE TRIGGER installation_type BEFORE INSERT ON activation_contract.production_installation FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('installation_id','Activation.ProductionInstallation');
CREATE TRIGGER immutable_installation BEFORE UPDATE ON activation_contract.production_installation FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.product_policy (
 policy_id text NOT NULL, version text NOT NULL, digest g2_contract.sha256 NOT NULL,
 document_id text NOT NULL UNIQUE REFERENCES activation_contract.document,
 effective_not_before timestamptz NOT NULL,
 PRIMARY KEY(policy_id,version), UNIQUE(policy_id,version,digest)
);
CREATE TRIGGER policy_type BEFORE INSERT ON activation_contract.product_policy FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('document_id','Product.ProductPolicy');
CREATE TRIGGER immutable_policy BEFORE UPDATE ON activation_contract.product_policy FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.policy_binding (
 binding_id text PRIMARY KEY REFERENCES activation_contract.document,
 policy_id text NOT NULL, policy_version text NOT NULL, policy_digest g2_contract.sha256 NOT NULL,
 offer_id text NOT NULL, offer_version text NOT NULL, terms_digest g2_contract.sha256 NOT NULL,
 adoption_id text NOT NULL REFERENCES j1_contract.document,
 realm_id text NOT NULL, mode text NOT NULL CHECK(mode IN ('bounded_experiment','general_service')),
 FOREIGN KEY(policy_id,policy_version,policy_digest) REFERENCES activation_contract.product_policy(policy_id,version,digest),
 FOREIGN KEY(offer_id,offer_version) REFERENCES j1_contract.offer,
 UNIQUE(offer_id,offer_version), UNIQUE(binding_id,policy_id,policy_version,realm_id)
);
CREATE TRIGGER binding_type BEFORE INSERT ON activation_contract.policy_binding FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('binding_id','Activation.ProductPolicyBinding');
CREATE TRIGGER adoption_type BEFORE INSERT ON activation_contract.policy_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('adoption_id','J1.AdoptionDecision');
CREATE TRIGGER immutable_binding BEFORE UPDATE ON activation_contract.policy_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.binding_profile (
 binding_id text NOT NULL REFERENCES activation_contract.policy_binding,
 profile_id text NOT NULL, profile_version text NOT NULL, profile_digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(binding_id,profile_id,profile_version),
 FOREIGN KEY(profile_id,profile_version,profile_digest) REFERENCES activation_contract.production_profile(profile_id,version,digest)
);
CREATE TABLE activation_contract.target (
 target_kind text NOT NULL CHECK(target_kind IN ('production_profile','product_policy')),
 target_id text NOT NULL, target_version text NOT NULL, target_digest g2_contract.sha256 NOT NULL,
 realm_id text NOT NULL, profile_id text, profile_version text, binding_id text,
 PRIMARY KEY(target_kind,target_id,target_version,realm_id),
 CHECK((target_kind='production_profile' AND profile_id=target_id AND profile_version=target_version AND binding_id IS NULL)
    OR (target_kind='product_policy' AND profile_id IS NULL AND profile_version IS NULL AND binding_id IS NOT NULL)),
 FOREIGN KEY(profile_id,profile_version,realm_id) REFERENCES activation_contract.production_profile(profile_id,version,realm_id),
 FOREIGN KEY(binding_id,target_id,target_version,realm_id) REFERENCES activation_contract.policy_binding(binding_id,policy_id,policy_version,realm_id)
);
CREATE TABLE activation_contract.prerequisite (
 prerequisite_id text PRIMARY KEY REFERENCES activation_contract.document,
 target_kind text NOT NULL, target_id text NOT NULL, target_version text NOT NULL, realm_id text NOT NULL,
 mode text NOT NULL CHECK(mode IN ('bounded_experiment','general_service')),
 adoption_id text NOT NULL REFERENCES j1_contract.document,
 engineering_decision_id text NOT NULL REFERENCES j1_contract.reliance_decision,
 experiment_decision_id text REFERENCES j1_contract.reliance_decision,
 launch_decision_id text REFERENCES j1_contract.reliance_decision,
 continuity_owner_id text NOT NULL REFERENCES j1_contract.principal,
 continuity_owner_generation bigint NOT NULL CHECK(continuity_owner_generation>=0),
 valid_from timestamptz NOT NULL, expires_at timestamptz NOT NULL CHECK(expires_at>valid_from),
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.target,
 CHECK((mode='bounded_experiment' AND experiment_decision_id IS NOT NULL)
    OR (mode='general_service' AND launch_decision_id IS NOT NULL))
);
CREATE TRIGGER prerequisite_type BEFORE INSERT ON activation_contract.prerequisite FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('prerequisite_id','Activation.ActivationPrerequisites');
CREATE TRIGGER prerequisite_adoption_type BEFORE INSERT ON activation_contract.prerequisite FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('adoption_id','J1.AdoptionDecision');
CREATE TABLE activation_contract.prerequisite_installation (
 prerequisite_id text NOT NULL REFERENCES activation_contract.prerequisite,
 installation_id text NOT NULL REFERENCES activation_contract.production_installation,
 PRIMARY KEY(prerequisite_id,installation_id)
);
CREATE TABLE activation_contract.prerequisite_budget (
 prerequisite_id text NOT NULL REFERENCES activation_contract.prerequisite,
 root_ledger_id text NOT NULL, revision bigint NOT NULL,
 PRIMARY KEY(prerequisite_id,root_ledger_id),
 FOREIGN KEY(root_ledger_id,revision) REFERENCES j1_contract.budget_decision
);
-- Controller writes this only after authentic direct nonce-bound witness reads
-- and full current F1/retention/processor/identity/effect/budget verification.
-- It is a one-use proof of THAT operation, <=2s lifetime, not persistent allow.
CREATE TABLE activation_contract.current_check (
 check_id text PRIMARY KEY REFERENCES activation_contract.document,
 target_kind text NOT NULL,target_id text NOT NULL,target_version text NOT NULL,realm_id text NOT NULL,
 deployment_id text NOT NULL, incarnation text NOT NULL,
 actor_id text NOT NULL REFERENCES j1_contract.principal, actor_generation bigint NOT NULL,
 operation text NOT NULL CHECK(operation IN ('activate','suspend','deactivate')),
 nonce text NOT NULL UNIQUE, checked_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.target,
 FOREIGN KEY(deployment_id) REFERENCES j1_contract.recovery_incarnation(deployment_id), -- historical incarnation is immutable evidence, not FK to mutable active value
 CHECK(expires_at>checked_at AND expires_at<=checked_at+interval '2 seconds')
);
CREATE TRIGGER current_type BEFORE INSERT ON activation_contract.current_check FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('check_id','Activation.CurrentAuthorityCheck');
CREATE TABLE activation_contract.current_scope (
 check_id text NOT NULL REFERENCES activation_contract.current_check,
 scope_id text NOT NULL REFERENCES g2_contract.control_scope,
 policy_epoch bigint NOT NULL CHECK(policy_epoch>=0), witness_revision bigint NOT NULL,
 PRIMARY KEY(check_id,scope_id)
);
CREATE TABLE activation_contract.version_lifecycle (
 target_kind text NOT NULL,target_id text NOT NULL,target_version text NOT NULL,realm_id text NOT NULL,
 revision bigint NOT NULL DEFAULT 0 CHECK(revision>=0),
 state text NOT NULL DEFAULT 'candidate' CHECK(state IN ('candidate','validated','adopted','retired')),
 validation_id text REFERENCES activation_contract.document, adoption_id text REFERENCES j1_contract.document,
 PRIMARY KEY(target_kind,target_id,target_version,realm_id),
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.target,
 CHECK(state NOT IN ('validated','adopted') OR validation_id IS NOT NULL),
 CHECK(state<>'adopted' OR adoption_id IS NOT NULL)
);
CREATE TABLE activation_contract.lifecycle_transition (
 transition_id text PRIMARY KEY REFERENCES activation_contract.document,
 target_kind text NOT NULL,target_id text NOT NULL,target_version text NOT NULL,realm_id text NOT NULL,
 from_revision bigint NOT NULL,to_revision bigint NOT NULL CHECK(to_revision=from_revision+1),
 from_state text NOT NULL,to_state text NOT NULL,
 validation_id text REFERENCES activation_contract.document,adoption_id text REFERENCES j1_contract.document,
 actor_id text NOT NULL REFERENCES j1_contract.principal,actor_generation bigint NOT NULL,
 request_key text NOT NULL,fingerprint g2_contract.sha256 NOT NULL,logical_preimage jsonb NOT NULL,
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.target,
 UNIQUE(target_kind,target_id,target_version,realm_id,to_revision),
 UNIQUE(target_kind,target_id,target_version,realm_id,request_key)
);
CREATE TRIGGER lifecycle_type BEFORE INSERT ON activation_contract.lifecycle_transition FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('transition_id','Activation.VersionLifecycleTransition');
CREATE TRIGGER immutable_lifecycle_transition BEFORE UPDATE ON activation_contract.lifecycle_transition FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.head (
 target_kind text NOT NULL,target_id text NOT NULL,realm_id text NOT NULL,
 target_version text, revision bigint NOT NULL DEFAULT 0 CHECK(revision>=0),
 state text NOT NULL DEFAULT 'inactive' CHECK(state IN ('inactive','active','suspended')),
 PRIMARY KEY(target_kind,target_id,realm_id),
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.version_lifecycle,
 CHECK((state='inactive')=(target_version IS NULL))
);
CREATE TABLE activation_contract.transition (
 transition_id text PRIMARY KEY REFERENCES activation_contract.document,
 target_kind text NOT NULL,target_id text NOT NULL,target_version text NOT NULL,realm_id text NOT NULL,
 source_version text,from_revision bigint NOT NULL,to_revision bigint NOT NULL CHECK(to_revision=from_revision+1),
 from_state text NOT NULL,to_state text NOT NULL,action text NOT NULL CHECK(action IN ('activate','suspend','deactivate')),
 result_version text, lifecycle_revision bigint NOT NULL,
 prerequisite_id text REFERENCES activation_contract.prerequisite,
 replacement_plan_id text, check_id text NOT NULL UNIQUE REFERENCES activation_contract.current_check,
 actor_id text NOT NULL REFERENCES j1_contract.principal,actor_generation bigint NOT NULL,
 request_key text NOT NULL,fingerprint g2_contract.sha256 NOT NULL,logical_preimage jsonb NOT NULL,
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.target,
 UNIQUE(target_kind,target_id,realm_id,to_revision),UNIQUE(target_kind,target_id,realm_id,request_key)
);
CREATE TRIGGER transition_type BEFORE INSERT ON activation_contract.transition FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('transition_id','Activation.ActivationTransition');
CREATE TRIGGER immutable_transition BEFORE UPDATE ON activation_contract.transition FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE FUNCTION activation_contract.check_head_cas() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='INSERT' THEN
  IF NEW.state<>'inactive' OR NEW.revision<>0 OR NEW.target_version IS NOT NULL THEN RAISE EXCEPTION 'initial serving pointer must be inactive'; END IF;
 ELSE
  IF ROW(NEW.target_kind,NEW.target_id,NEW.realm_id) IS DISTINCT FROM ROW(OLD.target_kind,OLD.target_id,OLD.realm_id)
   OR NEW.revision<>OLD.revision+1 OR NOT EXISTS
   (SELECT 1 FROM activation_contract.transition t WHERE t.target_kind=NEW.target_kind AND t.target_id=NEW.target_id
    AND t.realm_id=NEW.realm_id AND t.source_version IS NOT DISTINCT FROM OLD.target_version
    AND t.result_version IS NOT DISTINCT FROM NEW.target_version AND t.from_revision=OLD.revision
    AND t.to_revision=NEW.revision AND t.from_state=OLD.state AND t.to_state=NEW.state)
  THEN RAISE EXCEPTION 'pointer requires exact source/result transition and CAS'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER head_cas BEFORE INSERT OR UPDATE ON activation_contract.head FOR EACH ROW EXECUTE FUNCTION activation_contract.check_head_cas();
CREATE FUNCTION activation_contract.check_lifecycle_cas() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='INSERT' THEN
  IF NEW.state<>'candidate' OR NEW.revision<>0 OR NEW.validation_id IS NOT NULL OR NEW.adoption_id IS NOT NULL THEN RAISE EXCEPTION 'initial version is candidate'; END IF;
 ELSE
  IF ROW(NEW.target_kind,NEW.target_id,NEW.target_version,NEW.realm_id) IS DISTINCT FROM ROW(OLD.target_kind,OLD.target_id,OLD.target_version,OLD.realm_id)
   OR OLD.state='retired' OR NEW.revision<>OLD.revision+1 OR NOT EXISTS
   (SELECT 1 FROM activation_contract.lifecycle_transition t WHERE (t.target_kind,t.target_id,t.target_version,t.realm_id)=(NEW.target_kind,NEW.target_id,NEW.target_version,NEW.realm_id)
    AND t.from_revision=OLD.revision AND t.to_revision=NEW.revision AND t.from_state=OLD.state AND t.to_state=NEW.state
    AND t.validation_id IS NOT DISTINCT FROM NEW.validation_id AND t.adoption_id IS NOT DISTINCT FROM NEW.adoption_id)
  THEN RAISE EXCEPTION 'version lifecycle requires own exact immutable transition'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lifecycle_cas BEFORE INSERT OR UPDATE ON activation_contract.version_lifecycle FOR EACH ROW EXECUTE FUNCTION activation_contract.check_lifecycle_cas();
ALTER TABLE activation_contract.current_scope ADD COLUMN control_mutation_id text NOT NULL;
ALTER TABLE activation_contract.current_scope ADD FOREIGN KEY(scope_id,control_mutation_id)
 REFERENCES j1_contract.control_intent(scope_id,mutation_id);
-- Full table/body equality and registration completeness are required before this
-- function. This function is invoked within G5 T3 on the SAME pinned controller
-- session after fresh direct ready-head checks, before mirrors/interlock finalize
-- in the SAME SQL transaction. The control mutation ID below is that exact intent.
-- Necessary relational activation guards; outer controller also verifies exact
-- PPJ-1 fingerprint, current decision scopes/signers, all references and G5 proof.
CREATE FUNCTION activation_contract.assert_ready(k text,ident text,ver text,realm text,aid text,agen bigint,prereq text,chk text) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog,activation_contract AS $$
DECLARE t activation_contract.target%ROWTYPE;p activation_contract.prerequisite%ROWTYPE;c activation_contract.current_check%ROWTYPE;
 adopt jsonb;desired text:='active';row_scope record;
BEGIN
 SELECT * INTO t FROM activation_contract.target WHERE target_kind=k AND target_id=ident AND target_version=ver AND realm_id=realm;
 IF desired IN ('adopted','active') THEN
  SELECT * INTO p FROM activation_contract.prerequisite WHERE prerequisite_id=prereq;
  IF p.target_kind IS DISTINCT FROM k OR p.target_id IS DISTINCT FROM ident OR p.target_version IS DISTINCT FROM ver OR p.realm_id IS DISTINCT FROM realm
   OR NOT(p.valid_from<=clock_timestamp() AND clock_timestamp()<p.expires_at) THEN RAISE EXCEPTION 'scoped current prerequisites absent'; END IF;
  SELECT body INTO adopt FROM j1_contract.document WHERE document_id=p.adoption_id AND record_type='J1.AdoptionDecision';
  IF (adopt->>'decision'='adopt' AND adopt->>'artifact_digest'=t.target_digest AND (adopt->>'expires_at')::timestamptz>clock_timestamp()
   AND EXISTS(SELECT 1 FROM j1_contract.principal ap WHERE ap.principal_id=adopt->>'owner_id' AND ap.state='active' AND ap.generation=(adopt->>'owner_generation')::bigint)) IS NOT TRUE
  THEN RAISE EXCEPTION 'actual current exact adoption absent'; END IF;
 END IF;
 IF desired='active' THEN
  SELECT * INTO c FROM activation_contract.current_check WHERE check_id=chk;
  IF c.target_kind IS DISTINCT FROM k OR c.target_id IS DISTINCT FROM ident OR c.target_version IS DISTINCT FROM ver OR c.realm_id IS DISTINCT FROM realm
   OR c.actor_id IS DISTINCT FROM aid OR c.actor_generation IS DISTINCT FROM agen OR c.operation IS DISTINCT FROM 'activate'
   OR NOT(c.checked_at<=clock_timestamp() AND clock_timestamp()<c.expires_at)
   OR EXISTS(SELECT 1 FROM activation_contract.transition WHERE check_id=chk)
  THEN RAISE EXCEPTION 'fresh one-use current authority absent'; END IF;
  IF NOT EXISTS(SELECT 1 FROM j1_contract.recovery_incarnation r WHERE r.deployment_id=c.deployment_id AND r.active_incarnation=c.incarnation)
  THEN RAISE EXCEPTION 'wrong current deployment'; END IF;
  -- A containing G5 global denial may remain while this exact multi-scope
  -- activation finalizes. This function never clears that denial; only the
  -- enclosing controller's complete-coverage T3 protocol may reopen service.
  IF NOT EXISTS(SELECT 1 FROM j1_contract.principal cp WHERE cp.principal_id=p.continuity_owner_id AND cp.generation=p.continuity_owner_generation AND cp.state='active') THEN RAISE EXCEPTION 'continuity owner absent'; END IF;
  IF NOT EXISTS(SELECT 1 FROM j1_contract.reliance_decision r WHERE r.decision_id=p.engineering_decision_id AND r.stage='D-ENG' AND r.decision='allow' AND r.expires_at>clock_timestamp())
   OR (p.mode='bounded_experiment' AND NOT EXISTS(SELECT 1 FROM j1_contract.reliance_decision r WHERE r.decision_id=p.experiment_decision_id AND r.stage='D-EXPERIMENT' AND r.decision='allow' AND r.expires_at>clock_timestamp()))
   OR (p.mode='general_service' AND NOT EXISTS(SELECT 1 FROM j1_contract.reliance_decision r WHERE r.decision_id=p.launch_decision_id AND r.stage='D-LAUNCH' AND r.decision='allow' AND r.expires_at>clock_timestamp()))
  THEN RAISE EXCEPTION 'mode-specific current decision missing'; END IF;
  -- Exact set equality: every target profile, no foreign/omitted installation.
  IF EXISTS(
   (SELECT ps.profile_id,ps.version FROM activation_contract.production_profile ps WHERE k='production_profile' AND ps.profile_id=ident AND ps.version=ver
    UNION SELECT bp.profile_id,bp.profile_version FROM activation_contract.binding_profile bp WHERE k='product_policy' AND bp.binding_id=t.binding_id)
   EXCEPT (SELECT i.profile_id,i.profile_version FROM activation_contract.prerequisite_installation pi JOIN activation_contract.production_installation i USING(installation_id) WHERE pi.prerequisite_id=prereq AND i.realm_id=realm AND i.incarnation=c.incarnation))
   OR EXISTS(
    (SELECT i.profile_id,i.profile_version FROM activation_contract.prerequisite_installation pi JOIN activation_contract.production_installation i USING(installation_id) WHERE pi.prerequisite_id=prereq)
    EXCEPT (SELECT ps.profile_id,ps.version FROM activation_contract.production_profile ps WHERE k='production_profile' AND ps.profile_id=ident AND ps.version=ver
     UNION SELECT bp.profile_id,bp.profile_version FROM activation_contract.binding_profile bp WHERE k='product_policy' AND bp.binding_id=t.binding_id))
   OR NOT EXISTS(SELECT 1 FROM activation_contract.prerequisite_installation WHERE prerequisite_id=prereq)
  THEN RAISE EXCEPTION 'production installation coverage mismatch'; END IF;
  IF EXISTS(SELECT 1 FROM activation_contract.prerequisite_installation pi JOIN activation_contract.production_installation i USING(installation_id)
    JOIN activation_contract.production_profile pp ON (pp.profile_id,pp.version)=(i.profile_id,i.profile_version)
    LEFT JOIN j1_contract.reliance_decision r ON r.decision_id=i.engineering_decision_id
    WHERE pi.prerequisite_id=prereq AND (pp.expires_at<=clock_timestamp() OR r.stage IS DISTINCT FROM 'D-ENG' OR r.decision IS DISTINCT FROM 'allow' OR r.expires_at<=clock_timestamp()))
  THEN RAISE EXCEPTION 'expired profile or installation decision'; END IF;
  IF NOT EXISTS(SELECT 1 FROM activation_contract.prerequisite_budget WHERE prerequisite_id=prereq) THEN RAISE EXCEPTION 'original budgets absent'; END IF;
  IF k='product_policy' THEN
   IF NOT EXISTS(SELECT 1 FROM activation_contract.product_policy pp JOIN activation_contract.policy_binding pb ON pb.policy_id=pp.policy_id AND pb.policy_version=pp.version
    JOIN j1_contract.offer o ON o.offer_id=pb.offer_id AND o.version=pb.offer_version
    WHERE pb.binding_id=t.binding_id AND pb.mode=p.mode AND pb.adoption_id=p.adoption_id AND o.terms_digest=pb.terms_digest
      AND pp.effective_not_before<=clock_timestamp() AND o.valid_from<=clock_timestamp() AND clock_timestamp()<o.expires_at)
   THEN RAISE EXCEPTION 'policy/offer/mode binding unavailable'; END IF;
   IF EXISTS(SELECT 1 FROM activation_contract.binding_profile bp LEFT JOIN activation_contract.head ph
    ON ph.target_kind='production_profile' AND ph.target_id=bp.profile_id AND ph.target_version=bp.profile_version AND ph.realm_id=realm
    WHERE bp.binding_id=t.binding_id AND ph.state IS DISTINCT FROM 'active') THEN RAISE EXCEPTION 'dependent production profile inactive'; END IF;
  END IF;
  -- The outer controller already holds deployment then sorted control locks.
  -- Rechecking them here does not grant G5 authority or acquire another session.
  FOR row_scope IN SELECT cs.*,sc.policy_epoch AS actual_epoch,m.witness_revision AS actual_revision,m.pending,ci.phase
    FROM activation_contract.current_scope cs JOIN g2_contract.control_scope sc USING(scope_id)
    JOIN j1_contract.control_mirror m USING(scope_id)
    JOIN j1_contract.control_intent ci ON ci.scope_id=cs.scope_id AND ci.mutation_id=cs.control_mutation_id
    WHERE cs.check_id=chk ORDER BY cs.scope_id FOR UPDATE OF sc LOOP
   IF row_scope.policy_epoch<>row_scope.actual_epoch OR row_scope.witness_revision<>row_scope.actual_revision
    OR NOT row_scope.pending OR row_scope.phase<>'DB_finalize' THEN RAISE EXCEPTION 'activation outside exact G5 finalize intent'; END IF;
  END LOOP;
  IF NOT EXISTS(SELECT 1 FROM activation_contract.current_scope WHERE check_id=chk) THEN RAISE EXCEPTION 'empty current vector'; END IF;
  IF EXISTS((SELECT ps.scope_id FROM activation_contract.profile_scope ps JOIN activation_contract.prerequisite_installation pi ON pi.prerequisite_id=prereq
    JOIN activation_contract.production_installation i ON i.installation_id=pi.installation_id AND i.profile_id=ps.profile_id AND i.profile_version=ps.profile_version)
    EXCEPT SELECT scope_id FROM activation_contract.current_scope WHERE check_id=chk)
   OR EXISTS((SELECT scope_id FROM activation_contract.current_scope WHERE check_id=chk)
    EXCEPT SELECT ps.scope_id FROM activation_contract.profile_scope ps JOIN activation_contract.prerequisite_installation pi ON pi.prerequisite_id=prereq
     JOIN activation_contract.production_installation i ON i.installation_id=pi.installation_id AND i.profile_id=ps.profile_id AND i.profile_version=ps.profile_version)
  THEN RAISE EXCEPTION 'current vector coverage mismatch'; END IF;
 END IF;
END $$;
CREATE FUNCTION activation_contract.target_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE actual_digest text;
BEGIN
 IF NEW.target_kind='production_profile' THEN
  SELECT digest INTO actual_digest FROM activation_contract.production_profile WHERE profile_id=NEW.target_id AND version=NEW.target_version AND realm_id=NEW.realm_id;
 ELSE
  SELECT policy_digest INTO actual_digest FROM activation_contract.policy_binding WHERE binding_id=NEW.binding_id AND policy_id=NEW.target_id AND policy_version=NEW.target_version AND realm_id=NEW.realm_id;
  IF NEW.target_version !~ '^[1-9][0-9]*$' THEN RAISE EXCEPTION 'policy version must be canonical positive integer'; END IF;
 END IF;
 IF actual_digest IS DISTINCT FROM NEW.target_digest THEN RAISE EXCEPTION 'target digest mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER target_digest BEFORE INSERT ON activation_contract.target FOR EACH ROW EXECUTE FUNCTION activation_contract.target_identity();
-- Replace only the exact legacy metadata discriminator, preserving all other
-- credential/principal/generation/FK guards and old closed schema unchanged.
DROP TRIGGER type_credential_metadata_id ON j1_contract.credential;
CREATE FUNCTION activation_contract.credential_metadata_dispatch() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE; catalog j1_contract.schema_catalog%ROWTYPE;
BEGIN
 SELECT * INTO d FROM j1_contract.document WHERE document_id=NEW.metadata_id;
 IF d.record_type NOT IN ('G3.CredentialMetadata','Platform.CredentialMetadata') OR d.record_type IS NULL THEN RAISE EXCEPTION 'unknown credential metadata type'; END IF;
 SELECT * INTO catalog FROM j1_contract.schema_catalog WHERE record_type=d.record_type;
 IF catalog.schema_uri IS DISTINCT FROM d.schema_uri THEN RAISE EXCEPTION 'credential schema mismatch'; END IF;
 IF ROW(d.body->>'credential_id',d.body->>'principal_id',d.body->>'tenant_id',d.body->>'kind',d.body->>'state',
 (d.body->>'principal_generation')::bigint,(d.body->>'tenant_generation')::bigint,(d.body->>'expires_at')::timestamptz)
 IS DISTINCT FROM ROW(NEW.credential_id,NEW.principal_id,NEW.tenant_id,NEW.kind,NEW.state,NEW.principal_generation,NEW.tenant_generation,NEW.expires_at)
 OR d.tenant_id IS DISTINCT FROM NEW.tenant_id OR d.body->'secret_material' IS DISTINCT FROM 'null'::jsonb
 THEN RAISE EXCEPTION 'credential metadata projection mismatch'; END IF;
 IF d.record_type='G3.CredentialMetadata' AND EXISTS(SELECT 1 FROM jsonb_array_elements_text(d.body->'scopes') s WHERE s LIKE 'platform.%') THEN RAISE EXCEPTION 'legacy credential schema cannot carry platform scopes'; END IF;
 IF NEW.kind='api_key' AND EXISTS(SELECT 1 FROM jsonb_array_elements_text(d.body->'scopes') s WHERE s IN ('platform.preferences.read','platform.preferences.write')) THEN RAISE EXCEPTION 'private platform scope cannot be API delegated'; END IF;
 IF d.record_type='Platform.CredentialMetadata' AND NOT EXISTS(SELECT 1 FROM j1_contract.membership m WHERE m.membership_id=NEW.membership_id AND m.tenant_id=NEW.tenant_id AND m.principal_id=NEW.principal_id AND m.role='tenant_owner' AND m.state='active') THEN RAISE EXCEPTION 'platform credential requires current owner membership'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER type_credential_metadata_id BEFORE INSERT OR UPDATE ON j1_contract.credential FOR EACH ROW EXECUTE FUNCTION activation_contract.credential_metadata_dispatch();
DO $$ DECLARE n text; BEGIN
 FOREACH n IN ARRAY ARRAY['schema_catalog','profile_scope','profile_evidence','binding_profile','target','prerequisite','prerequisite_installation','prerequisite_budget','current_check','current_scope'] LOOP
  EXECUTE format('CREATE TRIGGER immutable_row BEFORE UPDATE ON activation_contract.%I FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update()',n);
 END LOOP;
END $$;
REVOKE ALL ON SCHEMA activation_contract FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA activation_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA activation_contract FROM PUBLIC;
-- No grant and no actual registration call are made. Final packet installation
-- must pass its exact three schema digests to install_catalog once under migration
-- identity. Repeat/conflicting registration fails rather than silently upserting.
-- Current semantic owner checks, complete schema dispatch, adoption scope/signers,
-- every referenced reliance decision's full current G3/F1/G5 predicates, current
-- budgets and authentic installation observations remain mandatory controller
-- checks, not claims proved by existence of these relational records.
-- Root policy documents: closed catalog, exact native policy identity and typed
-- edges. No all-purpose policy JSON or dangling reference becomes active.
CREATE TABLE activation_contract.policy_document (
 record_type text NOT NULL REFERENCES activation_contract.schema_catalog,
 policy_id text NOT NULL, version bigint NOT NULL CHECK(version BETWEEN 1 AND 9007199254740991),
 digest g2_contract.sha256 NOT NULL, document_id text NOT NULL UNIQUE REFERENCES activation_contract.document,
 PRIMARY KEY(record_type,policy_id,version), UNIQUE(record_type,policy_id,version,digest),
 CHECK(record_type='Product.ProductPolicy' OR record_type IN ('Policy.LossPolicy','Policy.YieldPolicy','Policy.UncertaintyPolicy','Policy.ExperimentEnvelope','Policy.WorkBudget','Policy.CashBudget','Policy.UsageBudget','Policy.SupportPolicy','Policy.CompatibilityPolicy','Policy.RefundPolicy'))
);
CREATE FUNCTION activation_contract.policy_document_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d activation_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO d FROM activation_contract.document WHERE document_id=NEW.document_id;
 IF ROW(d.record_type,d.body->>'policy_id',(d.body->>'version')::bigint,d.body->>'document_digest')
 IS DISTINCT FROM ROW(NEW.record_type,NEW.policy_id,NEW.version,NEW.digest)
 THEN RAISE EXCEPTION 'policy document identity/digest mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER policy_document_identity BEFORE INSERT ON activation_contract.policy_document FOR EACH ROW EXECUTE FUNCTION activation_contract.policy_document_identity();
CREATE TRIGGER immutable_policy_document BEFORE UPDATE ON activation_contract.policy_document FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.policy_edge (
 owner_type text NOT NULL, owner_id text NOT NULL, owner_version bigint NOT NULL,
 field_path text[] NOT NULL,
 target_type text NOT NULL,target_id text NOT NULL,target_version bigint NOT NULL,target_digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(owner_type,owner_id,owner_version,field_path),
 FOREIGN KEY(owner_type,owner_id,owner_version) REFERENCES activation_contract.policy_document,
 FOREIGN KEY(target_type,target_id,target_version,target_digest) REFERENCES activation_contract.policy_document(record_type,policy_id,version,digest)
);
CREATE FUNCTION activation_contract.check_policy_edge() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE b jsonb; r jsonb; expected_type text; path text;
BEGIN
 SELECT d.body INTO b FROM activation_contract.policy_document p JOIN activation_contract.document d ON d.document_id=p.document_id
 WHERE p.record_type=NEW.owner_type AND p.policy_id=NEW.owner_id AND p.version=NEW.owner_version;
 path:=array_to_string(NEW.field_path,'.');
 IF NEW.owner_type='Product.ProductPolicy' THEN
  expected_type:=CASE path WHEN 'refund_policy_ref' THEN 'Policy.RefundPolicy' WHEN 'support_policy_ref' THEN 'Policy.SupportPolicy'
   WHEN 'compatibility_policy_ref' THEN 'Policy.CompatibilityPolicy' WHEN 'quality.loss_policy_ref' THEN 'Policy.LossPolicy'
   WHEN 'quality.yield_policy_ref' THEN 'Policy.YieldPolicy' WHEN 'experiment_envelope_ref' THEN 'Policy.ExperimentEnvelope'
   WHEN 'work_budget_ref' THEN 'Policy.WorkBudget' WHEN 'cash_budget_ref' THEN 'Policy.CashBudget'
   WHEN 'usage_budget_ref' THEN 'Policy.UsageBudget' WHEN 'uncertainty_policy_ref' THEN 'Policy.UncertaintyPolicy' END;
 ELSIF NEW.owner_type='Policy.CompatibilityPolicy' AND path='maintenance_budget_ref' THEN expected_type:='Policy.WorkBudget'; END IF;
 r:=b#>NEW.field_path;
 IF expected_type IS NULL OR expected_type IS DISTINCT FROM NEW.target_type OR ROW(r->>'id',(r->>'version')::bigint,r->>'sha256')
 IS DISTINCT FROM ROW(NEW.target_id,NEW.target_version,NEW.target_digest) THEN RAISE EXCEPTION 'policy edge type/body mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER policy_edge_type BEFORE INSERT ON activation_contract.policy_edge FOR EACH ROW EXECUTE FUNCTION activation_contract.check_policy_edge();
CREATE TRIGGER immutable_policy_edge BEFORE UPDATE ON activation_contract.policy_edge FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE FUNCTION activation_contract.assert_policy_closure(p_id text,p_version text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE rootdoc activation_contract.policy_document%ROWTYPE; comp activation_contract.policy_edge%ROWTYPE;
BEGIN
 SELECT * INTO rootdoc FROM activation_contract.policy_document WHERE record_type='Product.ProductPolicy' AND policy_id=p_id AND version::text=p_version;
 IF rootdoc.document_id IS NULL OR NOT EXISTS(SELECT 1 FROM activation_contract.product_policy p WHERE p.policy_id=p_id AND p.version=p_version AND p.digest=rootdoc.digest AND p.document_id=rootdoc.document_id)
 THEN RAISE EXCEPTION 'typed root policy projection absent'; END IF;
 IF (SELECT count(*) FROM activation_contract.policy_edge WHERE owner_type='Product.ProductPolicy' AND owner_id=p_id AND owner_version::text=p_version)<>10
 THEN RAISE EXCEPTION 'policy reference graph incomplete'; END IF;
 SELECT * INTO comp FROM activation_contract.policy_edge WHERE owner_type='Product.ProductPolicy' AND owner_id=p_id AND owner_version::text=p_version AND field_path=ARRAY['compatibility_policy_ref'];
 IF NOT EXISTS(SELECT 1 FROM activation_contract.policy_edge WHERE owner_type='Policy.CompatibilityPolicy' AND owner_id=comp.target_id AND owner_version=comp.target_version AND field_path=ARRAY['maintenance_budget_ref'])
 THEN RAISE EXCEPTION 'compatibility maintenance budget absent'; END IF;
END $$;
CREATE FUNCTION activation_contract.active_policy_closure() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.state='active' AND NEW.target_kind='product_policy' THEN PERFORM activation_contract.assert_policy_closure(NEW.target_id,NEW.target_version); END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER active_policy_graph BEFORE INSERT OR UPDATE ON activation_contract.head FOR EACH ROW EXECUTE FUNCTION activation_contract.active_policy_closure();
REVOKE ALL ON ALL TABLES IN SCHEMA activation_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA activation_contract FROM PUBLIC;

-- ARCH-02: subscription/offer bindings survive a pointer change. Every purchase
-- creator locks the relevant activation heads before assent/subscription writes.
CREATE TABLE activation_contract.replacement_plan (
 plan_id text PRIMARY KEY REFERENCES activation_contract.document,
 target_kind text NOT NULL,target_id text NOT NULL,target_version text NOT NULL,realm_id text NOT NULL,
 source_version text,expected_revision bigint NOT NULL,binding_count bigint NOT NULL CHECK(binding_count>=0),
 binding_set_digest g2_contract.sha256 NOT NULL,
 owner_id text NOT NULL REFERENCES j1_contract.principal,owner_generation bigint NOT NULL,
 expires_at timestamptz NOT NULL,
 FOREIGN KEY(target_kind,target_id,target_version,realm_id) REFERENCES activation_contract.target
);
CREATE TRIGGER replacement_type BEFORE INSERT ON activation_contract.replacement_plan FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('plan_id','Activation.ReplacementPlan');
CREATE TRIGGER immutable_replacement BEFORE UPDATE ON activation_contract.replacement_plan FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TABLE activation_contract.replacement_binding (
 plan_id text NOT NULL REFERENCES activation_contract.replacement_plan,
 subscription_id text NOT NULL,tenant_id text NOT NULL,
 original_binding_id text NOT NULL REFERENCES activation_contract.policy_binding,
 original_offer_id text NOT NULL,original_offer_version text NOT NULL,
 disposition text NOT NULL CHECK(disposition IN ('compatible','withdrawn')),
 evidence_id text NOT NULL REFERENCES activation_contract.document,
 compatibility_evidence_ref jsonb,withdrawal_work_id text REFERENCES j1_contract.work_item,
 PRIMARY KEY(plan_id,subscription_id),
 FOREIGN KEY(subscription_id,tenant_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id),
 FOREIGN KEY(original_offer_id,original_offer_version) REFERENCES j1_contract.offer,
 CHECK((disposition='compatible' AND compatibility_evidence_ref IS NOT NULL AND withdrawal_work_id IS NULL)
   OR(disposition='withdrawn' AND compatibility_evidence_ref IS NULL AND withdrawal_work_id IS NOT NULL))
);
CREATE TRIGGER replacement_binding_type BEFORE INSERT ON activation_contract.replacement_binding FOR EACH ROW EXECUTE FUNCTION activation_contract.typed_ref('evidence_id','Activation.ReplacementBinding');
CREATE TRIGGER immutable_replacement_binding BEFORE UPDATE ON activation_contract.replacement_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE activation_contract.transition ADD FOREIGN KEY(replacement_plan_id) REFERENCES activation_contract.replacement_plan;
CREATE TABLE activation_contract.service_binding_gate (
 subscription_id text NOT NULL REFERENCES g2_contract.subscription,
 target_kind text NOT NULL,target_id text NOT NULL,realm_id text NOT NULL,
 serving_version text NOT NULL,plan_id text NOT NULL,
 disposition text NOT NULL CHECK(disposition IN ('compatible','withdrawn')),
 PRIMARY KEY(subscription_id,target_kind,target_id,realm_id),
 FOREIGN KEY(plan_id,subscription_id) REFERENCES activation_contract.replacement_binding,
 FOREIGN KEY(target_kind,target_id,serving_version,realm_id) REFERENCES activation_contract.target
);
CREATE FUNCTION activation_contract.affected_subscriptions(k text,ident text,realm text)
RETURNS TABLE(subscription_id text,tenant_id text,binding_id text,offer_id text,offer_version text)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT s.subscription_id::text,s.tenant_id::text,pb.binding_id,pb.offer_id,pb.offer_version
 FROM g2_contract.subscription s JOIN j1_contract.assent a ON a.assent_id=s.assent_id AND a.tenant_id=s.tenant_id
 JOIN activation_contract.policy_binding pb ON pb.offer_id=a.offer_id AND pb.offer_version=a.offer_version
 WHERE pb.realm_id=realm AND ((k='product_policy' AND pb.policy_id=ident)
 OR(k='production_profile' AND EXISTS(SELECT 1 FROM activation_contract.binding_profile bp WHERE bp.binding_id=pb.binding_id AND bp.profile_id=ident)))
$$;
CREATE FUNCTION activation_contract.apply_replacement(plan text,k text,ident text,ver text,realm text,source text,rev bigint) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE p activation_contract.replacement_plan%ROWTYPE;r record;
BEGIN
 SELECT * INTO p FROM activation_contract.replacement_plan WHERE plan_id=plan;
 IF p.target_kind IS DISTINCT FROM k OR p.target_id IS DISTINCT FROM ident OR p.target_version IS DISTINCT FROM ver
  OR p.realm_id IS DISTINCT FROM realm OR p.source_version IS DISTINCT FROM source OR p.expected_revision IS DISTINCT FROM rev
  OR p.expires_at<=clock_timestamp() OR NOT EXISTS(SELECT 1 FROM j1_contract.principal a WHERE a.principal_id=p.owner_id AND a.generation=p.owner_generation AND a.state='active')
 THEN RAISE EXCEPTION 'replacement plan target/source/current owner mismatch'; END IF;
 -- Global/control/head locks are already held; purchases obey the same head-first
 -- lock order, then sorted affected subscriptions, so the census cannot race.
 FOR r IN SELECT a.subscription_id FROM activation_contract.affected_subscriptions(k,ident,realm) a ORDER BY a.subscription_id LOOP
  PERFORM 1 FROM g2_contract.subscription WHERE subscription_id=r.subscription_id FOR UPDATE;
 END LOOP;
 IF (SELECT count(*) FROM activation_contract.replacement_binding WHERE plan_id=plan)<>p.binding_count
 OR EXISTS((SELECT subscription_id,tenant_id,binding_id,offer_id,offer_version FROM activation_contract.affected_subscriptions(k,ident,realm))
  EXCEPT SELECT subscription_id,tenant_id,original_binding_id,original_offer_id,original_offer_version FROM activation_contract.replacement_binding WHERE plan_id=plan)
 OR EXISTS((SELECT subscription_id,tenant_id,original_binding_id,original_offer_id,original_offer_version FROM activation_contract.replacement_binding WHERE plan_id=plan)
  EXCEPT SELECT subscription_id,tenant_id,binding_id,offer_id,offer_version FROM activation_contract.affected_subscriptions(k,ident,realm))
 THEN RAISE EXCEPTION 'affected subscription/offer set changed'; END IF;
 -- Trusted controller additionally recomputes binding_set_digest, validates exact
 -- reviewed compatibility proof OR actual upstream owed work for each withdrawn
 -- row, current source/recipient/retention rights, and no unresolved mapping.
 INSERT INTO activation_contract.service_binding_gate(subscription_id,target_kind,target_id,realm_id,serving_version,plan_id,disposition)
 SELECT subscription_id,k,ident,realm,ver,plan,disposition FROM activation_contract.replacement_binding WHERE plan_id=plan
 ON CONFLICT(subscription_id,target_kind,target_id,realm_id) DO UPDATE
 SET serving_version=excluded.serving_version,plan_id=excluded.plan_id,disposition=excluded.disposition;
END $$;
CREATE FUNCTION activation_contract.advance_lifecycle(p_transition_id text) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE b jsonb;l activation_contract.version_lifecycle%ROWTYPE;prior activation_contract.lifecycle_transition%ROWTYPE;
 k text;ident text;ver text;realm text;desired text;aid text;agen bigint;expected bigint;fp text;req text;preimage jsonb;
 validation text;adoption text;d jsonb;t activation_contract.target%ROWTYPE;
BEGIN
 SELECT body INTO b FROM activation_contract.document WHERE document_id=p_transition_id AND record_type='Activation.VersionLifecycleTransition';
 IF b IS NULL THEN RAISE EXCEPTION 'typed lifecycle request missing'; END IF;
 k:=b->>'target_kind';ident:=b#>>'{target_ref,id}';ver:=b#>>'{target_ref,version}';realm:=b->>'deployment_realm_id';
 aid:=b->>'actor_id';agen:=(b->>'actor_generation')::bigint;expected:=(b->>'expected_lifecycle_revision')::bigint;
 desired:=b->>'to_state';fp:=b->>'request_fingerprint';req:=b->>'request_key';
 validation:=b->>'validation_evidence_id';adoption:=b->>'adoption_decision_id';
 preimage:=jsonb_build_object('codec','activation-lifecycle/1','target_kind',k,'target_ref',b->'target_ref','deployment_realm_id',realm,
 'expected_lifecycle_revision',expected,'from_state',b->'from_state','to_state',desired,'validation_evidence_id',b->'validation_evidence_id',
 'adoption_decision_id',b->'adoption_decision_id','actor_id',aid,'actor_generation',agen,'request_key',req);
 IF NOT EXISTS(SELECT 1 FROM j1_contract.principal WHERE principal_id=aid AND generation=agen AND state='active') THEN RAISE EXCEPTION 'current actor mismatch'; END IF;
 SELECT * INTO t FROM activation_contract.target WHERE (target_kind,target_id,target_version,realm_id)=(k,ident,ver,realm);
 IF t.target_digest IS DISTINCT FROM COALESCE(b#>>'{target_ref,digest}',b#>>'{target_ref,sha256}') THEN RAISE EXCEPTION 'target digest mismatch'; END IF;
 PERFORM 1 FROM activation_contract.head WHERE (target_kind,target_id,realm_id)=(k,ident,realm) FOR UPDATE;
 SELECT * INTO l FROM activation_contract.version_lifecycle WHERE (target_kind,target_id,target_version,realm_id)=(k,ident,ver,realm) FOR UPDATE;
 SELECT * INTO prior FROM activation_contract.lifecycle_transition WHERE (target_kind,target_id,target_version,realm_id,request_key)=(k,ident,ver,realm,req);
 IF prior.transition_id IS NOT NULL THEN
  IF prior.fingerprint IS DISTINCT FROM fp OR prior.logical_preimage IS DISTINCT FROM preimage THEN RAISE EXCEPTION 'logical lifecycle conflict'; END IF;
  IF l.revision IS DISTINCT FROM prior.to_revision OR l.state IS DISTINCT FROM prior.to_state THEN RAISE EXCEPTION 'completed lifecycle status stale'; END IF;
  RETURN l.revision; -- diagnostic only; outer current retention/actor/use checks still mandatory
 END IF;
 IF l.revision IS DISTINCT FROM expected OR l.state IS DISTINCT FROM b->>'from_state' THEN RAISE EXCEPTION 'own version lifecycle CAS mismatch'; END IF;
 IF NOT((l.state='candidate' AND desired='validated') OR(l.state='validated' AND desired='adopted') OR(l.state IN ('candidate','validated','adopted') AND desired='retired')) THEN RAISE EXCEPTION 'invalid lifecycle'; END IF;
 IF desired='validated' THEN
  SELECT body INTO d FROM activation_contract.document WHERE document_id=validation AND record_type='Activation.ValidationEvidence';
  IF (d->>'target_kind'=k AND d->'target_ref'=b->'target_ref' AND d->>'deployment_realm_id'=realm AND d->>'verdict'='valid') IS NOT TRUE THEN RAISE EXCEPTION 'exact version validation absent'; END IF;
  adoption:=NULL;
 ELSIF desired='adopted' THEN
  IF validation IS DISTINCT FROM l.validation_id THEN RAISE EXCEPTION 'validation evidence changed'; END IF;
  SELECT body INTO d FROM j1_contract.document WHERE document_id=adoption AND record_type='J1.AdoptionDecision';
  IF (d->>'decision'='adopt' AND d->>'artifact_digest'=t.target_digest AND (d->>'expires_at')::timestamptz>clock_timestamp()
   AND EXISTS(SELECT 1 FROM j1_contract.principal a WHERE a.principal_id=d->>'owner_id' AND a.generation=(d->>'owner_generation')::bigint AND a.state='active')) IS NOT TRUE
  THEN RAISE EXCEPTION 'current exact adoption absent'; END IF;
 ELSE
  IF EXISTS(SELECT 1 FROM activation_contract.head WHERE (target_kind,target_id,realm_id)=(k,ident,realm) AND target_version=ver) THEN RAISE EXCEPTION 'deactivate or replace pointed version before retirement'; END IF;
  IF validation IS DISTINCT FROM l.validation_id OR adoption IS DISTINCT FROM l.adoption_id THEN RAISE EXCEPTION 'retirement evidence identity changed'; END IF;
 END IF;
 INSERT INTO activation_contract.lifecycle_transition VALUES(p_transition_id,k,ident,ver,realm,expected,expected+1,l.state,desired,validation,adoption,aid,agen,req,fp,preimage);
 UPDATE activation_contract.version_lifecycle SET revision=expected+1,state=desired,validation_id=validation,adoption_id=adoption
 WHERE (target_kind,target_id,target_version,realm_id)=(k,ident,ver,realm);
 RETURN expected+1;
END $$;
CREATE FUNCTION activation_contract.advance(p_transition_id text) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE b jsonb;h activation_contract.head%ROWTYPE;l activation_contract.version_lifecycle%ROWTYPE;t activation_contract.target%ROWTYPE;
 c activation_contract.current_check%ROWTYPE;prior activation_contract.transition%ROWTYPE;
 k text;ident text;ver text;realm text;aid text;agen bigint;expected bigint;fp text;req text;preimage jsonb;act text;
 source_digest text;result_state text;result_version text;prereq text;plan text;chk text;r record;
BEGIN
 SELECT body INTO b FROM activation_contract.document WHERE document_id=p_transition_id AND record_type='Activation.ActivationTransition';
 IF b IS NULL THEN RAISE EXCEPTION 'typed pointer request absent'; END IF;
 k:=b->>'target_kind';ident:=b#>>'{target_ref,id}';ver:=b#>>'{target_ref,version}';realm:=b->>'deployment_realm_id';
 aid:=b->>'actor_id';agen:=(b->>'actor_generation')::bigint;expected:=(b->>'expected_active_revision')::bigint;
 fp:=b->>'request_fingerprint';req:=b->>'request_key';act:=b->>'action';prereq:=b->>'prerequisite_id';plan:=b->>'replacement_plan_id';chk:=b->>'current_check_id';
 preimage:=jsonb_build_object('codec','activation-pointer/1','target_kind',k,'target_ref',b->'target_ref','deployment_realm_id',realm,'action',act,
 'expected_active_ref',b->'expected_active_ref','expected_active_state',b->'expected_active_state','expected_active_revision',expected,
 'expected_lifecycle_revision',b->'expected_lifecycle_revision','prerequisite_id',b->'prerequisite_id','replacement_plan_id',b->'replacement_plan_id',
 'actor_id',aid,'actor_generation',agen,'request_key',req);
 IF NOT EXISTS(SELECT 1 FROM j1_contract.principal WHERE principal_id=aid AND generation=agen AND state='active') THEN RAISE EXCEPTION 'current actor mismatch'; END IF;
 SELECT * INTO t FROM activation_contract.target WHERE (target_kind,target_id,target_version,realm_id)=(k,ident,ver,realm);
 IF t.target_id IS NULL OR t.target_digest IS DISTINCT FROM COALESCE(b#>>'{target_ref,digest}',b#>>'{target_ref,sha256}') THEN RAISE EXCEPTION 'exact target mismatch'; END IF;
 SELECT * INTO c FROM activation_contract.current_check WHERE check_id=chk;
 IF (c.target_kind=k AND c.target_id=ident AND c.target_version=ver AND c.realm_id=realm AND c.actor_id=aid AND c.actor_generation=agen
 AND c.operation=act AND c.checked_at<=clock_timestamp() AND clock_timestamp()<c.expires_at
 AND EXISTS(SELECT 1 FROM j1_contract.recovery_incarnation ri WHERE ri.deployment_id=c.deployment_id AND ri.active_incarnation=c.incarnation)) IS NOT TRUE
 THEN RAISE EXCEPTION 'fresh actual current incarnation/operation required'; END IF;
 SELECT * INTO h FROM activation_contract.head WHERE (target_kind,target_id,realm_id)=(k,ident,realm) FOR UPDATE;
 SELECT * INTO l FROM activation_contract.version_lifecycle WHERE (target_kind,target_id,target_version,realm_id)=(k,ident,ver,realm) FOR UPDATE;
 SELECT * INTO prior FROM activation_contract.transition WHERE (target_kind,target_id,realm_id,request_key)=(k,ident,realm,req);
 IF prior.transition_id IS NOT NULL THEN
  IF prior.fingerprint IS DISTINCT FROM fp OR prior.logical_preimage IS DISTINCT FROM preimage THEN RAISE EXCEPTION 'logical activation conflict'; END IF;
  IF h.revision IS DISTINCT FROM prior.to_revision OR h.state IS DISTINCT FROM prior.to_state OR h.target_version IS DISTINCT FROM prior.result_version THEN RAISE EXCEPTION 'completed pointer status stale'; END IF;
  -- Current direct-witness/status-use checks precede this function as well. This
  -- branch never applies replacement plan, finalizes intent or changes counters.
  RETURN h.revision;
 END IF;
 IF h.revision IS DISTINCT FROM expected OR h.state IS DISTINCT FROM b->>'expected_active_state' OR l.revision IS DISTINCT FROM (b->>'expected_lifecycle_revision')::bigint THEN RAISE EXCEPTION 'pointer/version CAS conflict'; END IF;
 IF h.target_version IS NULL THEN
  IF b->'expected_active_ref' IS DISTINCT FROM 'null'::jsonb THEN RAISE EXCEPTION 'expected absent source pointer'; END IF;
 ELSE
  SELECT target_digest INTO source_digest FROM activation_contract.target WHERE (target_kind,target_id,target_version,realm_id)=(k,ident,h.target_version,realm);
  IF (b#>>'{expected_active_ref,id}'=ident AND b#>>'{expected_active_ref,version}'=h.target_version
   AND COALESCE(b#>>'{expected_active_ref,digest}',b#>>'{expected_active_ref,sha256}')=source_digest) IS NOT TRUE THEN RAISE EXCEPTION 'source version/digest mismatch'; END IF;
 END IF;
 IF EXISTS(SELECT 1 FROM activation_contract.transition WHERE check_id=chk) THEN RAISE EXCEPTION 'current check already consumed'; END IF;
 IF act='activate' THEN
  IF l.state IS DISTINCT FROM 'adopted' THEN RAISE EXCEPTION 'target version was not independently adopted'; END IF;
  IF NOT EXISTS(SELECT 1 FROM activation_contract.prerequisite p WHERE p.prerequisite_id=prereq AND p.adoption_id=l.adoption_id) THEN RAISE EXCEPTION 'target own adoption not activation prerequisite'; END IF;
  PERFORM activation_contract.assert_ready(k,ident,ver,realm,aid,agen,prereq,chk);
  -- Required even initial/re-activation: complete zero-member census is explicit.
  PERFORM activation_contract.apply_replacement(plan,k,ident,ver,realm,h.target_version,expected);
  result_state:='active';result_version:=ver;
 ELSE
  IF h.target_version IS DISTINCT FROM ver OR h.state NOT IN ('active','suspended') THEN RAISE EXCEPTION 'suspend/deactivate cannot borrow another version'; END IF;
  IF prereq IS NOT NULL OR plan IS NOT NULL THEN RAISE EXCEPTION 'no new enrollment/remap on deny transition'; END IF;
  result_state:=CASE act WHEN 'suspend' THEN 'suspended' WHEN 'deactivate' THEN 'inactive' END;
  result_version:=CASE act WHEN 'deactivate' THEN NULL ELSE ver END;
  IF result_state IS NULL THEN RAISE EXCEPTION 'unknown pointer action'; END IF;
  FOR r IN SELECT cs.*,m.witness_revision AS actual_revision,m.pending,ci.phase,sc.policy_epoch AS actual_epoch
   FROM activation_contract.current_scope cs JOIN g2_contract.control_scope sc USING(scope_id)
   JOIN j1_contract.control_mirror m USING(scope_id) JOIN j1_contract.control_intent ci ON ci.scope_id=cs.scope_id AND ci.mutation_id=cs.control_mutation_id
   WHERE cs.check_id=chk ORDER BY cs.scope_id FOR UPDATE OF sc LOOP
   IF r.actual_revision<>r.witness_revision OR r.actual_epoch<>r.policy_epoch OR NOT r.pending OR r.phase<>'DB_finalize' THEN RAISE EXCEPTION 'deny transition outside exact G5 finalize'; END IF;
  END LOOP;
  IF NOT EXISTS(SELECT 1 FROM activation_contract.current_scope WHERE check_id=chk) THEN RAISE EXCEPTION 'empty control vector'; END IF;
 END IF;
 INSERT INTO activation_contract.transition VALUES(p_transition_id,k,ident,ver,realm,h.target_version,expected,expected+1,h.state,result_state,act,result_version,l.revision,prereq,plan,chk,aid,agen,req,fp,preimage);
 UPDATE activation_contract.head SET target_version=result_version,state=result_state,revision=expected+1 WHERE (target_kind,target_id,realm_id)=(k,ident,realm);
 RETURN expected+1;
END $$;
REVOKE ALL ON ALL TABLES IN SCHEMA activation_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA activation_contract FROM PUBLIC;
CREATE FUNCTION activation_contract.service_gate_identity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p activation_contract.replacement_plan%ROWTYPE;b activation_contract.replacement_binding%ROWTYPE;
BEGIN
 SELECT * INTO p FROM activation_contract.replacement_plan WHERE plan_id=NEW.plan_id;
 SELECT * INTO b FROM activation_contract.replacement_binding WHERE plan_id=NEW.plan_id AND subscription_id=NEW.subscription_id;
 IF ROW(p.target_kind,p.target_id,p.target_version,p.realm_id,b.disposition)
 IS DISTINCT FROM ROW(NEW.target_kind,NEW.target_id,NEW.serving_version,NEW.realm_id,NEW.disposition)
 THEN RAISE EXCEPTION 'service gate does not match exact reviewed plan/binding'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER service_gate_identity BEFORE INSERT OR UPDATE ON activation_contract.service_binding_gate FOR EACH ROW EXECUTE FUNCTION activation_contract.service_gate_identity();
REVOKE ALL ON ALL TABLES IN SCHEMA activation_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA activation_contract FROM PUBLIC;
