
CREATE TABLE engine_p2.assertion_closure (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, known_from bigint NOT NULL, known_to bigint NOT NULL,
 cause text NOT NULL CHECK(cause IN ('superseded','semantic_retracted','semantic_withdrawn')),
 decision_ref engine_p2.id NOT NULL, PRIMARY KEY(assertion_id,version),
 FOREIGN KEY(assertion_id,version,scope_id,known_from) REFERENCES engine_p2.assertion_version(assertion_id,version,scope_id,known_from),
 FOREIGN KEY(scope_id,known_to) REFERENCES g2_contract.commit_point,
 CHECK(known_to>known_from)
);


CREATE TABLE engine_p2.assertion_dependency (
 assertion_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 parent_kind engine_p2.id NOT NULL, parent_id engine_p2.id NOT NULL,
 parent_version text NOT NULL, -- '' exclusively for actual unversioned identity; body never receives fake version.
 parent_scope g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 role text NOT NULL CHECK(role IN ('value','selection','join','membership','inference','feature','label','model','contrary_evidence','control')),
 dependency_kind text NOT NULL CHECK(dependency_kind IN ('evidence','negative_coverage','mapping','ontology','calibration','policy','publication','projection','identity','other_registered')),
 field_selector engine_p2.id NOT NULL,
 PRIMARY KEY(assertion_id,version,parent_kind,parent_id,parent_version,role,field_selector),
 FOREIGN KEY(assertion_id,version) REFERENCES engine_p2.assertion_version
);


-- Typed parent resolution and same-scope/body equality are checked against exact source schema catalog.
-- A generic FK to a guessed parent body version would violate F1/F2 identity semantics.
CREATE INDEX assertion_reverse ON engine_p2.assertion_dependency(parent_scope,parent_kind,parent_id,parent_version);



