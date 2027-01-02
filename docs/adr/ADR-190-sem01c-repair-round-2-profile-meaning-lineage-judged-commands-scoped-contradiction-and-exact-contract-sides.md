# ADR-190: SEM01C repair round 2: profile meaning lineage, judged commands, scoped contradiction and exact contract sides

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM01C (135), repair round 2, branch `sem01c-fix2` from the PR #80 head 104d1123
- **Requirement ids:** REQ-EVENT-0001, REQ-P2-ALE-0001, REQ-P2-SEM-0005 (the SEM01C contract's AC1, AC2 and
  AC-AUTH as recorded by ADR-188)
- **Spec:** C202 §2-§4, §22-§24 (`SemanticMappingProfile`, `MappingProposal`, `MappingEdge`, `Scope`,
  `JoinabilityProposal`, `ApprovedJoinContract`); 07 §4-§4.2; ADR-178, ADR-179, ADR-180 §3, ADR-188, ADR-189
- **Inputs:** the focused re-review of PR #80 at 104d1123 (CHANGES REQUIRED: MAJOR-1, MINOR-1..5, surviving
  mutants R2, R3, R17, R19, R22) and the repair brief.

## Context

ADR-189 §2 judged a cited profile current only while it was its profile's head. SEM01B (ADR-178, ADR-179)
lets an author record a same-content `reviewed` snapshot of a decided version, and a profile lists the mapping
and joinability proposals over it while each proposal cites the profile exactly. Head-only currentness made
SEM01B's own snapshot withdraw every mapping, join and contract over the profile, made a mapping over the
snapshot unapprovable, and made a profile unable to list any servable proposal (MAJOR-1). SEM01B has no
currentness or eligibility function for a cited profile version, so this ticket defines one from SEM01B's own
snapshot rule. The re-review also found that item preconditions and commands did not re-judge use (MINOR-1),
that `relation_contradicted` ignored edge scope (MINOR-2), that a mapping read judged less than its review
(MINOR-3), that contract sides could swap and key-pair selectors needed only to end in the component
(MINOR-4), and five guards no test pinned (MINOR-5).

## Decision

1. **A profile version is current while its meaning is (MAJOR-1).** A profile's meaning is its body without
   `PROFILE_LISTING_MEMBERS`: its identity (`artifact`), SEM01B's authored review snapshot (`review_state`,
   `review_decision_ref`: exactly the members a SEM01B same-content snapshot may change) and the
   `mapping_proposal_refs` / `joinability_proposal_refs` it lists (`profile_meaning`). A cited version is
   current while no later version changes that meaning (`meaning_lineage`; else `profile_superseded`). Its
   review lineage is the contiguous run of versions carrying that meaning through the head; the latest decision
   on any of them, in the one book's order, is the profile's review of that meaning (`lineage_decision`). A
   `reject` there withdraws it (`profile_withdrawn`, at create, review, contract binding and every read and
   item command); only `reviewed` approves it (`Resolver.profile_reviewed`, used by the mapping and join review
   targets: `profile_not_reviewed`). So SEM01B's same-content reviewed snapshot keeps every proposal over the
   profile servable and makes a proposal over the snapshot approvable; a later content change still supersedes
   and a rejection still withdraws. SEM01B has no profile retirement; none is judged. A profile may list a
   servable proposal without withdrawing it: `ProposalProfileReferences` resolves a proposal ref only while it
   names its record's head, the head is `proposed` or `reviewed`, and the head is servable now (its
   `current_use` at its registry's clock); unknown control raises SEM01B's `KnowledgeRefusal("unavailable")`
   (503), never a silent `False`. Proposals stay head-only: a revised proposal changes what it says.
2. **Commands judge use as reads do (MINOR-1).** `SemanticProposalsOwner.target_head` judges the record
   (`_judged`, the read path) before answering the precondition read of `sem_c04_5/6/7` and `sem_c12_5/6`:
   403 with the reason, 503 for unknown control, as SEM01B's `target_head` does (ADR-180 §3). The library acts
   do too: `MappingProposals.propose`, `revise` and `join_diagnostics`, and `OntologyExtensions.revise` and
   `decide`, call `current_use` on the current head. A mapping withheld for a superseded profile is replaced by
   a new proposal over the new meaning; it is not revised in place.
