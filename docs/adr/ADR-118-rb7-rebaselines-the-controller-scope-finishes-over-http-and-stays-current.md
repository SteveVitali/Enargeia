# ADR-118: RB7 rebaselines the controller's scope, finishes over HTTP and keeps its citations current

- **Status:** Accepted
- **Date:** 2026-12-01
- **Ticket:** OPS01 (118), repair round 4 after the review and audit of ADR-117
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-117 §1 (the controller's own scope: kept *and rebaselined*, no longer "unreleased
  until an ordinary mutation"), §6 (the durable record), §8 (the enforcement point's guard), and
  ADR-004 (the CI job time limit). ADR-110 to ADR-117 stay as written.
- **Spec:** G5 §3 `control_protocol.request_context.loss_or_expiry` ("Abandoned intent with lost
  context cannot be declared successfully applied or used for selective continuity; RB7
  reset/readmission or offline applies. No regenerated payload from an old head/history ... fresh
  key/budget"), `current_intent_proof` ("Recovery fence first completed-denied ... no open intent
  excluded"; "Scope changes globally deny until current coverage/registry updates"), G5-OPS-02
  (oracle "No invented control record/history; containing service offline; fresh admitted scope
  only"), the RB7 runbook row ("do not restore old data for service. Retire old
  scope/credentials; establish new source/use and account ownership/provider entitlement decisions
  from current authorized evidence and a new baseline, with explicit history/replay loss"), the G5
  §3 retention paragraph ("do not reuse the old order scope: retire it, readmit a new
  scope/baseline").

## Context

A fresh review and an adversarial audit of b6ba6860 (ADR-117) found two major gaps and several
minor ones, with probes that reproduce them:

- **MAJOR A** (review MAJOR 1, audit F2). RB7's inventory excluded the controller's budget scope,
  so RB7 completed while that scope had an open lost-context intent (the deny checked only the
  retired scopes), and afterwards the scope's mirror sat on the new incarnation with its pre-loss
  control state: `fence_abandoned` plus an ordinary single-scope unblock (or HTTP `arch_c16_5`)
  released it. G5 forbids both: recovery excludes no open intent, a lost-context abandoned intent
  is never used for selective continuity, and RB7's oracle is fresh admitted scopes only.
- **MAJOR B** (audit F1). An RB7 that stopped after admitting a new scope could not be finished
  over HTTP: `recovery_check` refused every plan scope outside the operator's registry
  (`scope_not_registered`), and a plan without the admitted scope was `coverage_incomplete`.
- Minors: citations were checked only at the deny and the admission T1 (F3); a citation need not
  concern the admitted scope (F4); `controller_scope` was not a typed refusal (F5); the marker's
  binding, `_retirable`'s mirror clause, the lost-context revision clause, the first-blocked head's
  incarnation and five citation clauses had surviving mutants; `readmission_record.admitted` drifted
  after a later cross-scope mutation.

The coordinator decided to keep ADR-117's rule that RB7 never retires the controller's budget
scope (its G4 root budget must continue; G5 forbids a fresh budget), and that RB7 must refuse
while that scope has an open intent and must never release it from its pre-loss state on the new
incarnation, only through a fresh baseline.

## Decision

1. **RB7 keeps and rebaselines the controller's scope in the same run (MAJOR A).** An RB7 request
   names its `kept` scopes (`DeploymentRequest.kept`, sorted, a subset of `scope_ids`, in the
   readmission manifest as `kept_scope_ids`). At the global deny the kept set must be exactly the
   controller's own budget scope when the deployment mirrors it, and empty otherwise
   (`coverage_incomplete`); retiring it is still `controller_scope`. The deny's open-intent check
   covers the retired *and* kept scopes, so an open intent on the controller scope refuses RB7
   (`open_intent`) before anything is written; the recovery owner fences it (`fence_abandoned`)
   first. The kept scope then runs through the per-scope protocol on the RB7 hold in **rebaseline
   mode** (`Mutation(..., admit=definition)` over an existing head; only a scope the hold keeps,
   `DeploymentHold.rebaselines`): T1 authenticates, locks the scope row, refuses a retired scope,
   an unadvanced policy epoch (`policy_epoch_not_advanced`, also checked at the deny) and a
   citation that is not current, and resets the control row from its `ScopeDefinition` (policy
   epoch, control basis, review time, semantic barrier; denied); then pending → T2 → ready → T3
   over its current head into a ready head on the new incarnation that names the manifest. The
   finalize requires it settled like every admitted scope. So no scope of a readmitted
   incarnation carries pre-loss control state; afterwards a request naming the old incarnation is
   `revision_conflict`.
   *Why this satisfies G5:* the fresh baseline is the coordinator's "fresh admission through T1 →
   pending → T2 → ready → T3 with current citations", applied to the one scope G5 itself forbids
   replacing (`loss_or_expiry`: no fresh budget). It runs inside RB7's global deny, before the
   deployment reopens, so the scope is never served between RB7 and its baseline, and no
   later-step "baseline owed" state exists to wedge (a post-RB7 single-scope rebaseline would need
   an open deployment, and a later cross-scope deny would then block it). The epoch must advance
   because a baseline that reused or lowered an epoch could match a consumer's state from before
   the loss. The scope's G4 rows (root ledger, job, lease) are not "data for service"; they
   continue by design, as ADR-117 §1 records.
2. **A later RB7 finishes over HTTP (MAJOR B).** `DatabaseControlState.recovery_check` accepts a
   plan scope outside the registry only when an RB7 of this deployment admitted it from the
   registry's original incarnation and never finished: the scope is mirrored for this deployment
   on that incarnation and has a T1 admission's durable `G5.ControlMutation` evidence
   (`recover_incarnation` over `ABSENT_HEAD` from that incarnation). Anything else is still
   `scope_not_registered`. The frontier still lists every non-retired scope, so such a plan is
   `reset_only` (`scope_inventory_mismatch`), never selective. This is the "Scope changes globally
   deny until current coverage/registry updates" path at the fixture layer: the deployment stays
   denied, and the registry extension is bound to RB7's own evidence (the operator-custodied
   registry update itself is D-OPS01-4/-7).
3. **Citations are current to the end (F3).** Every definition's citations are checked again at
   the ready write (`_recheck(settled=True)`) and the finalize, fail closed: a decision superseded
   after the admissions stops the run with the deployment denied (`citation_invalid`, a `blocked`
   receipt).
4. **Citations are bound by currency, not by subject (F4).** G5 (RB7 row) asks for "new
   source/use and account ownership/provider entitlement decisions from current authorized
   evidence"; F1, F6 and G3 define the decision records and their currency, but no contract names
   a field that binds a decision to the scope being readmitted. The new scope ID has no records of
   its own before admission, and `ScopeDefinition` is a fixture-layer construct (ADR-116 §2), so
   any binding would be invented. Not enforced; the founder recovery owner's actual decisions for
   each new scope stay with D-OPS01-10 (dated note), and the preparation route that would carry a
   real binding with D-OPS01-7. The test `test_a_citation_is_bound_by_currency_not_by_subject`
   pins the boundary.
5. **Typed refusals (F5).** `controller_scope` and `policy_epoch_not_advanced` are 409 Problems
   in `_DEPLOYMENT_REFUSALS` (refused before the deny, nothing written).
6. **The readmission record is exact and durable (MINOR 3).** The finalize records, in its own
   transaction, the ready head of every admitted scope (`readmitted-scope:` documents) and kept
   scope (`rebaselined-scope:`), as catalogued `G5.WitnessEnvelope` documents.
   `readmission_record` reads `admitted` and `kept` from them (same incarnation and manifest
   digest), so a later mutation that rewrites a mirror changes neither. `ControlOutcome`, the
   recovery receipt (`RecoveryReadmission` ref body) and the history action carry `kept`
   (`rebaselined <scope>`). Correction of ADR-117 §6: this adds two record kinds to the durable
   record of an RB7; the manifest bytes are still not stored.
7. **Pinned clauses.** The marker binds exactly `revision == recorded + 1`; `_retirable` requires
   an extra retired scope to be mirrored for this deployment on the old incarnation; the
   lost-context lookup requires the marker's revision; a headless scope's first blocked head names
   its mirror's incarnation; and every citation clause (closure, head of the object, head in the
   record's own scope, the membership's and its principal's state) has a separating test.
8. **The CI job limit is 35 minutes** (ADR-004 owns CI; no check changes). Two runs of the
   previous head were cancelled at 20 minutes during the Chromium specs, after Python (4389), the
   review checker (356) and the frontend unit tests had passed; pytest alone takes 11-12 minutes
   on the runner and this round adds PostgreSQL tests.
9. **One enforcement point, hardened (NIT).** `DeploymentMutation.recovery_fence` is a read-only
   property (no post-construction assignment). The offline guard now also fails on a
   `DeploymentMutation(**kwargs)` call, an assignment to `recovery_fence`/`_recovery_fence` and
   `setattr` with either literal name outside the constructor. Stated limit: a computed attribute
   name or an aliased callee passed through `**` under another name is invisible to a static scan;
   the library still enforces the structural rules (ADR-117 §8).

## Equivalent mutants (argued)

- **audit S2** (`hold.scope_context(...) != context`): `RequestContext` is `eq=False`
  (request.py), so `!=` is identity: equivalent.
- **audit D1 / P1** (the deny's and T1's `scope_retired` clause for an admitted ID): a retired
  scope keeps its `control_scope` row (no code deletes one), so the existence check already
  answers `scope_reused`; equivalent while rows are never deleted.
- **audit L2** (the marker lookup without the incarnation clause): the deployment head's revision
  strictly increases across incarnations (RB7's pending/ready head is the recorded head + 1), so no
  fence evidence of an earlier incarnation can have revision = the current recorded revision + 1
  on the same deployment; equivalent.
- **audit L4** (`evidence.revision >= recorded + 1`): a marker's revision is recorded + 1 when it
  is taken and the recorded revision of an incarnation never decreases, so a recorded marker
  never exceeds the current recorded revision + 1; equivalent. (X02, `>= recorded`, is killed.)

Receipts: `docs/build/reports/OPS01-proof/repair-round-4-mutants.json` (runner
`repair-round-4-mutate.py`).

## Flagged test changes (intent kept)

- `test_rb7_resumption_pg::test_rb7_never_retires_the_controllers_own_budget_scope`: the request
  that names the controller scope as retired passes `kept=()` (with the new default it would be
  `scope_reused` before the deny); it also asserts `record.kept`. Kept: naming it refuses with
  `controller_scope`, and RB7 never retires it.
- `test_cross_scope_operations_pg::test_rb7_readmits_every_scope_into_the_new_incarnation`: the
  history action names the admitted scopes without the controller scope and adds
  `rebaselined ops;`. Kept: the action states what RB7 retired, readmitted and lost.
- Support: `ControlWorld` registers its G4 root job with the operations scope's current policy
  epoch (it used 0; a rebaselined scope has a later one). `ControlWorld.deployment_request` keeps the controller scope by default when the
  deployment mirrors it (`kept`, `kept_definition`), and `ControlWorld.definition` takes the head
  `revision` its basis names. No fixture digest or pinned value changed.

## Consequences

The two major findings and the minors are closed at the engineered/fixture layer: no scope of a
readmitted incarnation is served from pre-loss control state, an RB7 never completes with an open
intent excluded, any partial RB7 can be finished over HTTP, and a citation superseded before the
end stops the run. Cost: while the kept scope is between its T1 and T3 its control is denied, and
its advanced epoch means G4 positive operations in that scope (`engine.execution`, which compares
the caller's `CurrentContext.policy_epoch`) need a context naming the new epoch afterwards; the
controller's own steps are unaffected (`require_root_claim` needs no current control). The test
support (`ControlWorld`) now reads the operations scope's current epoch for its G4 root job.
Still at their gates: the witness service, custody, transport and credential
retirement (D-OPS01-4), the preparation route, durable proposal store and a real subject binding
of cited decisions (D-OPS01-7), cross-request resume (D-OPS01-8) and the staged RB7 with the
recovery owner's actual decisions (D-OPS01-10). The shipped runtime connects nothing: every
operations route is still a typed 503.

## Alternatives considered

- **A separate post-RB7 single-scope rebaseline** (the scope unreleasable until then): rejected; it
  needs an open deployment, so a later cross-scope deny that includes the scope would wedge it.
- **Retiring the controller's scope:** rejected again (ADR-117 §1; coordinator decision).
- **Accepting any unregistered plan scope that is mirrored here:** rejected; only RB7's own
  admission evidence extends the registry.
- **Binding a citation to the new scope by a record field:** rejected; no contract defines one
  (§4).

## Revisit trigger

D-OPS01-7 adds the preparation route or a durable decision record (it could carry a subject
binding for citations and update the operator registry), F1/F6/G3 publish a subject binding for
readmission decisions, OPS04 stages RB7 (D-OPS01-10), or the CI suite approaches 35 minutes.
