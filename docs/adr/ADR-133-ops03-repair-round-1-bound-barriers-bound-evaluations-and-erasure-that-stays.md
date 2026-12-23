# ADR-133: OPS03 repair round 1: bound barriers, bound evaluations and erasure that stays

- **Status:** Accepted
- **Date:** 2026-12-21
- **Ticket:** OPS03 (121) repair round 1, branch `ops03-fix1` from 2410d95f
- **Requirement ids:** REQ-POL-0002, REQ-POL-0005 (engineered and fixture-verified layers only;
  the staging-verified and live-executed layers stay at their gates, D-OPS03-4, D-OPS03-5)
- **Spec:** docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md
  (AC1-AC3, AC-UI); packet `docs/build/planning/v09/packets/OPS03/` (F6 §§2-6, the
  `/propagation_matrix`); ADR-108 (SourceHold reading), ADR-130, ADR-132
- **Amends:** ADR-130 §§2, 4, 6, 7, 8 and 10 as stated below; records ADR-132's acceptance

## Context

The independent review and the adversarial audit of dcfb5fc8..ae8a8a40 (LEDGER PHASE LOG
2026-12-21T23:26:07Z) found that a propagation run could clean up behind a barrier that did not
cover its directive; that a sealed evaluation of one output released another; that erasure was
read only from the version of the disposition the manifest pinned, so a later delete disposition,
a serve-only barrier or a retired barrier let an erased or withdrawn body come back through
replay, restore and release; that the impact traversal ran through other tenants' private
manifests and its `partial` bit disclosed them; and several minors (tenantless containment
driven by any tenant, recovery-read oracles, replay/restore without the tenant rule, residuals
under an unrelated disposition, an uncontrolled cache without its inventory, two current versions
of one durable record across scopes, `add_repair` discarding a step's answers, values the UI
fabricated, a version-exact resource barrier). Every probe was rerun on a copy of 2410d95f before
repair (the audit's 16 and the review's 3: 19 reproduce) and on this tip (17 refused; the two
that still pass are the non-asserting notice probe and the `SourceResource` append, see Nits). ADRs 130-132 are pushed, so they are
corrected here.

## Decision

1. **A run's barrier is bound to its directive (corrects ADR-130 §4).** `start_run` and every
   `advance` call `ProvenanceAuthority.barrier_binding` on the barrier's current version; an
   unbound barrier is `barrier_scope_mismatch` (409 through UI17) and nothing is started or asked.
   Bound means: the barrier's `directive_id` is the directive's `id` (a barrier without a
   directive fronts no run); every manifest in `affected_lineage_refs` is recorded; a tenant's
   barrier fronts only that tenant's manifests; and the barrier withholds each affected manifest,
   with its whole closure exactly as `release` checks it, at the `serve` gate (`FRONTING_GATE`)
   from every audience that could otherwise receive it (the closure's private tenant, or any
   audience for a shared output). A `product` barrier never fronts a run: it leaves releases for
   other products open. ADR-130 §4's "behind its own effective barrier" now has this meaning.
   `PropagationRuns.start`/`advance` take the binding check as a required argument, so the
   library cannot be driven without one.
2. **A release is bound to its evaluation (corrects ADR-130 §8).** Before the gate, `release`
   refuses (`Withheld("evaluation_inputs")`, the exact F3 `evaluation_unavailable` failure) a
   sealed evaluation whose `input_lineage_refs` do not name the released manifest, whose request
   scope does not name every resource and field policy the closure rests on, or, for a permit,
   whose governing `decision_versions` do not include every decision the closure names
   (`evaluation_gap`). Exact versions: a closure resting on a superseded decision or field policy
   needs a fresh evaluation (fail closed). A non-permit is still bound by lineage, resources and
   field policies and then answered by the gate (non-executable).
