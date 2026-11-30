# ADR-117: A later RB7 always finishes, lost context is always fenced, and RB7 cites only current decisions

- **Status:** Accepted
- **Date:** 2026-11-30
- **Ticket:** OPS01 (118), repair round 3 after the review and audit of the faithful RB7 (ADR-116)
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-115 §1 (an unreadable head no longer leaves only the ordinary denial), ADR-116
  §1 (the retired list), §2 (the citation rule), §4 (headless admitted scopes), §5 (the durable
  record) and §7 (history of a retired scope). ADR-110 to ADR-116 stay as written.
- **Spec:** G5 §3 (`control_protocol.request_context.loss_or_expiry`: "a new custodian may only
  run existing blocked-head fencing and supported recovery ... RB7 reset/readmission or offline
  applies ... No ... fresh key/budget"; `recovery_lock_ownership`; the retention paragraph:
  "Permission to keep immutable intent evidence is separate from payload"), G5-OPS-03 ("Negative
  read does not prove absence; CAS fencing resolves or remains blocked"), the RB7 runbook row,
  J1 §3 lock order, the J1 `document` comment ("immutable evidence, not current authority.
  Current pointers ... are writer-owned").

## Context

A fresh review and an adversarial audit of ADR-116 found no way to release what must stay denied,
but four liveness or safety gaps (RB7 wedged after the last retirement; a dropped first create
wedged a later RB7; a `global_deny` whose head read failed left no recovery fence, so a plain
unblock reopened the original; RB7 accepted superseded or revoked citations), several minor gaps
and 27 surviving mutants. The audit's probes (P01-P20, HR1, HR2) reproduce most of them.

## Decision

1. **A later RB7 can always finish (MAJOR 1).** An RB7's `retired` list (sorted, unique, not
   empty) must *cover* the deployment's non-retired inventory, and may also name scopes that are
   already retired and still mirrored for this deployment on the old incarnation (an aborted RB7
   retired them). Anything else is `coverage_incomplete`. RB7 (re)fences *every* listed scope with
   its own retirement evidence and blocked head, so its record and outcome name them all. From any
   partial state (some, all or none of the old scopes retired; new scopes admitted or half
   admitted) the recovery owner fences again (`global_deny`), fences abandoned intents
   (`fence_abandoned`) and runs an RB7 that retires the inventory plus what was already retired.
   Over HTTP that is a new plan version naming the same scopes, validated, then `arch_c15_5`.
   **The controller's own budget scope is never retired** (`controller_scope` refusal; RB7's
   inventory excludes it): its G4 root budget runs this and every later recovery, and G5
   `loss_or_expiry` forbids a fresh budget; retiring it would strand the controller's claim
   behind a permanently denied scope. Its mirror moves with the others at the finalize, it stays
   unreleased until an ordinary mutation, and it is neither retired nor admitted in the record.
   The HTTP fixture mirrors it, so it was retired before (flagged below).
2. **A headless admitted scope is fenced by create-if-absent (MAJOR 2).** `fence_abandoned` on a
   scope whose mirror has no head (revision 0, nonce `ABSENT_HEAD`) fences an unreadable head by
   the create-if-absent write of a coarse blocked first head (revision 1, no snapshot). A late
   create of the lost session then answers 412 and never lands; if it had landed first, this write
   answers 412 and the landed head is read and fenced as usual (bounded attempts); if nothing can
   be read or written, it stays `unknown`. A negative read is never taken as absence.
3. **Lost context is fenced without reading the head (MAJOR 3).** When `global_deny` cannot read
   the deployment head, the same transaction that commits the denial records a **lost-context
   marker**: the coarse blocked deployment envelope one revision above the recorded head, with a
   new nonce, under the same fence evidence ID and record type, never written. `fenced_sql` matches
   it like written fence evidence, so only RB7 lifts it. RB7 may cite the marker's nonce while the
   direct head is still the recorded head it was taken over (the marker's revision is the recorded
   revision + 1 and the direct ETag is the recorded ETag); otherwise `fence_differs` or
   `revision_conflict`. `recovery_check` finds that marker (`lost_context_fence`) when the direct
   head is not blocked; the frontier then refuses (`fence_not_current`), the decision is
   `reset_only` and it cites the marker, which `arch_c15_5` passes to RB7. A late write that moved
   the head after the marker unbinds it: the operator fences again from a readable head.
