# ADR-116: RB7 retires every old scope and readmits new scopes with a new baseline

- **Status:** Accepted
- **Date:** 2026-11-30
- **Ticket:** OPS01 (118), continuation for DEFERRALS D-OPS01-11
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-115 §5 (the interim in-place, offline RB7 is replaced where the faithful
  readmission succeeds) and the readmission clause of ADR-115 §1's `fenced_sql`; ADR-114 §5
  (RB7 readmits *new* scopes, not every old scope). ADR-110 to ADR-115 stay as written.
- **Spec:** G5 §3 ("If adequate permitted ceilings/dedup/current-intent evidence cannot survive,
  do not reuse the old order scope: retire it, readmit a new scope/baseline and expose a reset";
  "No unconditional PUT, delete/recreate of current head"; the cross-scope paragraph), the G5
  runbook row RB7 ("do not restore old data for service. Retire old scope/credentials; establish
  new source/use and account ownership/provider entitlement decisions from current authorized
  evidence and a new baseline, with explicit history/replay loss"), J1 §3 lock order

## Context

ADR-115 §5 made RB7 an in-place readmission of the *same* scope IDs that stayed offline (the
deployment denied, the new incarnation fenced), because nothing retired the old scopes' data.
D-OPS01-11 owes G5's faithful RB7. The coordinator decided (ledger) that the new scopes'
definitions are operator-supplied request inputs at the fixture layer, nothing inferred, with
every cited F1/F6/G3 reference checked where an installed registry can check it; the real
recovery owner's decisions and staged qualification stay with D-OPS01-10 at OPS04. No J1/G2
schema object may be added (pinned definitions).

## Decision

1. **The RB7 request** (`DeploymentRequest`, `recover_incarnation`) carries `retired` (the old
   scope IDs, sorted, exactly the non-retired inventory at the global deny) and, per new scope,
   an admission `RequestContext` and a `ScopeDefinition`. `problems` refuses a retired list that
   is empty, unsorted or repeated; a new ID equal to a retired one (`scope_reused`);
   definitions that do not align with the new scopes (`definitions_mismatch`); an admission
   context that is not a first head (`not_an_admission`: expected ETag `ABSENT_HEAD`, revision
   0); a definition whose control basis is not the intended snapshot reference
   (`definition_mismatch`); and, on any other cross-scope request, retirements, definitions or
   absent-head contexts (`retirement_outside_readmission`).
2. **New scope definitions are request inputs** (`engine.current_control.ScopeDefinition`):
   policy epoch, control basis (equal to the new head's snapshot reference), review time, the F6
   semantic barrier and the sorted decision references. The controller infers none of them. At
   the global deny and again at each admission's T1 every cited reference must be an installed
   F1/F6 `g2_contract.validated_record` or a G3 `j1_contract.document` (`citation_invalid`
   otherwise). The definitions are fingerprinted: they are part of the readmission manifest
   (§5), the deployment head's snapshot, whose digest every new head names.
3. **Create-if-absent witness write.** `WitnessWriter.create_if_absent(key, envelope)` writes a
   key's first head only while no head exists (412 otherwise). `Controller.cas` routes an
   expected ETag of `ABSENT_HEAD` (`"@absent"`) to it, and treats a written answer whose ETag is
   that marker as unknown. There is still no unconditional put and no delete. The test
   witness's `compare_and_set` refuses the marker as an ETag.
4. **Retire, then admit, on the deployment-exclusive path**, after the deployment pending
   write (ADR-114 §2), each in code-point order, every step under the hold's rechecks (the
   direct deployment head is still this pending head before each scope; the database side,
   actor, approval and G4 root claim in each transaction):
   - **Retire** one old scope: read its latest direct head; in one transaction (scope row
     locked, guard, hold, mirror on the old incarnation, no open intent) commit the immutable
     retirement evidence of the blocked head about to be written (a `G5.WitnessEnvelope`,
     `retirement_document_id`: deployment, scope, nonce), the mirror pending and
     `control_available = false`; then compare-and-set that latest head to the blocked head
     (bounded 412 retries, each with its own evidence); then record the head in the mirror. The
     scope is retired from the moment its evidence commits, whatever the write's answer. A lost
     answer is `retire_unknown`, resumed in the session by a fresh read (our blocked head:
     recorded; another readable head: fenced again; unreadable: still unknown).
   - **Admit** one new scope through the whole per-scope protocol in admission mode
     (`Mutation(..., hold=, admit=)`, only on an RB7 hold): T1 first inserts the scope row from
     its definition (denied, its barrier) and a headless mirror (revision 0, nonce
     `ABSENT_HEAD`, snapshot digest of no bytes `ABSENT_SNAPSHOT`, the manifest's coverage),
     refusing an ID that exists or was retired (`scope_reused`) and a citation no registry holds;
     the pending write is the create-if-absent; T2, the ready write and T3 are the ordinary
     protocol. A new head cannot be read before it exists, so a resumed admission whose head is
     unreadable issues the same conditional create again (an earlier write that landed answers
     412 and is then read as ours); nothing is inferred from a missing head.
   - A single-scope T1 on a retired scope refuses `scope_retired`.
5. **Coverage, finalize and the explicit loss.** The RB7 coverage manifest
   (`readmission_manifest`) is the new scopes plus `readmission`: the old incarnation, the
   retired scope IDs, the definitions and `lost: ["history", "replay"]`. Before the ready write
   and again in the finalize every retired scope must still be retired, denied, pending and
   mirrored at exactly the blocked head this mutation wrote, and in the finalize its fresh direct
   head must still be that blocked head (`coverage_mismatch`). The finalize locks the retired and
   admitted scope rows in one code-point order, then the deployment row; switches the active
   incarnation and *every* mirror of the deployment (the J1 foreign key names the active
   incarnation; retired mirrors stay retired); records the readmission record (the ready
   deployment head, `scoped_ref("readmission", deployment, new incarnation)`); and sets
   `blocked` to the intended value, so an RB7 that intends service reopens the deployment only
   here, when every new scope matches the one manifest. `readmission_record` reads the retired
   and readmitted scopes, the incarnations, the manifest digest and the loss back. J1 has no
   catalogued G5 reset record, and `G5.RestoreManifest` requires backup members RB7 does not
   have, so the loss is stated in the fingerprinted manifest and its durable record is the
   readmission record plus the retirement records; no record type was invented.
6. **Exclusions.** `retired_sql` / `scope_retired` are the one spelling of "retired". Retired
   scopes are excluded from the cross-scope inventory, the test support inventory, the intent
   frontier (`capture_frontier`), the barrier list and release: the release gate denies a
   retired scope whatever its control row says. `fenced_sql` no longer matches readmission
   records (ADR-115 §5's interim), so the new incarnation is not fenced. An RB7 that stops at
   any step leaves the deployment denied; the old incarnation stays fenced.
7. **Workbench.** `arch_c15_5` under a reviewed `reset_only` decision runs the live readmission
   request, which carries the new scope definitions (the E201 `ReviewInput` is closed;
   preparing that request through a route stays D-OPS01-7). The request must retire exactly the
   plan's scopes (409 `readmission_request_differs`), and every retired and new scope must be
   visible to the grant (404). Added Problems: `scope_reused` 409, `citation_invalid` 422,
   `scope_retired` 409. `ControlOutcome` names the scopes it `retired` (evidence committed) and
   `admitted` (only when completed); the readmission run's digest binds both, and the history
   entry says which scopes were retired and readmitted and that the old history and replay are
   lost (counts replace names past 256 characters), or that the deployment stays denied. A
   retired scope stays readable by ID with lifecycle `retired`; the barrier list omits it. The
   view's RB7 group ("Retire every scope and readmit new scopes (RB7)") names the scopes it
   retires and states the loss. `MemoryControlState.readmit` mirrors this. The shipped runtime
   still connects nothing: every operations route is a typed 503.

## Flagged test changes (intent kept)

- `test_cross_scope_pg::test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence`:
  the deployment is `(inc-2, False)` and the new scopes are released (it was `(inc-2, True)`,
  nothing released); the old scopes' T1 now refuses `scope_retired` (it was `deployment_denied`).
  Kept: the old scopes never serve again and late writes of the old incarnation are fenced.
- `test_recovery_fence_pg`: `test_rb7_runs_only_from_the_current_fence_its_decision_read` and
  `test_mixed_case_and_punctuation_scopes_run_cross_scope_and_rb7` end `(inc-2, False)` (was
  `True`); `test_an_aborted_rb7_is_never_undone…` makes the authority fail for the second
  *admitted* scope (it named the second old scope, which RB7 now retires instead of mutating);
  `test_an_in_place_readmission_stays_offline_and_never_serves_old_data` is replaced by
  `test_rb7_never_serves_the_old_scopes_and_reopens_only_the_new_ones` (same defence in depth:
  an old scope cleared behind the protocol's back is never released).
- `test_recovery_pg::test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents`: the
  registry after RB7 names the readmitted scopes (G5: a scope change updates the registry).
- `test_cross_scope_operations_pg`: `test_rb7_readmits_every_scope_into_the_new_incarnation`
  expects `(inc-2, False)`, the new scopes released and listed, and the history text naming the
  retired and readmitted scopes (was `"reset and readmit: completed"`);
  `test_rb7_is_refused_without…` names the differing plan through `retired=` (it used
  `scopes=`, which now names the readmitted scopes); `test_a_cross_scope_unblock_never_lifts…`
  ends `(inc-2, False)`.
- `test_recovery_rehearsals_pg::test_validation_needs_the_fence_and_records_the_decision`: the
  recovery-fence barrier reason no longer mentions an in-place RB7 (kept: the fence has its own
  label, distinct from an ordinary denial).
- `frontend/tests/browser/operations-control.spec.ts`: the RB7 group's name and copy; the
  rehearsal draft now names `scope-a` and `scope-b` in `scope_refs` (it named none; RB7 retires
  exactly the plan's scopes).
- Support: `ControlWorld.deployment_request` builds a faithful RB7 request for
  `recover_incarnation` (retired inventory, new IDs `<old>.<new incarnation>`, fixture
  definitions); `ControlWorld.inventory` excludes retired scopes.

## Consequences

D-OPS01-11 is met at the engineered/fixture layer through the library, the shared HTTP handler
and the mounted view (in memory). These remain at their gates: the real witness service,
custody and transport (D-OPS01-4); operator preparation of live requests, including the new
scope definitions, through a route (D-OPS01-7); cross-request resume (D-OPS01-8); and the staged
RB7 rehearsal with the founder recovery owner's actual readmission decisions (D-OPS01-10).
Credentials of the old scopes are not rotated here (no credential store is connected: G3 and
D-OPS01-4).

## Alternatives considered

- **Deleting retired mirrors:** rejected; the writer has no DELETE and evidence is append-only.
- **A retirement column or a new J1 record type:** rejected; it changes pinned definitions.
- **`G5.RestoreManifest` as the loss record:** rejected; its backup members would be fabricated.
- **Keeping in-place RB7 beside the faithful one:** rejected; an RB7 reusing an old scope ID is
  now refused, so the old data can never be readmitted.

## Revisit trigger

A G5/J1 reset or retirement record is adopted, D-OPS01-7 adds the preparation route, or OPS04
stages RB7 (D-OPS01-10).
