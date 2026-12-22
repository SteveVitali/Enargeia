# ADR-140: Candidate triage and exact per-use admission

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC01B (123), branch `disc01b-work` from cf6665de
- **Requirement ids:** REQ-POL-0007, REQ-P2-DISC-0004 (engineered and fixture-verified layers;
  the staging-verified and later legs stay at their gates, D-DISC01B-2, D-DISC01B-4)
- **Spec:** docs/tickets/123_DISC01B__candidate-triage-and-exact-per-use-admission.md (AC1, AC2,
  AC-UI, AC-AUTH); packet `docs/build/planning/v09/packets/DISC01B/` (06 §§3, 5; 10 §§3-7, 17;
  E201 `x-operation-contracts/36..42`, C201-UI06, `AdmissionProposalDraft`, `UseReviewRequest`,
  `ReviewInput`; F1 `UseEvaluation`, `UseScope`, `semantic_invariants`); ADR-133 §5, ADR-136 §7,
  ADR-139 §1

## Context

C201-UI06 owns seven operations: the candidate list, detail and history reads, triage, an exact
use review (`/use-evaluations`), an admission proposal draft and an activation command. The
landed owners give: the source catalog (catalog objects, readiness/health refused in revisions,
`bind_source`, DISC01A); the sole policy registry and evaluator with the F1 lifecycle
(`discovered` ... `qualified` → `active`, quarantine, suspension, retirement), appointment
authority, holds, decisions and `evaluate_use` (FUND04, REPAIR01A, OPS03); the shared command
protocol (ADMIN01B). C201 §5 asks for four independent axes (catalog readiness, per-use
admission, health, evidence availability) and forbids any metadata-to-data shortcut. The F1
evaluator admits an operational act (recurring acquisition, serving) only for an `active`
resource version, so an activation cannot rely on a permitting evaluation of that act.

## Decision

1. **A library and an owner.** `engine.admission` (layer `admission -> source_catalog,
   use_policy, control, codec`) holds `CandidateAdmission`, the in-process desk (one lock; the
   catalog and registry never call back). `engine.workbench.admission.CandidateAdmissionOwner`
   installs `c201_ui06_4..7` with `with_handler` under the one purpose `candidate admission` and
   serves the three reads; `Runtime.admission` is `None` in the shipped runtime (typed 503).
   No second registry, evaluator, hold store, codec or validator: every F1 fact goes through
   `PolicyRegistry` and `evaluate_use`; digests through `engine.codec` and `body_sha256`.
2. **Candidates are catalog objects.** The list and detail use the catalog's own documents and
   provenance projection; the detail's `ResourceState.lifecycle` is the catalog readiness, health
   stays the catalog document's, the per-use axis is one link per bound F1 resource version
   (`use_resource:<F1 lifecycle>`), use review (`use_review:<act>:<result>`), proposal and
   activated use (`reliance:<state>`), with the registry epoch (`f1_policy_epoch`), and evidence
   availability is `partial` with `rows_not_acquired` (AC1).
3. **Triage writes no F1 record.** `approve` advances the catalog readiness one metadata-review
   step through the new `SourceCatalog.advance_readiness` (`discovered` → `provenance_checked` →
   `access_reviewed` → `rights_reviewed`) only when every F1 resource version bound to the
   candidate already stands at that stage or later in the registry (the assessor's recorded
   review; readiness never runs ahead). Past `rights_reviewed` it is `sample_run_required`: only
   an actual sample run (DISC03) may reach `sampled`/`qualified`. Other decisions are recorded
   with no change. The F1 metadata-review transitions themselves are recorded by the policy
   registry's appointed actors (FUND04's writer); no UI06 operation records them (D-DISC01B-5).