-- D202 immutable manifest/decision/support acceptance follows the same g2 commit.
CREATE TABLE engine_p2.accepted_artifact (
 scope_id g2_contract.nonempty NOT NULL,
 kind engine_p2.id NOT NULL, artifact_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 knowledge_sequence bigint NOT NULL,
 PRIMARY KEY(scope_id,kind,artifact_id,version),
 FOREIGN KEY(scope_id,kind,artifact_id,version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 UNIQUE(scope_id,kind,artifact_id,version,knowledge_sequence)
);


CREATE TABLE engine_p2.operation_effect (
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 operation_kind engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 subject_scope g2_contract.nonempty NOT NULL, subject_kind engine_p2.id NOT NULL,
 subject_id engine_p2.id NOT NULL, subject_version engine_p2.id NOT NULL,
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY(root_ledger_id,operation_kind,effect_key),
 UNIQUE(root_ledger_id,operation_kind,effect_key,fingerprint),
 FOREIGN KEY(subject_scope,subject_kind,subject_id,subject_version) REFERENCES engine_p2.artifact_version
);


CREATE TABLE engine_p2.operation_effect_outcome (
 root_ledger_id g2_contract.nonempty NOT NULL, operation_kind engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, outcome_id engine_p2.id NOT NULL,
 outcome_ref jsonb NOT NULL CHECK(jsonb_typeof(outcome_ref)='object'),
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY(root_ledger_id,operation_kind,effect_key,outcome_id),
 FOREIGN KEY(root_ledger_id,operation_kind,effect_key) REFERENCES engine_p2.operation_effect
);


-- Immutable idempotency history; replan registers a new key, never overwrites old subject.
CREATE TABLE engine_p2.commit_group (
 group_id engine_p2.id PRIMARY KEY,
 operation_kind engine_p2.id NOT NULL CHECK(operation_kind='canonical_change'),
 root_ledger_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.root_budget,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 receipt_scope g2_contract.nonempty NOT NULL,
 receipt_kind engine_p2.id NOT NULL CHECK(receipt_kind='CommitGroupReceipt'),
 receipt_id engine_p2.id NOT NULL, receipt_version engine_p2.id NOT NULL,
 accepted_at timestamptz NOT NULL,
 UNIQUE(root_ledger_id,effect_key),
 FOREIGN KEY(root_ledger_id,operation_kind,effect_key,fingerprint) REFERENCES engine_p2.operation_effect(root_ledger_id,operation_kind,effect_key,fingerprint),
 FOREIGN KEY(receipt_scope,receipt_kind,receipt_id,receipt_version) REFERENCES engine_p2.artifact_version,
 UNIQUE(group_id,root_ledger_id)
);


CREATE TABLE engine_p2.commit_group_member (
 group_id engine_p2.id NOT NULL,
 scope_id g2_contract.nonempty NOT NULL, knowledge_sequence bigint NOT NULL,
 job_id g2_contract.nonempty NOT NULL, root_ledger_id g2_contract.nonempty NOT NULL,
 fence bigint NOT NULL CHECK(fence>0),
 participant_effect_key engine_p2.id NOT NULL,
 outbox_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.outbox,
 PRIMARY KEY(group_id,scope_id), UNIQUE(scope_id,knowledge_sequence),
 UNIQUE(group_id,scope_id,knowledge_sequence),
 FOREIGN KEY(group_id,root_ledger_id) REFERENCES engine_p2.commit_group(group_id,root_ledger_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(job_id,scope_id) REFERENCES j1_contract.job(job_id,scope_id),
 FOREIGN KEY(job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id)
);


CREATE TABLE engine_p2.commit_requirement (
 scope_id g2_contract.nonempty NOT NULL, knowledge_sequence bigint NOT NULL,
 required_scope_id g2_contract.nonempty NOT NULL, required_sequence bigint NOT NULL CHECK(required_sequence>0),
 PRIMARY KEY(scope_id,knowledge_sequence,required_scope_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(required_scope_id,required_sequence) REFERENCES g2_contract.commit_point DEFERRABLE INITIALLY DEFERRED
);


CREATE INDEX commit_requirement_target ON engine_p2.commit_requirement(required_scope_id,required_sequence);


-- Exact cumulative prefix frontier: prior prefix + all accepted parents + every
-- member of this atomic group, transitive max per scope. Completeness is writer-validated.
-- All group/member/commit/effect/heads/frontier/outbox writes occur in ONE PG transaction.
CREATE TABLE engine_p2.change_set (
 change_set_id engine_p2.id PRIMARY KEY, scope_id g2_contract.nonempty NOT NULL,
 group_id engine_p2.id NOT NULL,
 knowledge_sequence bigint NOT NULL,
 manifest_kind engine_p2.id NOT NULL CHECK(manifest_kind IN ('ContentManifest','NativeHandlePlan')),
 manifest_id engine_p2.id NOT NULL, manifest_version engine_p2.id NOT NULL,
 manifest_scope g2_contract.nonempty NOT NULL, manifest_knowledge_sequence bigint NOT NULL,
 job_id g2_contract.nonempty NOT NULL, root_ledger_id g2_contract.nonempty NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 proposal_body jsonb NOT NULL CHECK(jsonb_typeof(proposal_body)='object'),
 UNIQUE(scope_id,effect_key),
 FOREIGN KEY(group_id,scope_id,knowledge_sequence) REFERENCES engine_p2.commit_group_member(group_id,scope_id,knowledge_sequence),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point,
 FOREIGN KEY(manifest_scope,manifest_kind,manifest_id,manifest_version,manifest_knowledge_sequence) REFERENCES engine_p2.accepted_artifact(scope_id,kind,artifact_id,version,knowledge_sequence),
 FOREIGN KEY(group_id,manifest_scope,manifest_knowledge_sequence) REFERENCES engine_p2.commit_group_member(group_id,scope_id,knowledge_sequence),
 FOREIGN KEY(job_id,scope_id) REFERENCES j1_contract.job(job_id,scope_id),
 FOREIGN KEY(job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id)
);


CREATE TABLE engine_p2.canonical_head (
 scope_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.control_scope,
 kind engine_p2.id NOT NULL, object_id engine_p2.id NOT NULL,
 version engine_p2.id NOT NULL, knowledge_sequence bigint NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,kind,object_id),
 FOREIGN KEY(scope_id,knowledge_sequence) REFERENCES g2_contract.commit_point
);


-- Canonical logical ref resolution is exact body/segment lookup. This head never owns
-- legacy g2 semantic records; a checked import has one recorded authoritative lane.
CREATE TABLE engine_p2.resolution_view_version (
 scope_id g2_contract.nonempty NOT NULL, view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 plan_kind engine_p2.id NOT NULL CHECK(plan_kind='MembershipPlan'),
 plan_id engine_p2.id NOT NULL, plan_version engine_p2.id NOT NULL, knowledge_sequence bigint NOT NULL,
 policy_ref jsonb NOT NULL CHECK(jsonb_typeof(policy_ref)='object'),
 representative_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_anchor,
 PRIMARY KEY(scope_id,view_id,version),
 FOREIGN KEY(scope_id,plan_kind,plan_id,plan_version,knowledge_sequence) REFERENCES engine_p2.accepted_artifact(scope_id,kind,artifact_id,version,knowledge_sequence)
);
