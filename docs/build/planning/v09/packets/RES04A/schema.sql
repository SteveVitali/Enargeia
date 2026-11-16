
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