3. **Contradiction is scope-qualified (MINOR-2).** `_coherent` compares two edges on one source only where
   their scopes overlap. `scopes_disjoint` is structural and fails closed: two scopes are disjoint only when a
   listed member (`family_ids`, `source_refs`, `jurisdictions`, `representation_versions`) is non-empty on
   both sides with no item in common; an empty list claims no restriction, and differing single members are
   not shown disjoint.
4. **A read judges what its review judges (MINOR-3).** `MappingProposals.current_use` and
   `JoinabilityProposals.current_use` now run the record's `check` (the same function `evidence_problems` /
   `review_problems` run): the profile's current meaning, the evidence view, ontology refs and targets, every
   rule, the emission rule and its cited rules, the expression citations and every seam citation, mapped to
   403 by `as_read_refusal` (503 kept). `JoinContracts.current_use` composes the proposal's and its own rules.
5. **Contracts bind sides and selectors exactly (MINOR-4).** A side is the profile its grain names when the
   grain is a profile, else by the proposal's order: left the first source profile, right the last
   (`profile_not_proposed`). A key-pair selector, parsed structurally, reads exactly the reviewed component's
   own selector, the native field `/fields/<component>` (`component_tokens`; the packet's native field form),
   with no alias but its side's (`key_pairs_differ_from_proposal`).
6. **Pinned guards (MINOR-5).** Tests kill R2 (unknown rule currentness is 503 `current_authority_unknown`; the
   code already failed closed), R3 (an `OntologyType` at the active version with another digest is refused),
   R17 (a superseded proposal version never resolves while its successor is proposed), R19 (the extension's
   authored read is 403 when withheld; the code already judged it) and R22 (a contract whose own key rule goes
   stale is withheld while its proposal is still served).
7. **Public names.** `engine.semantic_proposals` exports `PROFILE_LISTING_MEMBERS`, `profile_meaning`,
   `meaning_lineage`, `lineage_decision` and `scopes_disjoint`; `Resolver.profile_reviewed` is new and
   `Resolver.profile` returns the `ProfileVersion`.
8. **Test changes (flagged).** No expected value changed. Two existing tests built a "superseded" profile by a
   same-content revision, which §1 no longer treats as superseding; they now revise its meaning
   (`change_profile_meaning`, the first claim's statement restated) and keep their assertions:
   `test_current_use.py::_revise_profile` (used by `test_a_superseded_profile_version_is_refused_at_create_and_review`
   and `test_a_contract_is_refused_over_a_withdrawn_view_or_superseded_profile`) and
   `test_read_currentness.py::test_a_superseded_profile_withholds_the_mapping`. `tests/support/semantic_proposals.py`
   gains `revise_profile`, `change_profile_meaning`, `snapshot_profile` and `decide_profile`, and
   `_review_profile` takes a `decision` (default `approve`, unchanged).
9. **Readings for the operator** (added to D-SEM01C-7): what a profile means (§1: every member but its
   identity, review snapshot and listed proposals) and that a lineage's latest decision governs; scopes are
   disjoint only by a listed member (§3); with non-profile grains the sides follow the proposal's source order
   (§5); a key component names the native field `/fields/<component>` (§5); predicate identity is the id
   whatever its kind (the re-review's NIT-3; fails closed).

## Consequences

- SEM01B's reviewed snapshot and a listing revision keep every proposal over the profile servable; a content
  change or a rejection still withholds them.
- A withheld record refuses its item commands at the precondition (403) as well as its reads, so a mapping over a
  superseded meaning is re-proposed, not revised.
- Reads and lists re-run the full record check: the cost stays linear in the tenant's records (NIT-4).
- NIT-1 (`projection.py` `registered`), NIT-2 (omission codes on a filtered page) stay open as nits.

## Revisit trigger

SEM01B gains its own currentness or retirement answer for a cited profile version (then this owner calls it); the
operator replaces a §9 reading (D-SEM01C-7); or D-SEM01B-7 or D-SEM03A-8 resolves.