3. **Erased and withdrawn stay so (corrects ADR-130 §7).** `ProvenanceAuthority.withdrawal` is a
   per-manifest state: `erased` once any recorded version of the manifest's disposition ID
   decided `delete`, or once a completed run whose directive deletes it exists; else `withdrawn`
   while any run's directive stops, restricts or deletes it (outstanding or completed). Release,
   restore and replay consult it over the whole closure (`erased`/`withdrawn` for the manifest,
   `input_withdrawn` for an ancestor); no barrier state, retirement, newer disposition version or
   permission undoes it, and a re-release needs a rebuilt output under a new manifest version.
   Retention is decided by the current head of the disposition ID (the last recorded version;
   the pinned version must itself be known), and the gate records that head. `corrected()` covers
   `correct` and `replace`; `stop`, `restrict` and `delete` are withdrawals, not corrections.
4. **Impact runs over the caller's view (corrects ADR-130 §6).** `LineageBook.impact(...,
   visible=)` treats a hidden manifest as absent: never a root (`root_unknown`, as for an unknown
   ID), never expanded, no edge and no omission (a hidden parent adds no `parent_missing`).
   `impact_for` uses it; the `outside_caller_scope` omission is removed, so neither the result
   refs nor the `partial`/`succeeded` state says whether hidden lineage exists. The run's own
   impact (`run_impact`) stays the authority's whole graph.
5. **Tenant scope of containment (corrects ADR-130 §10).** No platform-scope authority exists in
   the contract: E201's grant scope always names one tenant and neither F6 nor C201-UI17 defines
   who may act for every tenant. So a tenantless barrier or a run behind one is never installed or
   advanced through UI17: 403 `forbidden`/`platform_scope_required` after the visibility check and
   before the control check (D-OPS03-10 owes the rule). A run is the caller's only when its
   barrier scope is visible and every manifest its directive affects is visible; otherwise 404.
   The recovery-runs read counts only the caller's own effective barriers and reports a
   disposition as resolved only when a manifest visible to the caller pins its ID (dispositions
   carry no tenant); unknown, another tenant's and non-retaining all read
   `retention_disposition_unresolved`. Replay and restore apply the release's closure tenant rule
   (`tenant_scope`, and nothing else is said about another tenant's output).
6. **Residual bases and uncontrolled copies (amends ADR-130 §5).** A residual may name only the
   current disposition of a manifest the directive affects, or, for a coarse residual
   (`coarse_scope`, `process_outcome`), the barrier's `control_retention_ref` (a coarse barrier
   survives on its own basis, F6 §5); otherwise the layer fails
   (`residual_<kind>:disposition_not_the_subjects`) before the precision rules apply. An
   `uncontrolled` report must inventory its layer's copy classes like a completed or retained one.
7. **One current version per durable record (amends ADR-132).** `semantic_head` is keyed per
   scope while record identity is database-wide; the store now takes a transaction advisory lock
   on the object's identity (two-key form, class `HEAD_LOCK_CLASS`, apart from the migration's
   single-key lock) and reads the object's heads in every scope; a head in another scope is a
   `StoreConflict` and nothing is written. No pinned SQL, grant or policy changes.
8. **One step or repair at a time.** `add_repair` refuses `run_busy` while a step is in flight,
   so a step's adapter answers are never discarded by a revision race.
9. **The mounted view sends only what the operator entered (AC-UI).** No zero digest, no witness
   or frontier derived from the deployment, no fixed required controls, elapsed bound, retention
   version or empty reference lists, no implicit `KnowledgeCut/current`. A versioned reference
   needs the operator's digest; the plan form asks for witness endpoint, intent frontier, required
   controls, maximum elapsed time, retention version and digest, scope and canary references; the
   impact form asks for the knowledge cut and shows its node and edge bounds as editable values;
   the containment form asks for the inspected digest and labels a cited reference as control
   basis (never containment evidence). The server still compares a checkpoint by kind, ID and
   version only (D-OPS03-6).
10. **A `resource_use` barrier binds every version of each resource ID** it names (corrects
    ADR-130 §2), as REPAIR01A's `SourceHold` does (ADR-108): the barrier is the stricter control
    and must not be narrower than a hold.

**Nits.** `max_notice_attempts` now counts the run's notice duties (a notice beyond it is
`budget_exhausted`). An interruption that is not a psycopg error after the last statement (a
`KeyboardInterrupt` at COMMIT) breaks the store and the registry fails closed; the exception
propagates unchanged. Recorded, not repaired: `BarrierBook.retire` takes `rechecks_passed` on the
caller's word (library only, no route; D-OPS03-6); `run_impact` traverses at a fixed depth of 3,
so a deeper lineage stays `depth_bound` and its run cannot complete (fail closed; D-OPS03-6,
D-OPS03-8); a `SourceResource` write has no head compare-and-set (audit nit): the registry
keeps no current resource version (each version is addressed exactly), so a restarted registry's
`RR@2` is an append of a distinct record, and restart-safe authority is OPS04's (D-OPS03-9). The
audit's `max_notice_attempts` probe asserts nothing (it passes either way); the count is pinned by
`test_the_notice_budget_counts_the_runs_notice_duties`.

**ADR-132 is accepted.** Its continuation was merged into the ticket branch (c1483f35) and the
operator's B71 answer routed its open legs (D-OPS03-9, D-FUND04-2 remainder) to OPS04 and let
OPS03 be marked ready. ADR-132 is pushed and immutable, so its `Status` line still reads
`Proposed`; this ADR is the record of its acceptance, as amended by §7 and the nits above.

**Readings rejected.** None of the review's or audit's findings was judged wrong.

## Changed existing tests (intent kept, flagged)

- `test_a_deleted_retention_basis_makes_the_binding_non_executable` is now
  `..._withholds_the_output_as_erased`: a delete disposition now withholds (`erased`) instead of
  returning a non-executable binding (§3, stricter).
- The release tests take `permit_for(world, manifest, *resources)`, an evaluation of exactly the
  released output (§2); before, a permit for LM-R1 released LM-A and LM-O2.
- `test_replay_outcomes_are_explicit` starts its correction run behind a barrier that fronts LM-A
  (§1); `test_affected_refs_outside_an_exact_artifact_scope_fail_the_layer` scopes its artifact
  barrier to LM-A's output (§1).
- `test_a_residual_its_disposition_forbids_fails_the_layer` makes the coarse disposition LM-A's
  own, so the precision rule (not §6) is what refuses (same message).
- `test_a_caller_sees_no_other_tenants_private_manifest_in_an_impact` asserts no
  `outside_caller_scope` omission (§4).
- `seed_world(found, tenant_id, now)` seeds the containment world in the signed-in tenant (private
  lineage, tenant barriers) because tenantless containment is refused (§5); the browser spec
  fills the new fields and asserts the sent bodies (§9).

## Consequences

Barrier-before-cleanup, the all-input release and no-resurrection now hold for the cases the
review and audit raised, each with a regression test that fails on 2410d95f and a removal mutant
that it kills (docs/build/reports/OPS03-proof/repair1-mutants.log). A product barrier can no
longer front a run, and a tenant cannot drive platform-wide containment through UI17 until a
platform-scope rule exists (D-OPS03-10). A restricted output is withdrawn for good at its manifest
version; lifting a restriction means rebuilding the output. The store and authority stay in
process and the readings stay provisional (D-OPS03-1, D-OPS03-6).

## Alternatives considered

- Accept a `null` `directive_id` with a recorded reason (review's suggestion): F6 allows a barrier
  without a directive, but nothing in the record states a reason, so it cannot be checked; refuse.
- Treat a containing `product` or `tenant_use` scope as always fronting: it leaves other products'
  or tenants' releases open, which is cleanup before a barrier for them; refuse.
- Read erasure only from the head disposition version: a later `retain` version would re-open
  erased bytes (F6: "Erased bytes remain unavailable"); any version's `delete` erases.
- Appoint platform-scope operators in the owner (like budget owners): invents an authority the
  contract does not define; refused and recorded instead.
- Bind one registry scope per database instead of the cross-scope head check: also closes the
  fork, but refuses legitimate independent scopes of unrelated objects; the per-object lock is
  narrower.

## Revisit trigger

The operator's REC.2 reading of D-OPS03-6 (the fronting gate and audience rule, product barriers,
permanent withdrawal, the evaluation-binding exactness), a platform-scope authority for tenantless
containment (D-OPS03-10), or a durable F6 store (D-OPS03-1).
