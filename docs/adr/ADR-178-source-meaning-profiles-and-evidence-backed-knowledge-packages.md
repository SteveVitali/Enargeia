# ADR-178: Source meaning profiles and evidence-backed knowledge packages

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM01B (132), branch `sem01b-work` from the SEM01A tip 12489cf5 (dispatch base 47007557)
- **Requirement ids:** REQ-P2-SEM-0002, REQ-P2-SEM-0004 (fixture-verified and engineered at the library and
  direct-HTTP layers; the mounted panels are D-SEM01B-2, durable stores D-SEM01B-1)
- **Inputs:** the SEM01B contract and dispatch note (2026-12-24T12:46:32Z), the SEM01B packet's owner
  sections, C202 `SemanticMappingProfile` and `DomainKnowledgePackage`, E201 `KnowledgeDefinition`,
  `RetrievalManifest`, `ControlInput` and the SEM-C02/C03 operation rows, ADR-133 §5, ADR-138/139 (the
  review book), ADR-175/176 (semantic intake), ADR-122 (the ontology registry)

## Context

SEM01B owns the source meaning profile (what a source's fields mean, with unresolved and contradictory claims
kept, never guessed) and the knowledge package (versioned definitions, overlays, rules, examples,
counterexamples and rubrics, retrieved with contrary evidence and the unsearched space named). Its fourteen
operations are SEM-C02 (`sem_c02_1`-`6`) and SEM-C03 (`sem_c03_1`-`8`). The packet delegates the authoring
edge with `selected_kinds: []` and adds no table, grant or SQL. The shell bundle has 6 compressed bytes left
(F-054). E201 is not a registered schema document; C202 `DomainKnowledgePackage` is not in the production
registry, `SemanticMappingProfile` is.

## Decision

1. **One library, `engine.semantic_knowledge`** (layer `semantic_knowledge -> semantic_intake,
   review_decisions, ontology, schemas, codec`), in process and tenant-private (D-SEM01B-1 owes the durable
   store). `SourceProfiles` and `KnowledgePackages` assign opaque ids (`scoped_id`), version every change
   immutably (`seal`: C202 artifact, `logical-artifact/1` digest through the codec) and keep an append-only
   event list. Every write takes a tenant; a tenantless grant is 403 `platform_scope_required` at the owner
   (D-OPS03-10). No second codec, validator, registry or review book is added.
2. **Profiles keep what is not known.** A profile body is validated by the one `schema_validator()` against
   `C202#/$defs/SemanticMappingProfile`. Claims must name supported bases (`documented`, `observed_pattern`
   with cited evidence); a model hypothesis never counts as documentation; a `contradicted` claim needs
   contrary evidence; each `required_unresolved_claims` entry must be a claim whose basis is still unresolved,
   a hypothesis or contradicted (a resolved one is refused, not dropped); `active` is never authored. Each
   cited evidence item must be an item of the cited evidence view, and the view is read only through the
   `EvidenceSource` seam (`IntakeEvidence` over SEM01A's `EvidenceViews` and the packet's current use, never
   a packet re-read). The lifecycle is separate from the authored `review_state`: `draft` -> `proposed`
   (`sem_c02_6`, the declared transition only) -> the latest review decision on the head.
3. **Review is the one shared handler.** `ProfileReviewTarget` is registered for `SemanticMappingProfile` in
   the review-decision owner (`with_target`); the rubric is the profile's `assurance_policy_ref`, the readout
   its evidence view, the impact its head. An approval (`reviewed`) needs the head proposed, a validated
   (`valid`) current view and every claim's evidence in it; the author never reviews (the book's own rule).
   The decision appears in the profile's history.
4. **Packages cite exact versions.** A package body is decoded by a closed decoder checked, in tests, against
   `schema_registry().extend("SEMANTIC-KNOWLEDGE-TEST-ORACLE", [C202 DomainKnowledgePackage])` (the production
   registry is not extended). Each ontology ref must resolve in the ontology registry at its exact version and
   be currently served; each artifact ref must resolve at its exact version and digest through the
   `KnowledgeArtifacts` seam; E201 `KnowledgeDefinition` and `RetrievalManifest` bodies are decoded by closed
   decoders (E201 is unregistered); two definitions of one concept that differ are a conflict; an overlay
   must be scoped; a manifest entry must be in the package. Retire needs at least one disposition basis and
   stops revision, proposal and retrieval; versions stay readable.
5. **Retrieval preserves contrary and unsearched space.** `sem_c03_8` takes typed concept refs (E201
   `OntologyType`, `module/type`), never free text. Hits follow the C202 precedence (definitions, overlays,
   rules, positive examples, counterexamples, rubrics), then priority; counterexamples are returned, never
   dropped. The trace names what was not searched (concepts outside the ontology, `embedding_not_executed`:
   no model runs), concepts with no candidate and entries cut by the manifest's limits. Each hit carries
   `instruction_authority: false`. The trace is recorded in the package history (its hits as evidence) and
   its omissions in the package state; a dedicated trace read route is D-SEM01B-3.
6. **The workbench owner is `engine.workbench.semantic_knowledge`** (purpose `semantic knowledge`; eight
   handlers via `with_handler`, six reads; routes `routes.SEMANTIC_KNOWLEDGE_ROUTES`; `target_head` for the
   item commands, so a stale If-Match is 412). `Runtime.semantic_knowledge` is `None` in the shipped runtime:
   every route is a typed 503. No authoring kind is installed (the packet selects none).
7. **AC-UI is met at direct HTTP only.** A minimal generic `RecordPanel` configuration for the two families
   and eight commands, measured in a scratch build, adds 206 gzip bytes of JavaScript (149,860 -> 150,066 at
   level 6) plus the shell's purpose attribute; 6 bytes remain. The budget is not raised and no other panel
   is shrunk: the SEM-C02/C03 panels are D-SEM01B-2 (with D-ADMIN01A2-2).

## Consequences

- Profiles and packages exist only in process until D-SEM01B-1; a restart loses them.
- The production `KnowledgeArtifacts` source (the E201 authored-artifact store) is not connected
  (D-SEM01B-4); tests use the fixture.
- SEM01A's intake still refuses `profile_ref` and `knowledge_package_refs` in an assembly (D-SEM01A-5 stays
  open: the consumer edge, not this owner).
- No grant, role, policy, SQL or core-contract object is added (F-018).

## Revisit trigger

The durable store (D-SEM01B-1), the panels once load-on-selection chunks exist (D-SEM01B-2, D-ADMIN01A2-2),
an E201 trace read operation (D-SEM01B-3), the production artifact source (D-SEM01B-4), the operator's answer
on the readings (D-SEM01B-5), or semantic intake starting to cite profiles and packages (D-SEM01A-5).