4. **Binding is the triage's citation.** An `approve` that cites an F1 `SourceResource` version
   in `readout_refs` (an E201 VersionedRef: kind `F1.SourceResource`, the F1 schema URI, id,
   version and the SHA-256 of the recorded body's canonical bytes) binds that resource id to the
   candidate through `SourceCatalog.bind_source` (the production caller D-DISC01A-6 named): the
   registry records the source identity (appointment-checked, restrict-only) so holds follow
   every recording of the candidate (D-REPAIR01A-2). A resource id is bound to one candidate.
   Recording the `SourceResource` itself stays the registry's writer (no UI06 route).
5. **Use review is the exact tuple.** `c201_ui06_5` validates the closed F1 `UseScope`, refuses a
   stale `expected_policy_epoch` (412), requires a cited instrument and one lineage version per
   scope resource (in the scope's order), requires every resource to be bound to the caller's
   candidate, and builds the server-classified `UseRequest`: each input's fields are the native
   fields of the scope's field policies covering it, its role `value`, and the purpose class
   comes from an operator-supplied map (a purpose it does not name is refused, never guessed;
   D-DISC01B-6). The sealed evaluation (permit, deny or needs-review) is recorded; its receipt
   names it as an unversioned F1 `UseEvaluation` (AC2).
6. **Activation relies on current decisions and a current admissible review.** `approve` of an
   `admit` proposal by its named review owner executes the F1 transition `qualified` → `active`
   (or a resumption from `quarantined`/`suspended`) through `record_transition` when: every cited
   F1 `AdmissionDecision` (exact digest) is effective, not superseded, unexpired, names the
   resource and has exactly the proposal's scope; and the cited use review is of exactly that
   scope, at the current epoch (a permit also unexpired), and is a permit or names only the
   reasons the activation itself removes (`lifecycle_not_admitted`; for a paused version also
   `resource_unavailable`). The F1 transition's `use_scope_ref` is the proposal version, its
   decisions the cited ones, its evidence an `operator_decision` reference to the proposal's
   digest, its role `accountable_operator` (registry-checked). `reject` of an active version
   suspends it. The review owner may not have authored any version of the proposal
   (`self_review`): author and approver are independent.
7. **Reliance (REQ-POL-0007).** `reliance` re-evaluates, with the sole evaluator now, the exact
   request each activation relied on: a withdrawn, superseded, expired or newly held term makes
   it `review_required` (prior records kept, never treated as current); a paused version is
   `paused`; resumption needs a new current review and a new decision.
8. **Proposals are drafts.** `c201_ui06_6` appends an immutable `AdmissionProposalDraft` version
   (`logical-artifact/1` digest; `expected_previous` compare-and-set; tenant-owned; no F1 write).
   The kind `AdmissionProposalDraft` is installed with `with_kind` for its immutable read only;
   its author permission is the owning command's, which the generic authoring create never grants.
   The proposal store answers the registry's stored-kind question for its own artifacts.
9. **Tenant scope.** A candidate is admitted only by its catalog record's tenant: a shared one is
   403 `platform_scope_required` (D-OPS03-10), another tenant's 403 `record_of_another_tenant`.
   Another tenant reads the candidate's catalog document (provenance withheld) and none of its
   admission records (`admission_withheld`, an empty history). Use reviews and proposals belong to
   their tenant; another tenant's are refused as unbound or absent, never disclosed.

## Consequences

- The four axes are independently testable: triage changes readiness only; activation and
  suspension change the F1 lifecycle only; nothing here changes health or returns a row.
- One-owner tenants (the shipped identity has no membership endpoint) cannot activate over HTTP
  until a second member exists (D-DISC01B-3); the route tests stand a second member in with a
  fixture membership move, never identity evidence.
- The desk, its proposals and reviews are process-local (D-DISC01B-1); grants follow F-018
  (D-OPS02-1).

## Alternatives

- Triage records the F1 transitions itself: rejected, the `LifecycleTransition` needs decision
  versions and evidence a metadata triage does not have; inventing them would be a second writer
  of policy content.
- Activation relies on a permitting evaluation of the activated act: impossible for operational
  acts before activation (the evaluator's lifecycle rule).
- No author/approver independence (one-owner tenants could activate): rejected by E201's
  `x-semantic-guards` ("independent author/evaluator/approver").

## Revisit trigger

Multi-member tenants (ADMIN02), the platform-scope rule (D-OPS03-10), a durable desk (D-DISC01B-1)
or an operator ruling on the readings in §§3-6 (D-DISC01B-6).
