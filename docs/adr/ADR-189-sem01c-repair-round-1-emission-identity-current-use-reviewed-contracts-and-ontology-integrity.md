# ADR-189: SEM01C repair round 1: emission identity, current use, reviewed contracts and ontology integrity

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM01C (135), repair round 1, branch `sem01c-fix1` from the PR #80 head 220e05c1
- **Requirement ids:** REQ-EVENT-0001, REQ-P2-ALE-0001, REQ-P2-SEM-0005 (the SEM01C contract's AC1, AC2 and
  AC-AUTH as recorded by ADR-188)
- **Spec:** C202 §2, §3, §15, §22-§24 (`MappingProposal`, `MappingEdge`, `EmissionRule`,
  `JoinabilityProposal`, `ApprovedJoinContract`, `SemanticRule.valid_extent`); 07 §4-§4.2; ADR-122,
  ADR-180 §3, ADR-183 §3, ADR-186 §2, ADR-188
- **Inputs:** the independent review of PR #80 at 220e05c1 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..5,
  surviving mutants M6, M12, M14), the adversarial audit (findings 1-14 with probes) and the repair brief.

## Context

The review and the audit found that a broad edge could emit its own target (as a native relation, or as
another version of the target predicate), that one proposal could relate one source two ways, that reads
served records whose cited views, profiles or rules were no longer current and stale citations were accepted,
that a contract could bind key pairs, authorities, sides, grains, endpoint types and a valid extent the review
never saw, that `judge_pair` passed unequal keys and unknown time words and crashed on an unknown cardinality,
and that extension and mapping citations of the ontology bypassed the one registry's lifecycle.

## Decision

1. **Emission identity (MAJOR-1; audit 2, 3, 7, 13).** A predicate's identity is its id
   (`mappings.same_meaning`), never its exact version. A `source_broader_than_target` or `approximate` edge
   never emits its target, by `emit_assertion` or `emit_native_relation` (`narrower_target_emitted`), and
   emits only a native predicate: never an ontology kind, and only one the references seam vouches for at the
   member `native_predicate_ref` (`emitted_predicate_not_native`; C202 §24). One proposal never relates one
   source (compared structurally by `checks.structure`) both mapped and unmapped, or to one target by two
   relations (`relation_contradicted` at the later edge). Unmapped selectors are parsed (`selector_key`; a bare
   native field name is accepted as the final token of any alias), and one that overlaps any selector the edge's
   source or emission reads, by alias, handle and token prefix, is refused (`selector_mapped_and_unmapped`).
2. **Current use (MAJOR-2; audit 6).** A cited rule is current only while the rule owner reads it so
   (`cited_stale`; unknown control `current_authority_unknown`, 503); a cited profile only while it is its
   profile's head (`profile_superseded`). Both hold at create, at review (re-judged by the review targets) and
   at contract binding (`proposals.review_problems` at `/proposal_ref`). `MappingProposals.current_use`,
   `JoinabilityProposals.current_use`, `JoinContracts.current_use` and `OntologyExtensions.current_use`
   re-judge a recorded record's profile, views, rules and citations; the owner calls them at every item,
   history and authored read (403 with the reason; 503 unknown) and omits a non-current record from a list
   (`partial`, `omission_codes ["use_not_current"]`), as SEM01B does (ADR-180 §3).
3. **Contracts bind what was reviewed (MINOR-1; audit 1, 8).** One approving review backs one contract
   (`approval_already_contracted`, 409). Sides are the proposal's source profiles, equal to a profile grain and
   never one profile twice when two are proposed (`profile_not_proposed`). Each key pair's selectors carry no
   alias but their side's and end in the proposal's component (`key_pairs_differ_from_proposal`). What a
   proposal states only by reference is the owner's statement through the references seam at the members
   `key_authority` (namespace, issuer over the namespace evidence: `key_authority_not_evidenced`), `grain`
   (`grain_not_proposed`) and `relation_endpoints` (`endpoint_types_not_declared`). Without a reviewed temporal
   rule the contract's `valid_extent_rule_ref` must be a current rule of mode `unknown`
   (`valid_extent_not_reviewed`). A join scope lies within every source view's scope (`scope_beyond`), and
   namespace evidence must support a `key` or `namespace` claim of a source profile (`key_authority_not_claimed`).
   `JoinContracts.record` checks and records under one lock.
