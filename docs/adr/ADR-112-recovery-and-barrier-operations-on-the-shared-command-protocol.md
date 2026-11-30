# ADR-112: Recovery and barrier operations on the shared command protocol, and connection-bound witnesses

- **Status:** Accepted
- **Date:** 2026-11-30
- **Ticket:** OPS01 (118), continuation (DEFERRALS D-OPS01-1)
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-104/105 (two shared input decoders, a public field reader and a ledger lookup by
  command ID), ADR-110 §10 (the shipped runtime still connects nothing, now including an
  operations owner), ADR-084/106 (`engine.control.serves`). Otherwise unchanged.
- **Spec:** E201 ARCH-C15/ARCH-C16 capability rows, operation contracts and OpenAPI paths
  (packets/OPS01/contracts.json); landing-boundary.md; G5 `control_protocol`

## Context

ADR-110 landed the controller (`engine.current_control`) as a library. AC4 and AC-UI need its
recovery (ARCH-C15) and barrier (ARCH-C16) operations on the shared HTTP command protocol and a
mounted `/workbench/operations` view. Barrier impact (`arch_c16_4`) belongs to RES04A. No witness
service, durable recovery store, candidate database or restore readiness exists in this checkout.
The first review left one residual: nothing checked that a `ReleaseGate` answers for its consumer's
own connection and scope.

## Decision