4. **Citations are current decisions (MAJOR 4).** Exact rule (`readmission.CITED_TYPES`,
   `citation_problems(conn, definition, now)`), using only installed currency fields and edges:
   - F1/F6 (`g2_contract.validated_record`): the type is `F1.AdmissionDecision`,
     `F1.UseEvaluation` or `F6.RetentionDisposition`; the record is the `semantic_head` of its
     object in its scope; no `record_edge` with role `supersedes` or `corrects` names it as the
     parent; no `knowledge_closure` names it as the prior; and its own body permits at `now`
     (`record_state = effective` and `hard_expires_at` null or later; `result = permit` and
     `valid_until` later; `decision` in `retain`/`restrict_retained` and `hard_expiry` null or
     later). A missing member does not permit.
   - G3 (`j1_contract.document`): the type is `G3.Principal` or `G3.Membership`, and the document
     is the current pointer (`principal.document_id` / `membership.document_id`) of an `active`
     principal, or of an `active` membership whose principal is `active`.
   Rows the writer cannot see (another tenant's, under row security) are not current. The fixture
   seeds two such decisions (`CITED`); definitions cite them by default.
5. **Only the RB7 mutation itself is a hold.** `Mutation(..., hold=)` accepts exactly a
   `DeploymentMutation` (type identity, so neither a duck-typed object nor a subclass), runs only
   that hold's own context of the scope (identity), and admits only with that RB7 hold's own
   definition of the scope (identity); a non-RB7 hold never admits. Admission T1 authenticates
   (context, actor and approval, the hold; no lock) before it answers `scope_reused` or
   `citation_invalid`.
6. **Records and outcomes are exact.** `readmission_record` names the scopes whose retirement
   evidence carries that RB7's own request fingerprint (not the head's incarnation), and the
   admitted scopes are the non-retired mirrors on the new incarnation under its manifest digest. A
   retirement whose commit acknowledgement was lost is resolved by reading its evidence, so
   `ControlOutcome.retired` never omits a committed retirement. Each blocked retirement head must
   advance past the mirrored revision (`revision_conflict`). **Correction of ADR-116 §5**: the
   manifest bytes are *not* stored, because G5 keeps the intended snapshot payload out of the
   database and J1 catalogues no record type for it. The durable record of an RB7 is: the RB7's
   `G5.ControlMutation` evidence (operation, incarnations, fingerprint); one retirement record per
   retirement (the blocked head, naming that fingerprint); the readmission record (the ready
   deployment head, naming the manifest digest); and the admitted scopes' control rows (policy
   epoch, control basis, review time, barrier). The decisions an RB7 cited and its loss statement
   are bound only by the manifest digest every new head names; the readable text is in the
   receipt and history (in memory until D-OPS01-7). `Readmission.lost` is the constant every RB7
   manifest states.
7. **A retired scope's history is a labelled audit read.** G5 keeps immutable intent evidence
   apart from payload; what RB7 loses is the scope's data history and replay. So
   `/v1/engine/barriers/{retired}/history` still serves the control evidence, as a page with
   `completeness: partial` and the omission code `scope_retired_history_and_replay_lost`.
8. **One enforcement point for the reviewed RB7 decision.** The library enforces the structural
   rules (recorded fence, direct head, never-fenced incarnation, current citations) but cannot
   read the reviewed `reset_only` decision, which lives with the workbench recovery owner
   (`RehearsalBook`, process-local until D-OPS01-7). The only production caller that passes
   `recovery_fence` is `engine/workbench/operations/database.py` (`arch_c15_5`, after the reviewed
   decision, its validation and the plan check); `test_rb7_decision_binding.py` fails when any
   other production module does.

## Mutation evidence

Receipts: `docs/build/reports/OPS01-proof/repair-round-3-mutants.json` (runner
`repair-round-3-mutate.py`), the RB7 set (`rb7-mutate.py`) and the round-2 set
(`repair-round-2-mutate.py`) re-run on this tree. Equivalent mutants and their arguments:

- **audit-R01** (`retired_sql` without `phase = 'blocked'`): only `_record_retirement` writes
  `retired-scope:` documents, always blocked envelopes, so the predicate selects the same rows.
- **audit-R02** (`scope_retired` unreadable answered open): `SELECT EXISTS (...)` returns exactly
  one non-null boolean, so `row is None` never happens; an error raises instead.

## Flagged test changes (intent kept)

- `test_recovery_fence_pg::test_global_deny_records_the_fence_evidence_before_its_head_write`: an
  unreadable head now leaves the incarnation fenced (it asserted "not fenced"). Kept: nothing is
  written to the witness.
- `test_cross_scope_operations_pg`: the RB7 tests retire the inventory without the controller's
  own scope (`_retirable`), and the barrier lists after RB7 include that kept scope. Kept: RB7
  retires every old data scope, readmits new ones and lists no retired scope.
- Support: `ControlWorld.deployment_request` retires the inventory without `OPS_SCOPE` by default;
  `ControlWorld.definition` cites the seeded current decisions (`CITED`; it cited `vr-policy` and
  `vr-retention`, which are not current decisions under §4); `seed_control_database` seeds them;
  the current-control conftest gains `connect_writer`.

## Consequences

The four major findings and the minor ones are closed at the engineered/fixture layer. A partial
RB7 is never a permanent wedge, lost context is never reopened without RB7, and RB7 admits only
from current decisions. Still at their gates: the witness service, custody, transport and
credential retirement (D-OPS01-4), the preparation route and durable proposal store (D-OPS01-7),
cross-request resume (D-OPS01-8) and the staged RB7 with the recovery owner's actual decisions
(D-OPS01-10). The shipped runtime connects nothing: every operations route is still a typed 503.

## Alternatives considered

- **Allowing an empty `retired` list:** rejected; a recovery should name what it retires, and
  naming the already-retired scopes keeps the plan, the request and the record identical across
  retries.
- **Retiring the controller's own scope (justifying it):** rejected (§1).
- **A new J1 record for the manifest or a lost-context fence:** rejected; pinned definitions. The
  marker reuses the catalogued `G5.WitnessEnvelope` shape of a blocked head.
- **Writing the marker head blind over the recorded ETag:** rejected; it would write a head
  nobody read. RB7's own conditional pending write is the first write over that head.
- **Hiding a retired scope's history:** rejected; G5 keeps intent evidence for audit, and a
  label states the loss.

## Revisit trigger

D-OPS01-7 adds the preparation route or a durable decision record (the library could then check
the decision itself), a J1/G5 manifest or retirement record is adopted, F1/F6/G3 publish a
different currency rule, or OPS04 stages RB7 (D-OPS01-10).
