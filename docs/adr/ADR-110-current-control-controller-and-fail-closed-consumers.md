# ADR-110: The current-control controller (`engine.current_control`) and fail-closed consumers

- **Status:** Accepted
- **Date:** 2026-11-29
- **Ticket:** OPS01 (118)
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; every other layer unpassed)
- **Amends:** ADR-084 (the `engine.control` interface gains `is_available`), ADR-086 (`gate` takes a
  `release` audience), ADR-106/107 (one restrictive budget read). Otherwise unchanged.
- **Spec:** G5 §3 and `control_protocol` (packets/OPS01/prose.md, contracts.json root 3); J1 §3
  global lock order; DEFERRALS D-REPAIR01A-1

## Context

`engine.control.CONTROL_UNAVAILABLE` was the only witness. OPS01 owns the positive current-authority
path: the G5 mutation protocol, the release predicate, the independent witness, incarnation fencing
and selective recovery or reset. No witness service (the R2 `control-current` bucket and the remote
control service) exists in this checkout, and no grant may be added beyond the contract.

## Decision

1. **New package `engine.current_control`** (layer `current_control → execution, control, codec`;
   `engine.control` stays the dependency-free interface). Modules: `witness` (G5 `WitnessEnvelope`,
   `FreshWitnessRead`, compare-and-set outcomes, separate `WitnessReader`/`WitnessWriter` custody,
   `verify_fresh_read`), `request` (`ControlMutation`, the live `RequestContext`, the fingerprint),
   `session` (pinned `ControlSession` with session advisory locks), `protocol` (`Mutation`: T1 →
   pending CAS → T2 → ready CAS → T3 and same-session resume), `release` (`ReleaseGate`, the real
   `CurrentControl`; `release_chunks`), `recovery` (abandoned-intent fencing, the recovery fence,
   `IntentFrontier`, `selective_recovery`, `cutover_permitted`).
2. **Protocol.** T1 commits the `G5.ControlMutation` evidence, the intent, the cumulative prepare
   count, `mirror.pending` and `control_available = false` before any external write. The intent
   phase is durably set to `pending_unknown`/`ready_unknown` before each CAS, so a crash mid-write is
   visible. T2 applies the pending mirror and `control_basis_ref` while denied. T3 needs fresh direct
   reads (deployment head on the same incarnation; scope head exactly this context's ready head and
   ETag) and sets `control_available` to the intended value; `barrier_installed` is never touched.
   Every step rechecks the pinned session, the live context (fingerprint, snapshot digest, expiry),
   the actor/approval authority (only exact `True`) and the root budget. Unknown outcomes resume only
   in the same session by reading the direct head or the durable phase (including a lost phase-mark
   acknowledgement); a late copy of a write is fenced by its stale ETag. `DB_apply_unknown` and
   `DB_finalize` are in-session names; durable phases are the other seven. The intended payload is
   never persisted (O3 clarification). Scope mutations refuse an incarnation change.
3. **Fingerprint spelling.** The G5 contract fixes its own preimage (sorted keys, compact, ASCII, no
   floats). The engine codec spells integers `1e0`, so it cannot produce it; `request._g5_canonical`
   is a reviewed `json.dumps` site in the codec-guard allowlist. It is not an engine digest profile.
4. **Budget.** `engine.execution.require_root_capacity(conn, ledger_id, scope_id)` is a restrictive,
   control-free read of the one root ledger (FOR SHARE after the scope row lock): absent, another
   scope's or exhausted roots refuse. The controller's own roots live in its operations scope
   (`Controller.budget_scope_id`). The controller reserves nothing (no second budget authority).
5. **Fail-closed consumers.** `engine.control.is_available(control, tenant, now)` is true only for
   an exact `True` answer; exceptions and any other value are unavailable. `engine.security`
   (ReleaseCheck, NoticeReleaseCheck), `engine.use_policy.gate` and `engine.execution.CurrentContext`
   use it. Before, `security` and `gate` accepted any truthy answer and let an exception escape.
6. **Release audience (closes D-REPAIR01A-1).** `gate(..., release=ReleaseAudience(tenant,
   recipients, channels))` binds only when it equals the evaluation's tenant and request-scope
   recipients and channels exactly; otherwise `evaluation_unavailable`. The composed handler builds
   it from its authenticated `SecurityContext` (use_policy cannot import security). Test change
   (flagged): `tests/engine/use_policy/test_gate.py::_gate` passes the evaluated audience by default,
   keeping every existing assertion's intent.
7. **Release gate.** Inside the caller's transaction: deployment shared xact lock, scope row FOR
   SHARE, no global deny, available and unbarriered scope, no open intent, settled mirror on the
   active incarnation, active tenant; then fresh deployment and scope reads (new request nonce,
   single-use response nonce, ≤ 2 s, no future clock, ≤ 2 s uncertainty, caller time within the
   configured uncertainty). No cache. The semantic barrier also denies (stricter than the G5 list).
8. **Recovery boundary.** Fencing, the recovery fence, frontier capture on the held original and the
   selective/reset decision are implemented. The candidate database, its output gate, external
   new-incarnation fencing and candidate finalization are not (D-OPS01-3); `selective` is a decision,
   not a cutover. Database identity is `name:oid`, a fixture binding, not provider authentication.
9. **Tests run on a row-security database.** G5 evidence is shared tenantless evidence, writable only
   on the AM-02 writer path. The test fixture grants the bound writer SELECT/INSERT/UPDATE on
   `g2_contract`/`j1_contract` in a throwaway database; no production grant is added (D-AMEND01-2).
10. **Shipped runtime unchanged.** No route, view, worker, witness client or grant is connected: every
    consumer still answers through `CONTROL_UNAVAILABLE`, and every command route is still a 503.

## Consequences

The positive path exists at the engineered/fixture layer and the G4 kernel admits work only through
the real gate. Not delivered by this run, each an OPEN deferral: the ARCH-C15/C16 HTTP handlers and
mounted operations views and their parity (D-OPS01-1), the cross-scope global-deny mutation that
reopens all scopes and the RB7 readmission flow (D-OPS01-2), candidate cutover (D-OPS01-3), the real
witness service, custody, roles and transport (D-OPS01-4), G5 schema validation of evidence
(D-OPS01-5) and the effect-witness/recovery-ceiling reservations (D-OPS01-6).

## Alternatives

- Make `engine.control` a package holding the implementation: rejected, it would import
  `execution`, which imports `control` (cycle).
- Fingerprint through the codec: rejected, the bytes differ from the contract's spelling.
- Ship an in-process witness: rejected, it would be a positive authority with no independent custody.

## Revisit trigger

The witness service and its client land; OPS02 mounts the kernel; RES04A lands barrier impact.
