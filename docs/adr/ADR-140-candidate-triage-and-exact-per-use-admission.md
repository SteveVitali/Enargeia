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
3. **Triage writes no F1 record and no shared record.** `approve` advances the catalog readiness
   one metadata-review step through the new `SourceCatalog.advance_readiness` (`discovered` →
   `provenance_checked` → `access_reviewed` → `rights_reviewed`) only when every cited F1 resource
   version is already bound to the candidate and every bound, non-retired version already stands
   at that stage or later in the registry (the assessor's recorded review; readiness never runs
   ahead). Its approver may not have created or revised the candidate (`self_review`). Past
   `rights_reviewed` it is `sample_run_required`: only an actual sample run (DISC03) may reach
   `sampled`/`qualified` (D-DISC01B-7). Other decisions are recorded with no change. The F1
   metadata-review transitions themselves are recorded by the policy registry's appointed actors
   (FUND04's writer); no UI06 operation records them (D-DISC01B-5).
4. **Binding is a platform-scope act.** `CandidateAdmission.bind` binds exact F1 `SourceResource`
   versions (an E201 VersionedRef: kind `F1.SourceResource`, the F1 schema URI, id, version and
   the SHA-256 of the recorded body's canonical bytes, `body_sha256`) to a candidate through
   `SourceCatalog.bind_source` (the production caller D-DISC01A-6 named): the registry records the
   source identity (appointment-checked, restrict-only) so holds follow every recording of the
   candidate (D-REPAIR01A-2). The source identity is shared policy state, so no tenant grant binds
   (ADR-133 §5, ADR-139 §1): a tenant triage citing an unbound version is 403
   `platform_scope_required` (no other code, so nothing about other candidates is disclosed), and
   no route exposes `bind` until D-OPS03-10 defines platform scope. A resource id stays bound to
   one candidate; a new version is bound at any readiness. Recording the `SourceResource` itself
   stays the registry's writer (no UI06 route).
5. **Use review is the exact tuple.** `c201_ui06_5` validates the closed F1 `UseScope`, refuses a
   stale `expected_policy_epoch` (412; also when a write lands between the read and the seal),
   requires a cited instrument and one lineage version per scope resource (in the scope's order;
   taken as cited, D-DISC01B-8), requires every resource to be bound to a candidate of the
   caller's tenant, and builds the server-classified `UseRequest`: each input's fields are the
   native fields of the scope's field policies covering it, its role `value`, and the purpose
   class comes from an operator-supplied map (a purpose it does not name is refused, never
   guessed; D-DISC01B-6). The sealed evaluation (permit, deny or needs-review) is recorded; its
   receipt names it as an unversioned F1 `UseEvaluation` (AC2). It reads shared policy and writes
   only the tenant's desk.
6. **Activation relies on current decisions and a current admissible review, at platform
   scope.** `approve` of an `admit` proposal by its named review owner executes the F1 transition
   `qualified` → `active` (or a resumption from `quarantined`/`suspended`) through
   `record_transition` when: every cited F1 `AdmissionDecision` (exact digest) is effective, not
   superseded, unexpired, names the resource and has exactly the proposal's scope; every other
   resource of that scope is already `active`; and the cited use review, of the proposal's own
   tenant, is of exactly that scope, at the current epoch (a permit also unexpired), and is a
   permit or names only the reasons the activation itself removes (`lifecycle_not_admitted`; for a
   paused version also `resource_unavailable`). The F1 transition's `use_scope_ref` is the
   proposal version, its decisions the cited ones, its evidence an `operator_decision` reference
   to the proposal's digest, its role `accountable_operator` (registry-checked). `reject` of the
   `admit` proposal the current activation rests on suspends it; any other rejection is recorded;
   a proposal an activation rests on is never revised (`proposal_activated`), so a revision cannot
   shield the activated use from its suspension.
   The approver authored no version of the proposal and did not make the relied-on review
   (`self_review`: independent author, evaluator and approver). The F1 lifecycle is shared, so a
   transition is a platform-scope act: a tenant grant's approval or rejection that would execute
   one is 403 `platform_scope_required` (D-OPS03-10); the library's platform caller
   (`tenant_id=None`) executes it.
7. **Reliance (REQ-POL-0007).** `reliance` re-evaluates, with the sole evaluator now, the exact
   request each activation relied on: a withdrawn, superseded, expired or newly held term makes
   it `review_required` (prior records kept, never treated as current); a paused version is
   `paused`; resumption needs a new current review and a new decision.
8. **Proposals are drafts.** `c201_ui06_6` appends an immutable `AdmissionProposalDraft` version
   (`logical-artifact/1` digest; `expected_previous` compare-and-set; tenant-owned; no F1 write).
   The kind `AdmissionProposalDraft` is installed with `with_kind` for its immutable read only;
   its author permission is the owning command's, which the generic authoring create never grants.
   The proposal store answers the registry's stored-kind question for its own artifacts.
9. **Tenant scope.** A candidate is triaged only by its catalog record's tenant: a shared one is
   403 `platform_scope_required` to every caller until D-OPS03-10 defines platform scope, another
   tenant's 403 `record_of_another_tenant`;
   every write of shared policy state (binding, F1 transitions) needs platform scope (§§4, 6). The
   transport head another tenant's precondition reads never counts this candidate's admission
   events.
   Another tenant reads the candidate's catalog document (provenance withheld) and none of its
   admission records (`admission_withheld`, an empty history). Use reviews and proposals belong to
   their tenant; another tenant's are refused as unbound or absent, never disclosed.

## Consequences

- The four axes are independently testable: triage changes readiness only; activation and
  suspension change the F1 lifecycle only; nothing here changes health or returns a row.
- Through the mounted workbench a tenant triages (readiness), reviews uses and authors proposals;
  binding and activation are refused until platform scope exists (D-OPS03-10). One-owner tenants
  also lack an independent second member (D-DISC01B-3); the route tests stand one in with a
  fixture membership move, never identity evidence, and drive binding and activation through the
  library's platform caller.
- A policy-store write whose outcome is unknown is re-raised as it is, so the shared protocol
  reports the outcome unknown and keeps the command's identity (never a refusal that frees it).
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
- Treating an F1 appointment as the platform scope for tenant-grant callers: not this worker's
  decision; D-OPS03-10 lists "an appointed role" as one of the operator's options.
- Keying bindings per tenant: the registry's source identity is one shared fact; a per-tenant key
  would let two tenants bind one resource id to two sources with no reviewed relation.

## Revisit trigger

Multi-member tenants (ADMIN02), the platform-scope rule (D-OPS03-10), a durable desk (D-DISC01B-1)
or an operator ruling on the readings in §§3-6 (D-DISC01B-6).
