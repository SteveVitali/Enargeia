# ADR-239: The milestone guard judges current state, and omission never demotes a claim

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** PROOF03A (145), repair round 1, branch `proof03a-fix1` from 7c96642b
- **Requirement ids:** none (contributor only)
- **Spec:** the PROOF03A packet: O207 MP-RUN ("omission cannot demote claim"), MP-READ ("current
  unavailable/invalidated state"), MP-AUTHOR ("exact study and metric-policy bodies"), O208 BR-PROOF
  `phase_preconditions` (`run`: "adopted non-null criteria for that executed role"; `read`; `complete_claim`)
  and `phase_selection`; landing-boundary.md ("current revocation ... at each actual consumer")
- **Extends:** ADR-238 (§§4, 6, 7, 8 are amended here; §§1-3, 5, 9 stand), ADR-104 (the shared command protocol)

## Context

The independent review of PR #90 (CHANGES REQUIRED) and the adversarial audit found:
- **review MAJOR-1:** with no stored protocol, `MilestonePhases.admit` admitted a milestone-role run or lock as
  ordinary, ignoring the stored task kind and the submitted role;
- **audit M1:** the authoring pending list read the role study record's head, not the cited version;
- **audit M2, review MINOR-2:** the pending list was the authoring snapshot, so reads never showed invalidation,
  and runs never re-asked `CitedReferences` or `EvidenceAccess`;
- **audit M3:** a role with no threshold row ran with no adopted criterion;
- **audit M4:** BR-PROOF reads are GETs, and no trusted read phase reached them;
- **review MINOR-3, audit LOW-5/F10:** there were two complete-readiness seams, and a superseded protocol reached
  the readiness owner;
- **audit LOW-6:** the library milestone author accepted any operation ID;
- **audit LOW-7:** threshold metric names are not compared with policy entries.

## Decision

1. **Omission never demotes.** With no stored protocol association, a `run` or `descriptive_lock` whose stored
   task kind selects a milestone role (`role_of_task_kind`), or that submits a `milestone_role`, is 409
   `milestone_protocol_required` at `/input/milestone_protocol_ref`. A `read` in that state is still served but
   is milestone-bound: `MilestoneAdmission(read, milestone=True, pending=("milestone_protocol_required",))`.
   BR-PROOF read says "return authorized pending/incomplete inspection"; refusing a read would withhold it. A
   record with no association, no milestone task kind and no submitted role stays ordinary. A complete claim with
   none stays 409 `complete_readiness_unproven`.
2. **The cited study version itself** (`EvaluationDesigns._study_states`). Each role's study is judged by the
   exact version it cites:
   - `study_superseded` when a later version is its record's head;
   - `study_expired` when its `expires_at` is not after `now`;
   - `study_draft` when it has its own blockers (`protocol_blockers`, which decides a study's `draft`
     lifecycle).

   Each is a named pending item, so the protocol is a draft, not a refusal (ADR-238 §4's draft pattern). Reading
   (f) of D-PROOF03A-4 becomes "a role study version that is not runnable now is pending". At a run, the role's own
   `study_draft` blocks (`milestone_blocked:study_draft`). Its `study_superseded` and `study_expired` are left to
   `runnable_protocol`, which names them `protocol_superseded` and `protocol_expired`, as before.
3. **Current state at each ask** (`_milestone_state`). The pending list is recomputed from current records and
   seams every time:
   - by `_author_milestone` (stored as the head's `derived.pending`, the authoring record);
   - by `milestone_pending` (a read, for the reading principal at `now`);
   - by `milestone_inputs` (a run or lock, for the acting principal at `now`).

   Outside references (`CitedReferences`) and lineage evidence (`EvidenceAccess`) are asked again each time.
   - **At authoring:** a non-confirmation is still refused (422, or 503 when unknown).
   - **At a read:** every non-confirmation is named (`reference_unresolved`, `reference_owner_unknown`,
     `evidence_inaccessible`, `evidence_access_unknown`).
   - **At a run:** a revoked answer is a shared blocker (409 `milestone_blocked:<reason>`, every role), and an
     unknown one is 503 (`reference_owner_unknown`, `evidence_access_unknown`).

   `milestone_pending` and `milestone_inputs` therefore take a required `principal_id`, and `milestone_pending`
   takes `now`. The recorded `lifecycle` stays the authoring one; the read names what holds now.
4. **The trusted read phase.** `CommandRegistry.read_invocation(operation_id, ...)` (in `engine.workbench.commands`,
   the one phase owner) selects a GET's BR-PROOF phase from the same `proof_phases` table and mints a
   `ReadInvocation`; a non-GET operation is refused (`ValueError`).
   - The shared authoring read (`CommandService.authored`) mints one and passes it to every kind owner's
     `AuthoredReader`, which now takes a fifth argument, `invocation: ReadInvocation`. The five other kind owners
     take it and ignore it.
   - The guard accepts a `read` phase only on a `ReadInvocation`, and any other phase only on an `Invocation`
     (else 503 `milestone_phase_untrusted`).
   - The evaluation design owner's authoring read of a milestone protocol goes through the guard
     (`EvaluationDesignOwner.milestones`, a `MilestonePhases`; a runtime may pass its own). Its omissions are the
     guard's states (current pending, then `role_chain_unavailable`), then `MILESTONE_DUTIES` on the head. A
     superseded version reads `["superseded"]` with no actions.
   - Changed assertion (intent kept): the proposed head's omissions were `MILESTONE_DUTIES`. They are now
     `["role_chain_unavailable", *MILESTONE_DUTIES]` (`test_a_protocol_is_authored_and_read_exactly`).
5. **One readiness owner: the provider's.** `MilestonePhases` no longer takes a `complete_readiness` argument. The
   shared submission hands the handler the very `provider.complete_readiness` it checked when it selected
   `complete_claim` (`Invocation.complete_readiness`; `None` on every other phase).
   - The guard answers 503 `complete_readiness_unavailable` when that object is absent or has no `judge`.
   - It then requires the exact current protocol before asking it: 404 `milestone_protocol_unresolved` (the
     original not-found result, BR-PROOF read/claim) and 409 `milestone_protocol_superseded`.

   Reading recorded for audit LOW-5: an unknown protocol is 404 once a readiness owner exists. Until then it is the
   503, which comes first, as the shared protocol already refuses before any owner runs.
6. **Adopted criteria per role.** A role with no threshold row has `criteria_unadopted:<its metric policy
   member>`. The protocol is a draft, and that role's run is refused (409
   `milestone_blocked:criteria_unadopted`). A role whose rows are all null was already blocked
   (`threshold_undefined`). Covering every gating entry of a role's frozen policy is not required; that is
   recorded for PROOF03B and the operator (D-PROOF03A-4 (j)).
7. **The library's one authoring entry.** `_author_milestone` refuses any `operation_id` other than
   `e201_authoring_create` (`MILESTONE_AUTHORING`; MP-AUTHOR's only operation) with `unavailable`
   `milestone_operation_untrusted`. The trusted `author` phase is a workbench concept, checked by the kind owner;
   the library checks the operation the phase is selected from.
8. **Metric names (audit LOW-7).** They are still not compared: E201 metric-policy entries use the closed E201
   `METRICS` vocabulary (`precision`, `recall`, `cash_cost`, ...), and O207 threshold families use their own
   (`correctness`, `pair_correctness`, ...). Only `human_work` and `cash_cost` occur in both, so comparing names
   would refuse nine of the fixture's eleven families. The binding stays index, unit, direction and value. The residual risk (a family label presented
   against another entry) goes to PROOF03B, which reads the family (dated note on D-PROOF03A-4 (b)).

## Consequences

- No consumer can demote a milestone-role act by omitting its association.
- A read shows invalidation, and a run never rests on a revoked reference, revoked evidence, a stale study or an
  unadopted role.
- The read phase reaches the guard only from the shared protocol, and the readiness owner is connected once.
- Every kind owner's reader takes one more argument.
- Reads and runs ask the seams again, so their cost grows with the protocol's references (a few dozen).

## Alternatives considered

- *Refuse a read that has no association:* rejected, because BR-PROOF read returns an incomplete inspection.
- *Refuse a superseded or expired study at authoring:* rejected, because a named draft blocker keeps ADR-238's
  pattern, and the run still refuses.
- *An optional phased reader beside `KindOwner.read`:* rejected, because it would give one owner two reads.
- *The guard keeps its own readiness seam that the runtime ties to the provider:* rejected, because nothing would
  enforce the tie.

## Revisit trigger

Reopen this decision when PROOF03D or PROOF03B lands, when a production `CitedReferences` is connected, or when
the operator answers D-PROOF03A-4 (b), (f) or (j).
