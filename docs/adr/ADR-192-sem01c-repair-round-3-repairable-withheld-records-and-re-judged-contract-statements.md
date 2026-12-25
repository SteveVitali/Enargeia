# ADR-192: SEM01C repair round 3: repairable withheld records and re-judged contract statements

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM01C (135), repair round 3 (narrow), branch `sem01c-fix3` from the PR #80 head ca436008
- **Requirement ids:** REQ-EVENT-0001, REQ-P2-ALE-0001, REQ-P2-SEM-0005 (the SEM01C contract's AC1, AC2 and
  AC-AUTH as recorded by ADR-188)
- **Spec:** C202 §2-§4, §22-§24; 07 §4-§4.2; ADR-180 §3, ADR-188, ADR-189, ADR-190
- **Amends:** ADR-190 §2 and §4 (ADR-190 stays as written)
- **Inputs:** the narrow re-review of PR #80 at ca436008 (READY WITH MINORS: MINOR-1..3, NIT-1..6; surviving
  mutants Q5, Q7, Q8) and the round-3 brief.

## Context

ADR-190 §2 made every item command judge the current head's use before acting, as a read does. The re-review
found that this closes the repair and terminal paths of a withheld record (MINOR-1): a mapping withheld for a
superseded profile could not be revised onto the profile's new meaning, and a withheld extension draft could be
neither revised nor rejected, so it stayed pending with no terminal state. A withheld mapping could still be
rejected through the review book, so the two paths disagreed. It also found that the lineage back-walk and the
join review's `profile_reviewed` guard were unpinned (MINOR-2, mutants Q5 and Q7), and that a contract read did
not re-judge the seam statements its recording relies on (MINOR-3).

## Decision

1. **A withheld head refuses only the acts that rely on it (MINOR-1; amends ADR-190 §2).**
   - A **revision** is the repair: `MappingProposals.revise` and `OntologyExtensions.revise` no longer refuse
     because the current head is withheld. The new body passes the record's full `check`, which refuses a body
     that still cites what withheld the head (`invalid` with the reason, for example `profile_superseded` or
     `reference_unresolved`).
   - A **non-approving decision** closes or returns the record: `OntologyExtensions.decide` records `reject` and
     `request_changes` on a withheld head. A mapping's or join's `reject` through the review book was already
     recorded (their targets judge currentness only for `reviewed`), so the paths now agree.
   - An **approval** of a withheld head stays refused: `decide` with `approve` judges the head (`forbidden` with
     the reason); the mapping and join review targets refuse `reviewed` through `evidence_problems` /
     `review_problems`. `propose` and `join_diagnostics` also rely on the head and stay refused.
   - **Unknown control** still refuses every one of these acts (`unavailable`, 503). The shared function is
     `engine.semantic_proposals.unless_withheld(judge)`: it runs a record's `current_use`, lets `forbidden` pass
     and re-raises anything else.
   - **Precondition read.** `SemanticProposalsOwner.target_head` serves the head and its ETag for the revision and
     adjudication commands (`sem_c04_5`, `sem_c12_5`, `sem_c12_6`) under `unless_withheld`, because the
     precondition cannot see the decision in the body; the library refuses an approval of a withheld head at
     the handler (403). `sem_c04_6` and `sem_c04_7` keep the full judgement (403 with the reason). Unknown control
     is 503 for every item command. This differs from SEM01B's `target_head` (ADR-180 §3), which judges every
     profile item command: SEM01B has no extension or mapping repair to keep open, and its profile revision does
     not judge the head in the library either.
2. **A contract read re-judges its own seam statements (MINOR-3; amends ADR-190 §4).** `JoinContracts._statements`
   asks the references seam for each key pair's authority over the proposal's namespace evidence, the relation
   endpoints and each side's grain. `check` (recording) and `current_use` (every read) call the same function. A
   statement the seam no longer vouches for withholds the contract (`forbidden` with `key_authority_not_evidenced`,
   `endpoint_types_not_declared` or `grain_not_proposed`; 403 at `e201_semantic_joins_get`); an unknown seam answer
   is `unavailable` (503). At recording the key authority is now judged after all key-pair selectors and the
   type-repetition checks, so a body with several faults may name a different first code; no test relied on the
   old order.
3. **Pinned guards (MINOR-2, NIT-4).** Tests kill Q5 (`test_an_old_approval_never_approves_a_new_meaning`), Q7
   (`test_a_join_review_requires_its_profiles_meaning_reviewed`) and Q8
   (`test_every_listed_scope_member_can_show_two_scopes_disjoint`: `family_ids`, `source_refs`,
   `representation_versions`).
4. **Public names.** `engine.semantic_proposals` exports `unless_withheld`.
5. **Test changes (flagged).** No expected value of an unchanged behaviour changed. Three tests asserted the
   behaviour §1 replaces, and now assert the new behaviour:
   - `test_current_use.py::test_an_item_command_judges_use_as_a_read_does`: the revision leg, which expected
     `forbidden profile_superseded` from judging the head, now expects the revision's own body check to refuse
     it (`invalid profile_superseded`, the body still cites the superseded version); propose and join diagnostics
     keep `forbidden`.
   - `test_current_use.py::test_an_extension_command_judges_use_as_a_read_does`: likewise for the revision leg
     (`invalid reference_unresolved`); the approval keeps `forbidden reference_unresolved`.
   - `tests/engine/workbench/semantic_proposals/test_read_currentness.py::test_the_precondition_refuses_a_withheld_mapping_as_its_read_does`:
     `sem_c04_5` is now 200 on a withheld head (and 503 for unknown control); `sem_c04_6`/`7` keep 403.
     `test_the_precondition_refuses_a_withheld_extension` is replaced by
     `test_the_precondition_serves_a_withheld_extension_for_repair` (200, and 503 for unknown control).
6. **Reading for the operator** (D-SEM01C-7): a withheld record is repaired by a revision of the same record and
   closed by a non-approving decision; only acts that serve or approve it (propose, diagnostics, approval) are
   refused.

## Consequences

- A mapping over a superseded meaning is revised in place onto the new meaning; a withheld extension can be
  revised, returned or rejected. The record's history keeps the withheld version.
- Contract reads cost one more seam call per key pair plus three.
- Left as nits (recorded in the run ledger): NIT-1 (listing members broader than SEM01B's snapshot rule; recorded
  in D-SEM01C-7 since round 2), NIT-2 (mixed grains refused; fails closed), NIT-3 (`profile_reviewed` pointer
  `"/"`; cosmetic), NIT-5 (list cost, in process, D-SEM01C-1), NIT-6 (round-1 NIT-1 and NIT-2).
- A `ProposalRefusal` of kind `unavailable` raised by a mapping or join review target inside the shared review
  book reaches the review owner unmapped; this predates this round and is unchanged.

## Revisit trigger

SEM01B gains its own currentness answer for a cited profile version; the operator replaces the §6 reading
(D-SEM01C-7); or the durable store (D-SEM01C-1) adds a durable repair path.
