# ADR-188: Mapping, join and ontology-extension proposals

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM01C (135), branch `sem01c-work` from the dispatch commit 64b277e1 (SEM02A repair tip)
- **Requirement ids:** REQ-EVENT-0001, REQ-P2-ALE-0001, REQ-P2-SEM-0005 (compound REQ-NORM-0001).
  The ACs are AC1 and AC2 (fixture-verified), AC-UI (met at direct HTTP only; the mounted panels are
  D-SEM01C-5) and AC-AUTH.
- **Inputs:** the SEM01C contract and its dispatch note, and the packet's owner sections (07 §4-§4.2;
  10_admin_api §4-6, §17). From C202: `MappingProposal`, `MappingEdge`, `JoinabilityProposal`,
  `ApprovedJoinContract`, `SemanticReviewDecision`, `SemanticMappingProfile`, `SemanticEvidenceView`,
  `SemanticRule`, `EmissionRule` and the §2, §3, §15, §22-§24 rules. From E201: the sixteen operation
  rows, `OntologyExtensionDraft`, `OntologyVersion`, `ControlInput`, `ReviewInput` and the
  `x-authoring-*` conventions. ADR-122 (the ontology registry), ADR-138/178 (review targets), ADR-183
  §3 (expected heads), ADR-185/186 (rules, selectors) and ADR-133 §5 (tenant scope).

## Context

SEM01C owns mapping proposals (SEM-C04), joinability proposals and approved join contracts (the
`e201_semantic_join*` rows) and ontology extension drafts with their adjudication (SEM-C12). Each is
reviewed or adjudicated independently; none is executed. Compiling a `SemanticProgram`, binding
emission rules and join contracts into it, and executing either belong to SEM02B and later. The
packet's materialized closure is complete: 69 definitions are reached, none is missing; the E201
`AuthoredDocument` union is a delegated selected closed variant (`OntologyExtensionDraft` only). The
shell bundle has 6 compressed bytes left (F-054) and the transport refuses bodies over 16 KiB (F-055).

## Decision

1. **One library, `engine.semantic_proposals`** (layer `semantic_proposals -> semantic_knowledge,
   semantic_rules, review_decisions, ontology, schemas, codec`), in process and private to each tenant
   (D-SEM01C-1 owes the durable store). No second codec, validator, registry, review book or
   evaluator is added:
   - C202 bodies are decoded through the rule owner's `decode_c202` (the one validator path), made
     public for this, with `value_citations`/`value_selectors` (the rule owner's bounded value walk
     and handle rule) and `SemanticRules.judge_citations` (its own judge of another owner's
     citations). `freeze` is exported. Behaviour of the rule owner is unchanged.
   - Rules, profiles and evidence views resolve exactly through their owners (`SemanticRules`,
     `SourceProfiles`, `SemanticIntake` views); a rule slot takes only its rule body kind.
   - Every other cited artifact (predicates, ontology descriptors, workloads, populations, evidence
     documents, migration plans, admitted snapshots) is compared by exact identity through the
     `ProposalReferences` seam, never read; emission rules (SEM02B's) through the `EmissionRules`
     seam. Neither is connected in production (D-SEM01C-2).
   - Identities are opaque (`scoped_id` from the command); `seal` writes the C202 `ArtifactRef`.
2. **Mappings (AC1).** Every edge's relation stays one of the six distinct values. `equivalent_in_scope`
   and `source_narrower_than_target` need support from the cited view; `no_supported_mapping` and
   `not_representable` have a null target and an abstaining emission (C202 §3); `source_broader_than_target`
   and `approximate` never emit their (narrower) target and emit only a `preserve_native` value under
   a native predicate (§24, `narrower_target_emitted`, `native_value_required`); an extension draft is
   never a target (a source-local extension stays distinct from global meaning). A selector is never
   both mapped and unmapped, evidence is in the profile's own view and never on both sides, and the
   edge scope lies within the proposal's, within the view's. `propose` (`sem_c04_6`, the declared
   `draft -> proposed` transition, as ADR-178 read `sem_c02_6`) needs exactly the head; review is the
   shared `sem_review_decisions_create` handler through `MappingReviewTarget`, re-judging every check
   at approval.
3. **Joins (AC2).** A `proposed` joinability proposal with `unknown` cardinality or time, or no
   namespace (key-authority) evidence, is refused (§2); an `opportunity_only` one may keep its unknowns
   but is never reviewable. Null, ambiguity, multiplicity and temporal rules must be rules of their own
   kind. `JoinContracts.record` (library only: E201 has no create route; D-SEM01C-4) records an
   `ApprovedJoinContract` only over the proposal's latest independent approval, never wider than the
   proposal (cardinality, rules, relation, scope, profiles, key arity), with structural source
   selectors. It reviews relation-schema admissibility only (§22): its state names
   `pair_truth_not_reviewed`. `judge_pair` is the pure per-pair guard a later executor runs: null-key
   equality, first-match ambiguity, a fan-out beyond the cardinality, unknown time, another key
   authority and an endpoint type outside the contract are refused by name, and an admissible pair is
   always `pair_truth_not_established`.
4. **Ontology extensions (07 §4.2).** A draft's proposed signature is decoded and checked by the
   ontology owner (`decode_module_version`, `signature_problems`), its horizons lie within its
   families, its declared compatibility agrees with `classify` (a breaking change is
   `migration_required` with a plan), its nearest refs are exact registered versions or types, and a
   `shared` draft cites two independent evidence bases (copies are one basis). A revision's
   `expected_previous` must equal the head's E201 ref, compared under the store's lock (the typed
   expected head of ADR-183, so `sem_c12_5` has no D-SEM03A-8 window). The adjudication (`sem_c12_6`)
   is one independent decision in the one review book through the kind's own target (permission
   `engine.meaning.decide`, only reachable through `sem_c12_6`): approve is `local_extension` or
   `shared_candidate`, request changes `needs_evidence`, reject `reject` or `out_of_horizon` (a family
   outside H1-H8 or held), which approval never gives; `abstain` stays unrepresentable (D-DISC01A-5).
   Only a shared candidate reaches the ontology registry, by `register_candidate` (platform scope,
   no route; D-OPS03-10), as a draft module version for that registry's own review and activation. A
   local extension is never registered.
