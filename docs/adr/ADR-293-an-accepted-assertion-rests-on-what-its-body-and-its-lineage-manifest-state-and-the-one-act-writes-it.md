# ADR-293: An accepted assertion rests on what its body and its lineage manifest state, and the one act writes it

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A
- **Requirement ids:** REQ-P2-RES-0009
- **Spec:** 09 (`docs/design/engine-phase2/09_resolution_maintenance.md`) §7.1; 08 §4.3, §6; D201 `LineageEdge`; D202 schema example 7

## Context

`engine_p2.assertion_dependency` is installed and had no writer (D-DATA02D-10). Without its rows nobody can follow from a changed
record to the assertions that rest on it. An assertion's body names most of what it rests on, but it has no member for a field that only
excluded a record, a claim that lost or a join that was tried. 09 §7.1: "a query excluding records by a restricted field depends on that
field even when it is absent from output". Those are only in the change's `LineageManifest`.

## Decision

### 1. One reading of what an assertion rests on

`engine.semantic_acceptance.dependencies` is the one owner. An assertion's dependencies are the union of what its body names
(`body_dependencies`) and the manifest's edges whose child is this assertion by kind, ID and version. Each is one `Dependency`: parent,
parent scope, role, kind and field selector. The digest an edge gives its child is not compared: an accepted record's digest covers its commit, so
no manifest that is proposed before the commit can state it.

`parent_scope` is the scope the manifest states for the parent. Where it says none, it is the assertion's own. Reverse lookup goes by the parent's
identity, never by this scope, so a wrong scope hides nothing.

### 2. Members of `AssertionProposalV2`

| member | role, kind |
|---|---|
| subject, object | membership, identity; their type: inference, ontology |
| predicate | inference, ontology |
| value | by its form: a concept, an entity's type or a registered unit is inference, ontology; an entity is membership, identity; a native cell's policy is control, policy; a code mapping is inference, mapping; a link's target is membership, identity |
| support | value, evidence: the observation, batch and locator of each |
| contrary | contrary_evidence, evidence: the same three |
| observation_clocks, extraction_ref | value, evidence |
| program_ref, emission_rule_ref, mapping_ref, approved_join_ref, native_preservation_refs | inference, mapping |
| rule_model_ref | model, calibration |
| activation_ref | control, policy |
| current_policy_binding | control, policy: the evaluation, its resources, field policies, decisions, F6 manifests and retention; its allowed projection: control, projection |
| replaces | none: the act refuses it (D-DATA02D-3) |
| effect_id, polarity, operation, valid_extent, inherited_valid_extent, output_grain, origin, produced_at, anomaly_codes, conflict_group, cause; the unit of a native quantity; a clock's captures | none: they are values of the assertion, or name something that nobody registers under an identity |

### 3. Roles and kinds

`REFINES` is 09 §7.1's table. `calibration` refines model or label, `publication` and `projection` refine membership or control. A publication that gives
content and permits the release therefore has two edges. An edge outside the table is `dependency_kind_role_differs`. `other_registered` needs a registered rule, and an edge has no
member that could name one: it is always refused (`dependency_rule_unregistered`).

A row's key has no kind, so two kinds of one influence (same parent, role and selector) cannot both be kept: `dependency_kind_differs`.

### 4. When a manifest is refused

| case | code |
|---|---|
| the edges lead from a record back to itself | `dependency_cycle` |
| an accepted assertion is a parent, and the manifest neither declares it as a root nor follows it | `dependency_root_undeclared`: its closure is not complete whatever it says (schema example 7) |
| a parent assertion is neither in this change nor accepted by the change's input vector, in a scope it may read | `dependency_not_accepted`: 09 §7.1, "A future artifact cannot be a parent at an earlier commit" |
| one parent has two scopes | `dependency_scope_differs` |
| more than 10,000 dependencies of one assertion | `dependencies_exhausted` |
| the manifest is not kept, or differs from its digest | `lineage_unavailable`, `lineage_digest_differs` |

### 5. One writer, and every reading compares

The act writes the rows in the accepting transaction, after the assertions. `read_accepted` and `read_accepted_assertion` compute them again from the body and the
manifest and compare them with the rows. One missing, changed or extra row makes the whole group `accepted_dependencies_differ` (unavailable). `parent_version` is `''` only where
the parent has no version at all.

## Consequences

- D-DATA02D-10 closes. Each reading of a group now also reads its manifest and its rows.
- An assertion accepted before this change has no rows and could no longer be read. None exists outside of tests: nothing is connected.
- An influence that neither the body nor the manifest states stays unknown to everybody. A producer that uses labels, features or calibration must state them.

## Alternatives considered

- **Take the manifest alone.** Rejected: it may omit what the body itself names.
- **Write rows in a second transaction, or on first use.** Rejected: an accepted assertion with no rows would look like one that rests on nothing.
- **Admit `other_registered` as given.** Rejected: 08 §6 requires a rule.

## Revisit trigger

A member of `LineageEdge` for a registered rule; a row key with the kind; the first producer of labels or features.
