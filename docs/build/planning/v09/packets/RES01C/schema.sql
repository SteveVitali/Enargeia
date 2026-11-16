
-- Lock all before/after anchors and current member-head rows in deterministic order;
-- compare complete assignment partition, never just one newly invented view ID.
CREATE TABLE engine_p2.support_attachment (
 scope_id g2_contract.nonempty NOT NULL,
 kind engine_p2.id NOT NULL CHECK(kind='SupportAttachment'),
 attachment_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 knowledge_sequence bigint NOT NULL,
 assertion_id engine_p2.id NOT NULL, assertion_version engine_p2.id NOT NULL,
 PRIMARY KEY(scope_id,attachment_id,version),
 FOREIGN KEY(scope_id,kind,attachment_id,version,knowledge_sequence) REFERENCES engine_p2.accepted_artifact(scope_id,kind,artifact_id,version,knowledge_sequence),
 FOREIGN KEY(assertion_id,assertion_version) REFERENCES engine_p2.assertion_version
);


CREATE INDEX support_at_cut ON engine_p2.support_attachment(assertion_id,assertion_version,scope_id,knowledge_sequence);


CREATE TABLE engine_p2.support_observation (
 scope_id g2_contract.nonempty NOT NULL, attachment_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 observation_id engine_p2.id NOT NULL REFERENCES engine_p2.native_observation,
 PRIMARY KEY(scope_id,attachment_id,version,observation_id),
 FOREIGN KEY(scope_id,attachment_id,version) REFERENCES engine_p2.support_attachment
);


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
