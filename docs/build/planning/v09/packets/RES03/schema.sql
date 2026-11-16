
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


CREATE TABLE engine_p2.resolution_member (
 scope_id g2_contract.nonempty NOT NULL, view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 entity_id engine_p2.id NOT NULL REFERENCES engine_p2.entity_anchor,
 PRIMARY KEY(scope_id,view_id,version,entity_id),
 FOREIGN KEY(scope_id,view_id,version) REFERENCES engine_p2.resolution_view_version
);


CREATE INDEX resolution_entity ON engine_p2.resolution_member(entity_id,scope_id,view_id,version);


CREATE TABLE engine_p2.resolution_head (
 scope_id g2_contract.nonempty NOT NULL, view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,view_id),
 FOREIGN KEY(scope_id,view_id,version) REFERENCES engine_p2.resolution_view_version
);


CREATE TABLE engine_p2.resolution_member_head (
 scope_id g2_contract.nonempty NOT NULL,
 entity_id engine_p2.id NOT NULL,
 view_id engine_p2.id NOT NULL, version engine_p2.id NOT NULL,
 revision bigint NOT NULL CHECK(revision>0),
 PRIMARY KEY(scope_id,entity_id),
 FOREIGN KEY(scope_id,view_id,version,entity_id) REFERENCES engine_p2.resolution_member
);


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
