# ADR-180: SEM01B repair round 2 — indexed counterexamples, exact use scope refs, precondition use and profile scope

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM01B (132) repair round 2 (narrow), branch `sem01b-fix2` from the PR #77 head 8a701f74
- **Requirement ids:** REQ-P2-SEM-0002, REQ-P2-SEM-0004 (dispositions unchanged: MET-ENGINEERED and PARTIAL)
- **Inputs:** the focused re-review of repair round 1 (READY WITH MINORS: MINOR-1..4, NIT-1..7) and its probes,
  ADR-178, ADR-179, the SEM01B DEFERRALS rows, C202 `DomainKnowledgePackage`/`SemanticMappingProfile`/
  `SemanticEvidenceView`/`Scope`, E201 `KnowledgeDefinition`/`RetrievalManifest`/`Ref`, F1 `UseScope`, 07 §3

## Context

The re-review found four MINORs. A declared counterexample the manifest never indexes (or tags with another
concept) was invisible to retrieval while the trace still said its contrary space was complete. `DeskEntryUse`
read a manifest entry's `use_scope_ref` by ID alone, so any permitted review of the tenant vouched for any entry.
The profile precondition read served a withdrawn profile's head. ADR-179 left the binding of a profile's `scope`
and `workload_binding` to its cited view to an owner who cannot do it (D-SEM01B-7), although the view already
carries both.

## Decision

1. **Every declared counterexample is indexed and bound (MINOR-1).** At authoring (create, revise, propose)
   `KnowledgePackages` refuses a package unless each `counterexample_refs` member has a manifest entry with at
   least one concept tag (`counterexample_unindexed` at `/counterexample_refs/<i>`), and its tags include the
   `concept_id` of every definition or overlay of the package whose E201 `counterexample_refs` cites it, which
   is what the packet's fields say it is about (`counterexample_concept_mismatch`). The tags are still types of
   the cited modules (`manifest_concept_unknown`); a tag beyond what it is about is the author's. At retrieval
   the re-read manifest and definitions are checked again (`unbound_counterexamples`): a counterexample not
   indexed for a searched concept it is about (for an uncited one, any searched concept) is named in
   `RetrievalTrace.unindexed_contrary` (document `unindexed_contrary_entries`, omission
   `unindexed_contrary:<id>@<v>`), counts in `contrary_missing`, and `contrary_complete` is false. A definition
   that no longer reads at retrieval is 503 `artifact_unavailable`. Reading (D-SEM01B-5): a counterexample no
   definition cites is about whatever its tags say; the packet has no other binding field.
2. **The use scope ref is exact (MINOR-2, the exact part).** `use_scope_ref(review)` is the exact E201 versioned
   `UseScope` ref of a recorded desk use review: `id` its evaluation ID, `version` `USE_SCOPE_VERSION` (`"1"`: a
   recorded review holds one immutable scope and is never revised), `digest` `engine.use_policy.body_sha256` of
   the F1 `UseScope` it recorded (the desk's convention for citing F1 records). `DeskEntryUse` answers
   `use_scope_not_exact` for an unversioned ref or any other version or digest, before evaluating. Whether the
   review's scope covers the entry's artifact, source and act is not settled by the packet (an F1 scope names
   `SourceResource` versions and F1 acts; a knowledge artifact is neither and no act names retrieval): recorded
   as a reading on D-SEM01B-5, not implemented.
3. **The precondition read judges use (MINOR-3).** `SemanticKnowledgeOwner.target_head` calls
   `SourceProfiles.current_use` at the profiles' clock for `sem_c02_5`/`sem_c02_6`: once the view's use is
   withdrawn the precondition read is 403, as the item read and SEM01A's precondition are.
4. **A profile is scoped within its view (MINOR-4).** At create and revise, after the evidence check, a
   profile's `scope.family_ids`, `source_refs`, `jurisdictions` and `representation_versions` must each be a
   subset of the cited view's, its `task_kind`, `relation_class`, `consequence_class` and `population_ref`
   equal to the view's (`scope_beyond_view` at `/scope/<member>`), and its `workload_binding` equal to the view's
   (`workload_binding_differs`). The view is the exact immutable one `EvidenceSource` returns. Readings
   (D-SEM01B-5): equality for the single members (the packet gives them no order), subset for the lists.
   D-SEM01B-7 keeps only the production reference source.
5. **Changed existing test inputs and assertions (flagged).** `test_the_desk_entry_use_evaluates_the_recorded_review_through_use_policy`
   now passes the exact ref (intent kept: tenant, absent ID, wrong kind and a hold are still judged).
   `test_an_unresolved_reference_is_refused[workload_binding]` creates its accepted profile over a view carrying
   that workload. Two `test_retrieval.py` tests index the declared counterexample (one under another module
   type, so their hits are unchanged). The real-view test of `test_intake_evidence.py` scopes its profile as its
   view. The fixture views (`FixtureEvidence.add`) carry the pinned profile's scope and workload binding unless
   given. No pinned fixture, digest or expected packet value changed.

## Consequences

- A trace that says its contrary space is complete has every declared counterexample searchable for the
  queried concepts it is about.
- An entry's use is judged only for the review it names exactly; production manifests must cite
  `use_scope_ref(review)`.
- Profiles can no longer claim a population, source, jurisdiction or workload beyond their evidence.
- NIT-1..7 of the re-review are not addressed in this round.

## Revisit trigger

A packet field saying what a counterexample or a manifest use scope covers; a versioned F1 `UseScope`
identity; the operator's answer on D-SEM01B-5.