5. **Owner and routes.** `engine.workbench.semantic_proposals` (purpose `semantic proposals`): eight
   handlers via `with_handler`, the `OntologyExtensionDraft` authored read via `with_kind` (its author
   permission is the owning command's; the generic create is refused `owning_command_only`), eight
   reads, `target_head` for item commands, refusals mapped to 404/409/403/422/412/503, a tenantless
   grant 403 `platform_scope_required`. Join diagnostics (`sem_c04_7`) runs its guards and is then a
   typed 503 (`join_diagnostics_unavailable`: no executor; D-SEM01C-3). `Runtime.semantic_proposals`
   is `None` in the shipped runtime: every route is a typed 503. No grant (F-018).
6. **No panel** (F-054): a minimal `RecordPanel` configuration measured +247 gzip bytes (149,860 ->
   150,107 at level 6) against 6 left; the panels and the expression editor are D-SEM01C-5 behind
   D-ADMIN01A2-2. Transport (F-055): one-edge mapping about 5.0 KB, join about 4.9 KB, extension
   about 3.7 KB as sent; five edges fit, six (16.6 KB) are refused before any handler (D-SEM01C-6).
7. **Readings for the operator** (D-SEM01C-7): two independent bases for `shared`; a broad edge may
   emit a different native predicate with a `preserve_native` value; `sem_c04_6` is the propose
   transition; adjudication values derived from the review book's decisions; `register_candidate` as
   the only path to the registry.

## Consequences

AC1 and AC2 hold at the fixture layer over the pinned journey; AC-UI at direct HTTP only; AC-AUTH
holds (closure pinned). Nothing executes a mapping or a join, contacts a source, activates an
ontology version or writes durable state.

No existing expected value, fixture or digest was changed. The rule owner gained four public
names (`decode_c202`, `value_citations`, `value_selectors`, `judge_citations`) and exports `freeze`;
its own behaviour and tests are unchanged.

## Alternatives considered

- Re-implementing the expression walk and citation judging inside this library: refused (a second
  judge of the rule owner's slots would drift from it).
- An HTTP create for `ApprovedJoinContract`: refused (E201 names only its read).
- Approving an extension straight into the ontology registry's active set: refused (the registry
  owns review and activation; approval here hands it a draft only).
- Shipping a minimal panel by shrinking another: refused (the dispatch defers panels to D-ADMIN01A2-2).

## Revisit trigger

When the durable semantic store lands (D-SEM01C-1), when SEM02B binds emission rules and join
contracts into programs (D-SEM01C-2, -4), when a join executor exists (D-SEM01C-3), when the shell
gains load-on-selection chunks (D-SEM01C-5) or the transport limit changes (D-SEM01C-6), or when the
operator rules on the readings (D-SEM01C-7).
