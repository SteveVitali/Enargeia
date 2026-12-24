# ADR-179: SEM01B repair round 1 — contrary-first retrieval, member kinds, evidence classes and references

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM01B (132) repair round 1, branch `sem01b-fix1` from the PR #77 head aa381c46
- **Requirement ids:** REQ-P2-SEM-0002 (unchanged layer), REQ-P2-SEM-0004 (now PARTIAL: the join-contract legs
  are D-SEM01B-6)
- **Inputs:** the independent review of PR #77 (CHANGES REQUIRED: MAJOR-1, MINOR-1..5), the adversarial audit
  (14 findings), the repair brief, ADR-178, C202 `DomainKnowledgePackage`/`SemanticMappingProfile`/`EvidenceRef`,
  E201 `RetrievalManifest` (`include_contrary: const true`), 07 §3 and §4 step 1, ADR-138/139 (the review book)

## Context

The review found that retrieval truncated counterexamples first under any manifest bound, against the
contract's constant `include_contrary` and ADR-178 §5's own words. The audit added that package members took
any artifact kind, manifest concept tags were not bound to the definition body, the definition conflict
compared only the `definition` text, overlays were barely scoped, retrieval did not re-check the pinned
ontology versions or judge each entry's use, evidence classes were only partly separated, a profile's other
references and its review rubric were never resolved, a reviewed snapshot could carry over to a rewrite,
two concurrent opposite reviews both recorded, and seam bodies could raise non-refusal errors.

## Decision

1. **Contrary first (R1).** `retrieve_entries` charges every matching counterexample to `max_entries` and
   `max_bytes` (by priority, highest first) before any supporting entry, then the supporting entries in
   precedence order; hits are still returned in precedence order. A counterexample that cannot fit is named
   in `truncated_contrary` (and `truncated`), the trace's `contrary_complete` is false and its omissions carry
   `truncated_contrary:<id>@<v>` and `contrary_incomplete`; the retrieval unit then reads
   `retrieval N hits, M contrary, contrary incomplete: K not returned`, never a bare "0 contrary".
   `_declared` looks up `counterexample_refs` first, so a counterexample is contrary wherever else it is
   declared (and §2 refuses the double declaration).
2. **Member kinds and package meaning (R2).** Each cited member takes one kind (`MEMBER_KINDS`): definitions
   and overlays E201 `KnowledgeDefinition`, rubrics E201 `EvaluationRubric`, and, since the packet names no
   kind for them, rules `KnowledgeRule`, positive examples `PositiveExample` and counterexamples
   `CounterExample` (a reading for D-SEM01B-5). An artifact is declared in one member only
   (`artifact_declared_twice`). Every manifest concept tag is a type of a cited module
   (`manifest_concept_unknown`), and a definition or overlay entry's tags are exactly its body's
   `concept_id` (`manifest_concept_mismatch`). Two domain definitions of one concept conflict when any
   meaning member differs (`definition`, `identity_criteria`, `temporal_meaning`, `roles`,
   `prohibited_inferences`, `codebook_entries`; names, versions and provenance refs are not meaning). An
   overlay is a scoped refinement (07 §3): it states its jurisdiction scope (`overlay_unscoped`), the package
   holds a domain definition of its concept (`overlay_without_definition`), and two overlays of one concept
   with overlapping scopes and different meaning conflict (409 `overlay_conflict`).
3. **Evidence classes (R5).** `BASIS_CLASSES`: a `documented` claim needs at least one support item of
   `publisher_documentation`, `third_party_documentation` or `human_adjudication`
   (`documented_without_its_evidence_class`; all-model support keeps `hypothesis_as_documentation`); an
   `observed_pattern` claim needs a `publisher_observation` item
   (`observed_pattern_without_its_evidence_class`). One item never both supports and contradicts a claim
   (`evidence_both_ways`).