4. **`judge_pair` fails closed (MINOR-2; audit 4).** Unequal keys are `key_value_differs`; a temporal word other
   than `same_snapshot`, `overlapping` or `as_of_match` (`TEMPORAL_COMPATIBLE`, exported) is
   `time_not_compatible` (`unknown` stays `time_unknown`); a match count that is not an integer of at least 1 is
   `match_count_invalid`; a cardinality outside the closed set is `cardinality_not_admissible`.
5. **Ontology and authorship integrity (MINOR-3, MINOR-4; audit 9-12).** Ontology citations go through the one
   `OntologyRegistry` (`Resolver(..., ontology=)`): a mapping's `ontology_refs` are `OntologyVersion`s
   (`ontology_ref_wrong_kind`) active now (`ontology_version_not_current`); an ontology-kind target is a type of
   an active version (`resolve_type`); an extension's dependencies (`signature_invalid`) and nearest refs
   (`nearest_not_registered`) are active versions. A `shared` extension whose type equals a served type of
   another module (definition and grain) is refused `duplicates_served_type`. `register_candidate` hands the
   signature to the registry authored by the extension's author (so that author fails the registry's
   independent review) and refuses a draft of several authors (`extension_authors_not_single`, 409,
   D-SEM01C-8). `ProposalProfileReferences` resolves only a `proposed` or `reviewed` head.
6. **Decisions on another kind (MINOR-5; audit 14).** `sem_c12_6` with a candidate whose schema URI and kind are
   not `OntologyExtensionDraft` is `target_wrong_kind` (422), checked before the id. Tests now kill the
   reviewer's surviving M6, M12 and M14.
7. **Mapping revision window (audit 5).** C202 `MappingProposal` has no expected-head member (only `artifact`,
   which D-SEM03A-8 lists as an operator option), and the shared protocol is not changed: the window stays
   D-SEM03A-8, with a dated note naming `sem_c04_5` and the audit's reproduction.
8. **Test support changes (flagged).** No existing assertion changed. `tests/support/semantic_proposals.py`:
   `signature()` now defines its type as "The operating status of a permit." (it copied the active `permits`
   type, which §5 now refuses as a shared duplicate); the licence profile carries a documented `namespace` claim
   over the licence item (the journey's key authority, §3); the descriptor `ontology-H3-H4` is rewritten to the
   active `permits` version (§5); `FixtureReferences` vouches the two journey emissions' predicates as native
   and admits the journey contract's statements (`contract_statements`), §1 and §3.
9. **Readings for the operator** (added to D-SEM01C-7): "served" for an ontology citation is "active now"
   (a pinned-dependent-served version is not accepted); a type duplicates another when its definition and
   grain are equal; a same-snapshot join with no temporal rule binds a valid extent of mode `unknown`.

## Consequences

The audit's fourteen findings and the review's seven items are closed at the fixture layer or, for audit 5,
recorded on D-SEM03A-8. Each fix has a test that fails on 220e05c1 and a removal mutant that the tests kill.
The production seam now answers three more members (`native_predicate_ref`, `key_authority`, `grain`,
`relation_endpoints`), which D-SEM01C-2 carries.

## Alternatives considered

- Comparing predicates by exact ref (rejected: another version of the target is the target, audit 3).
- Re-judging currentness only at create (rejected: SEM01B re-judges at every read; MAJOR-2).
- Registering multi-author drafts under the first author (rejected: a later author could then review the
  module in the registry; the registry records one author per version).
- Adding an expected head to `sem_c04_5` by reading `artifact` (rejected here: the operator's choice under
  D-SEM03A-8).

## Revisit trigger

D-SEM01C-2 (the production seam and its statement members), D-SEM01C-8 (multi-author registration) or
D-SEM03A-8 resolves; or the operator replaces a §9 reading.