1. **Package `engine.workbench.operations`** (the contract's planned anchor; Django-free; the
   workbench layer may now import `current_control`). `ControlState` is the seam to the controller;
   `DatabaseControlState` implements it over PostgreSQL and `engine.current_control` (reads in one
   REPEATABLE READ READ ONLY transaction; scopes limited by the deployment's `visible(grant)`).
   `OperationsOwner.install` installs `arch_c15_4/5/6` and `arch_c16_5` only through
   `CommandRegistry.with_handler`; `arch_c16_4` is never installed or routed. `read_operations`
   serves the six reads after `CommandService.scope_for` (identity, current-control witness,
   provider, grant scope and the exact operation permission) under the fixed purpose
   `operations control`. The view adapter is `engine.workbench.views.operations`.
2. **Control (`arch_c16_5`).** `ControlInput.target_ref` names the operator's live pinned control
   request (`G5.ControlMutation`, its ID and fingerprint as digest), resolved from memory only
   (`LiveRequests`; the intended snapshot is never durable). The handler opens the scope's own
   `ControlSession` (session locks bounded by a 2 s `lock_timeout`) and runs `Mutation.run()`. The
   caller must be the request's actor (403), the request's exact version and fingerprint must match
   (409), and the guard's admitted budget root must be the request's root ledger (409), so the
   receipt names the root the controller checked. Only a listed refusal made before T1 commits
   (authority, budget, open intent, revision, context, absent scope) is a typed Problem; any other
   refusal may follow the durable denial and becomes a receipt: `outcome_unknown` for a lost
   answer, session or witness (also any unlisted refusal in state `new`, e.g. a lost T1 commit
   acknowledgement), else `blocked`; the scope stays denied and its open intent blocks further
   control; never success. A non-null `checkpoint_ref` is refused (422); `basis_refs` are cited in
   the receipt's `result_refs`.
3. **Recovery.** `arch_c15_6` appends an immutable `RecoveryRehearsalDraft` version (exact closed
   decoding; a new name needs `expected_previous: null`, a new version names the head exactly; IDs
   are a hash of the name so any name is one path segment). The book is process-local, like the
   command ledger (new D-OPS01-7). `arch_c15_4` reads the recovery decision under a
   deployment-exclusive session: it never installs the recovery fence (the cross-scope deny flow is
   D-OPS01-2), so an unfenced deployment answers `recovery_fence_absent` (receipt `blocked`); a
   fenced one captures the frontier and records `selective` or `reset_only`. `arch_c15_5` refuses
   before any effect (404/409/422, then 503 `restore_readiness_unavailable`) until restore
   readiness and candidate cutover exist (D-OPS01-3). `RecoveryInspection.manifest`/`readiness`
   are always `null`; `missing_prerequisites` names what is absent.
4. **Projection.** Each `ResourceState.actions` entry repeats the caller's actual scoped
   permission (`disabled`/`permission_denied` without the operation or its permission; `blocked`
   with the reason otherwise); impact is `unsupported`/`impact_provider_unavailable` with the
   omission `impact_unavailable`; a scope with an installed semantic barrier is not reopen-eligible
   and its control action is `blocked`/`impact_provider_unavailable` (reopening relies on impact).
   Receipts are cited only when they are the caller's own (principal, tenant, realm). The phase is `ResourceState.lifecycle`; the floor is a
   `RecoveryFloor` evidence ref (else the omission `recovery_floor_absent`). The browser transport
   strips HTTP `ETag`s (ADR-008), so reads carry their head in `ResourceState.etag`.
5. **Shared-protocol additions.** `decode_control_input`, `decode_review_input` and the public
   `FieldReader` in `engine.workbench.commands` (ControlInput and ReviewInput are shared E201
   definitions); `CommandLedger.by_command` so a read can cite a retained receipt (same tenant only;
   an item without one is omitted with `receipt_unavailable`).
6. **Frontend.** `OperationsPanel` (`src/operations/`, public through `workbench-commands.ts`) reads
   through `CommandClient.inspect` (the one client and transport) with closed predicates in
   `src/api/operations.ts`. Those predicates accept only `null` manifest/readiness and an empty
   `required_obligations`: a narrower client than the E201 union, failing closed until the owners
   exist (G5 and D202 are not in the generated wire). Commands are reviewed before sending and are
   the client's one pending command (`PendingView`: lookup and exact resend only).
7. **Connection-bound witnesses (review residual).** `engine.control.serves(control, connection,
   scope_id)`: a witness exposing `bound_to` answers only for its own connection and scope (exactly
   `True`; an exception or other answer refuses); unbound witnesses (the unavailable sentinel,
   fixtures) are unchanged. `ReleaseGate.bound_to` compares identity and scope;
   `engine.execution._require_control` refuses `control_unavailable` otherwise.
8. **Fixture layer only.** Tests drive the real controller with the in-process test witness over a
   per-test PostgreSQL database; the browser server uses `tests.support.operations.
   MemoryControlState` (no database) behind the same owner and handlers. Neither is staging, live,
   witness-service or human evidence.

9. **Recorded limits (fresh review).** `installed_at` is the control scope's `review_at` (the
   schema has no barrier installation time); a `validated_*` lifecycle is a recorded readout, and
   `missing_prerequisites` always names `live_original_session`; the guard's policy epoch is not
   compared with the request (G5 `ControlMutation` carries none); `serves` accepts an unbound
   witness and is called only by `engine.execution` (the security and use-policy consumers hold no
   connection); `_require_control` takes the scope row lock before the gate's deployment
   try-lock (ADR-111; a try-lock cannot deadlock); no route produces a live control request yet
   (D-OPS01-7); the browser server's memory state never answers `blocked` or `conflict` (those are
   covered by the PostgreSQL tests).
10. **Flagged test change (intent kept).** `tests/engine/execution/test_disabled_kernel.py::
    test_nothing_in_production_mounts_or_imports_the_kernel` now also permits
    `engine/workbench/operations` to import `engine.current_control` (it is the controller's one
    command owner) and additionally asserts that `Runtime.operations` defaults to `None`, so the
    shipped runtime still mounts no controller, scheduler or admission.

## Consequences

AC4 is met at the engineered/fixture layer; AC-UI's mounted parity is met at the fixture layer
(its staging leg stays D-OPS01-1). ARCH-C16 parity is not complete until RES04A's impact passes.
New D-OPS01-7 (durable recovery-proposal store and the operator flow that prepares live control
requests). Shipped runtime: every operations route is a typed
503.

## Alternatives

- Put the handlers in `engine.current_control`: rejected, it may not import the workbench.
- Let validation install the recovery fence: rejected, a rehearsal would deny the live deployment.
- Generate the read predicates: rejected for now, the generator emits no G5/D202 definitions.

## Revisit trigger

RES04A (impact), the cross-scope deny flow (D-OPS01-2), candidate cutover (D-OPS01-3), a durable
recovery store (D-OPS01-7) or the witness service (D-OPS01-4).