4. **Currency at use (R3, R4).** `retrieve` resolves every `ontology_refs` entry and asks `is_served` before
   searching (409 `ontology_version_not_current` at the pointer). Each manifest entry's `use_scope_ref` is
   judged now through the `EntryUse` seam; an entry not permitted is withheld (`withheld_entries` with the
   reason, body never returned; a withheld counterexample makes the contrary space incomplete). The production
   judge is `DeskEntryUse`: the ref (E201 `UseScope`) names the admission desk's recorded use review of the
   caller's tenant, whose exact request the one evaluator (`engine.use_policy.evaluate_use`) judges again; a
   package registry without a judge refuses retrieval (503 `entry_use_unavailable`). The layer becomes
   `semantic_knowledge -> semantic_intake, review_decisions, ontology, admission, use_policy, schemas, codec`.
   Profile item and history reads judge the head's evidence view's use again (`SourceProfiles.current_use`):
   403 `use_not_current` once withdrawn, and the list omits such a profile (a `partial` page), as SEM01A's
   reads do.
5. **References and the rubric (R6).** `SourceProfiles(references=)` resolves a profile's
   `assurance_policy_ref`, `mapping_proposal_refs`, `joinability_proposal_refs` and `workload_binding`
   through the `ProfileReferences` seam (`reference_unresolved` at the member; no seam: 503
   `references_unavailable`). The rubric is therefore a resolved, published assurance policy, and the review
   target refuses it as evidence once it stops resolving (`evidence_unavailable`; `reviewed` also lists
   `assurance_policy_unresolved`). An approval must name every required unresolved claim it leaves as a
   remaining obligation `MeaningClaim:<claim_id>` of exactly the reviewed version (`claim_obligation`;
   `required_unresolved_not_recorded`). No production reference source exists (D-SEM01B-7).
6. **Snapshots and one decision (R7).** A `reviewed`/`rejected` snapshot is accepted only when its body equals
   the decided version's but for `artifact`, `review_state` and `review_decision_ref`
   (`review_snapshot_changed`). `ProfileReviewTarget.single_decision = True`; the one review book, under its
   own lock, refuses a second decision on the same exact version of such a target (409
   `candidate_already_decided`). This is an additive, opt-in step 10 of the book (other kinds unchanged).
7. **Typed seam refusals and queries (R8).** Texts holding a NUL or a lone surrogate are refused
   (`nul_character`, `lone_surrogate`); a seam body the codec cannot hash is `artifact_not_plain_json` at
   authoring and `artifact_unavailable` at retrieval; manifest bounds and priorities are at most 2^53-1
   (`manifest_shape`). A queried concept naming a cited module but none of its types is 422
   `concept_unknown`; repeated concepts are searched and reported once.
8. **Shared transport (R9).** Command bodies over `DATA_UPLOAD_MAX_MEMORY_SIZE` (16,384 bytes) get Django's
   HTML 400. Not changed here: D-SEM01B-8 names the shared HTTP command protocol owner.
9. **Changed existing test assertions (flagged).** `test_entries_past_a_bound_are_named_truncated` asserted
   the old behaviour (the definition kept, the counterexample truncated); it now asserts the counterexample is
   kept and a counterexample that cannot fit is named `truncated_contrary` (intent kept: every entry past a
   bound is named). `test_unresolved_and_contradicted_claims_are_kept_exactly_as_authored` supported its
   `observed_pattern` claim with a documentation item; it now cites a `publisher_observation` item (intent
   kept). The fixture package's rubric kind is now `EvaluationRubric` (was `LabelRubric`), the test worlds pass
   a `FixtureReferences`/`FixtureUse`, and the profile route test's approvals name the required unresolved
   claim. No pinned fixture, digest or expected packet value changed.

## Consequences

- AC2's "preserves contrary space" now holds under every bound; a consumer can tell when it does not have the
  whole contrary space.
- No profile can be recorded in production until a reference source is connected (none is: every route is a
  typed 503 anyway).
- REQ-P2-SEM-0004 is PARTIAL: SEM01B carries join proposals by exact resolved ref and never approves them;
  join-contract semantics are D-SEM01B-6.
- Audit 8's scope binding (a profile's `scope` against the cited view's sources and population) is not part of
  this round; it is named in D-SEM01B-7.

## Revisit trigger

A packet kind for rules, examples or counterexamples; a production reference source or use-scope store; the
operator's answer on D-SEM01B-5; the shared protocol's body limit (D-SEM01B-8).
