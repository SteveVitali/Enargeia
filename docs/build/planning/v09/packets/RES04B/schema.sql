
CREATE TABLE engine_p2.repair_run (
 run_id engine_p2.id PRIMARY KEY,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 state_revision bigint NOT NULL CHECK(state_revision>=0),
 last_transition_revision bigint NOT NULL,
 CHECK(last_transition_revision=state_revision),
 job_id g2_contract.nonempty NOT NULL, root_ledger_id g2_contract.nonempty NOT NULL,
 plan_scope g2_contract.nonempty NOT NULL, plan_kind engine_p2.id NOT NULL CHECK(plan_kind='RepairPlan'),
 plan_id engine_p2.id NOT NULL, plan_version engine_p2.id NOT NULL,
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 state text NOT NULL CHECK(state IN ('requested','contained','planning','planned','staging','ready','committed','propagating','completed','blocked_authority','blocked_evidence','deferred_budget','stale','failed','cancelled')),
 containment text NOT NULL CHECK(containment IN ('installed','not_required','pending')),
 frontier_ref jsonb, processed_count bigint NOT NULL CHECK(processed_count>=0),
 remaining_count bigint CHECK(remaining_count>=0),
 commit_scope g2_contract.nonempty, commit_sequence bigint,
 commit_group_id engine_p2.id REFERENCES engine_p2.commit_group,
 commit_vector jsonb CHECK(jsonb_typeof(commit_vector)='array'),
 completion_kind text CHECK(completion_kind IN ('semantic_commit','control_only','no_change')),
 completion_receipt_ref jsonb, control_receipt_ref jsonb, barrier_ref jsonb,
 owner_ref engine_p2.id NOT NULL, next_action text,
 UNIQUE(plan_scope,effect_key),
 FOREIGN KEY(job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id),
 FOREIGN KEY(plan_scope,plan_kind,plan_id,plan_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(commit_scope,commit_sequence) REFERENCES g2_contract.commit_point MATCH FULL,
 CHECK(state<>'committed' OR (commit_group_id IS NOT NULL AND commit_vector IS NOT NULL)),
 CHECK(completion_kind IS DISTINCT FROM 'semantic_commit' OR (commit_group_id IS NOT NULL AND commit_vector IS NOT NULL)),
 CHECK(completion_kind IS NULL OR completion_kind='semantic_commit' OR (commit_sequence IS NULL AND commit_group_id IS NULL AND commit_vector IS NULL)),
 CHECK(state<>'completed' OR (completion_kind IS NOT NULL AND completion_receipt_ref IS NOT NULL)),
 CHECK(completion_kind IS DISTINCT FROM 'control_only' OR (control_receipt_ref IS NOT NULL AND barrier_ref IS NOT NULL))
);


CREATE TABLE engine_p2.repair_transition (
 run_id engine_p2.id NOT NULL REFERENCES engine_p2.repair_run DEFERRABLE INITIALLY DEFERRED,
 revision bigint NOT NULL CHECK(revision>=0),
 transition_scope g2_contract.nonempty NOT NULL,
 transition_kind engine_p2.id NOT NULL CHECK(transition_kind='RepairTransition'),
 transition_id engine_p2.id NOT NULL, transition_version engine_p2.id NOT NULL,
 root_ledger_id g2_contract.nonempty NOT NULL,
 operation_kind engine_p2.id NOT NULL CHECK(operation_kind='repair'),
 effect_key engine_p2.id NOT NULL, fingerprint engine_p2.digest NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 from_state text, to_state text NOT NULL,
 fence bigint NOT NULL CHECK(fence>0),
 evidence_refs jsonb NOT NULL CHECK(jsonb_typeof(evidence_refs)='array'),
 recorded_at timestamptz NOT NULL,
 PRIMARY KEY(run_id,revision),
 FOREIGN KEY(transition_scope,transition_kind,transition_id,transition_version) REFERENCES engine_p2.artifact_version,
 FOREIGN KEY(root_ledger_id,operation_kind,effect_key,fingerprint) REFERENCES engine_p2.operation_effect(root_ledger_id,operation_kind,effect_key,fingerprint)
);


ALTER TABLE engine_p2.repair_run ADD FOREIGN KEY(run_id,last_transition_revision)
 REFERENCES engine_p2.repair_transition(run_id,revision) DEFERRABLE INITIALLY DEFERRED;


-- Transition body is exact D202 RepairTransition. Writer verifies prior revision,
-- from/to legality, same plan/job/root/current fence and evidence, appends transition
-- and CAS-updates current RepairRun body/columns together. Initial event has no prior.
CREATE TABLE engine_p2.repair_action (
 run_id engine_p2.id NOT NULL REFERENCES engine_p2.repair_run,
 layer text NOT NULL CHECK(layer IN ('P01','P02','P03','P04','P05','P06','P07','P08','P09','P10','P11','P12')),
 action_id engine_p2.id NOT NULL,
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'),
 state text NOT NULL CHECK(state IN ('pending','running','completed','restricted_retained','failed','requires_decision','unavailable','uncontrolled','not_applicable')),
 PRIMARY KEY(run_id,layer,action_id),
 CHECK(body->>'layer'=layer AND body->>'action_id'=action_id AND body->>'state'=state)
);


CREATE TABLE engine_p2.repair_outbox (
 run_id engine_p2.id NOT NULL REFERENCES engine_p2.repair_run,
 outbox_id g2_contract.nonempty NOT NULL REFERENCES g2_contract.outbox,
 PRIMARY KEY(run_id,outbox_id)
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
