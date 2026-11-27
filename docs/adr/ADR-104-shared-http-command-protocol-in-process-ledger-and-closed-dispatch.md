# ADR-104: Shared HTTP command protocol — in-process ledger, closed dispatch and the browser fingerprint

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** ADMIN01B (116)
- **Requirement ids:** REQ-P2-ADMIN-0003, REQ-P2-ADMIN-0005, REQ-P2-ADMIN-0016, REQ-P2-ADMIN-0017
- **Closes:** D-REPAIR01D-F039 (§6)

## Context

E201 §3 (packet `prose.md`, `normative.json` roots 0–43) defines one command path for every
mutating engine operation: a read-only admission precondition (`POST /v1/engine/command-preconditions`)
issuing a short-lived opaque `If-Match`, the `http-command/1` fingerprint, an idempotency
namespace (principal + realm + tenant + operation + path bindings + key), 202 `Operation`
receipts, and a read-only closed outcome lookup (`found`, `authoritative_absent`, `unknown`,
`expired`, `denied`, `conflict`). The 2026-11-17 root notes keep every mounted mutation a typed
503 until the current-control (OPS01), budget-root (FUND06) and job/effect (OPS02) owners land,
forbid a placeholder `budget_root_id`, run positive paths only against injected providers, and
require an ADR if the TypeScript client computes the fingerprint without full codec conformance.

## Decision

1. **Package.** The protocol is `engine.workbench.commands` (Django-free): `wire` (closed
   request shapes decoded from the original bytes by the sole codec; `CommandRefusal`, the one
   error, rendered as the closed E201 `Problem`), `fingerprint`, `admission`, `ledger`,
   `status`, `dispatcher`, `provider`, `service`, `submission`. The Django adapter is
   `engine.workbench.views.commands`; `routes.COMMAND_ROUTES` mounts the five owned operations
   (`e201_precondition_read`, `e201_ops_2`, `e201_ops_1`, `e201_authoring_create`,
   `e201_authoring_read`) on the existing route table and browser transport classes. No new
   package edge: workbench → security, schemas, codec, checkout only.
2. **One current-check owner.** `registration.current_scope` (generalised from the registration
   read, unchanged behaviour for it) checks identity, current-control witness, provider and grant
   scope for any purpose, and the exact operation permission through the existing
   `require_operation` (including its e201_ops_2/e201_precondition_read selected-scope and
   authoring-kind branches). Actor, principal and tenant come only from the minted
   `SecurityContext`; a guard or target naming another tenant is 403.
3. **In-process ledger and admission book; no database writer.** The namespace ledger and the
   admission book are process-local, bounded and linearizable (one lock each), held by the
   single-process `Runtime`. The identity is recorded before the owner runs; an owner failure
   leaves it `unknown`; settled entries age into identity-only tombstones (`expired`, never
   absent); a full ledger or book refuses (429) instead of forgetting. `authoritative_absent`
   additionally requires the effect owner's reconciliation (`CommandProvider.reconcile_absence`),
   so a process restart can never produce a false absence. This ticket's runtime role therefore
   reads and writes **no table** and adds **no grant** (D-AMEND01-2's trigger stays with the first
   durable writer; F-018 tables untouched). Why not `g2_contract.request_effect`: its key
   (tenant, operation, key) lacks principal, realm and path bindings, its tenant is NOT NULL, and
   a durable ledger needs a `workbench → database` edge that ADMIN02 owns by ADR; and with every
   mutation blocked until OPS01/FUND06/OPS02, a durable writer would only ever store refusals.
   The durable successor is D-ADMIN01B-2.
4. **Closed dispatch.** `CommandRegistry` is built from the versioned catalog: its operation
   domain is exactly the 192 catalog mutations with an `x-precondition` bootstrap; its kind
   domain is exactly the closed authoring-kind table. Owners install by returning a new
   immutable registry; an uninstalled owner is a typed 503 at every dispatch, *including a
   same-key replay of a completed command* (no completed or idempotent shortcut). The O208
   `BR-PROOF` phase is selected from the operation ID and the owner's stored claim purpose
   (`complete_claim` refused while no complete-readiness provider exists). The generic authoring
   convention lands disabled: no kind owner is installed in the runtime (D-ADMIN01B-4).
5. **Order of checks for a command.** Body parse (400) → installed owner and phase (503) →
   current scope and exact (kind) permission (401/403/503) → namespace: a known key returns the
   original receipt after these checks, 409 for another fingerprint, 410 after retention → for a
   new key: admission `If-Match` (missing or `*` 428, anything else stale 412), expected policy
   epoch and control generation (412), budget root (503 while its owner is absent, 422 absent,
   429 exhausted) → reserve → owner → 202 receipt. `Operation.state` maps G4
   suspended/reconciliation_hold/blocked_dependency to paused/outcome_unknown/blocked and refuses
   any other unknown producer state.
6. **D-REPAIR01D-F039: the reload outcome is kept.** When a visibility refresh aborts an
   authority-loss read before its headers, the 401 is unobservable; the replacement read's 403
   `csrf_rejected` leads to "Reload this page", which on reload redirects to sign-in. This is
   kept, and the server's CSRF-before-authentication order is not changed: a stale CSRF token
   proves only that this page's session secret changed (an ended session, or a new sign-in in
   another tab), so "reload" is the accurate instruction in both cases, while "Session ended"
   would be false in the second; reads stop and nothing protected is shown; and moving
   authentication before CSRF would let an unauthenticated cross-site request learn session
   state from the status. The forced pre-header-abort client test
   (`frontend/tests/unit/api/client-authority.test.ts`) pins it.
7. **Browser fingerprint (D-FUND02-2).** `frontend/src/api/fingerprint.ts` computes
   `http-command/1` for exactly the values the workbench builds (strings, booleans, null,
   arrays, objects, safe integers) with the codec's rules and **refuses** anything else (a
   fraction, an unsafe or non-finite number, a lone surrogate) rather than encoding it
   differently. It reproduces the pinned E201 vector and the three in-domain D201 codec vectors.
   The server always recomputes the fingerprint from the authenticated principal; a client value
   only names a command for lookup. Full arbitrary-precision cross-runtime conformance is not
   claimed; D-FUND02-2 stays OPEN.
8. **Recovery in the client.** A prepared command fixes its key, `If-Match`, body text and
   fingerprint once. A lost, aborted, unreadable or non-Problem 5xx answer after sending is
   `outcome_unknown`; "Stop waiting" aborts only the page's wait. Only an exact, still-valid
   `authoritative_absent` enables resending the original command byte for byte; no key is ever
   generated automatically. A changed admission binding is shown as a field diff of the reviewed
   base against the current precondition and must be acknowledged before submit; an expired
   precondition cannot be submitted (REQ-P2-ADMIN-0017).
9. **Wire projection.** `tools/generate_workbench_wire.py` also emits the command definitions
   (`Catalog.command_bootstrap()`, the effective E201 bodies) and `commandWire`; the shell reads
   the owner's own tenant and the connected command realm from the page.

10. **Fresh-review repairs (before push).** An admission admits one command: the first
    `Idempotency-Key` that verifies takes it, another key is 412 (a double submit cannot become
    two effects), and the panel is single-flight. Every command and replay carries a concrete
    `If-Match` (428 first). An owner's typed `CommandRefusal` is a pre-effect refusal: its status
    passes through and the reservation is released; any other owner failure, or an owner result
    with any malformed receipt field, leaves the key `unknown`. A failed lookup keeps the
    outcome unknown with the lookup available. An authoring command's outcome also needs its
    kind's current author permission. The authored read checks current authority before
    storage and answers denied and absent with the same 404. Tombstones are bounded
    (`TOMBSTONE_RETENTION`; dropping one moves `retained_since`); a principal holds at most
    `ADMISSION_PER_PRINCIPAL` unexpired admissions. Path bindings must equal the operation's
    declared names at submit too. The browser fingerprint refuses sparse arrays and non-plain
    objects.

## Consequences

- Fixture-verified: protocol and mounted HTTP tests (`tests/engine/workbench/commands/`), unit
  and rendering tests, and the `command-recovery` browser spec under the injected fixture
  provider. Positive current control, real budget roots, jobs, effects and transactions are
  MET-ENGINEERED only (D-ADMIN01B-1).
- `capability_schema_digest` is SHA-256 of the canonical bytes of the operation's pinned HTTP
  binding; the E201 fixture's value is a designed expectation and is not reproduced.
- The middleware strips every response `ETag` (browser-security §response policy); the receipt's
  E201 `ETag` header is therefore absent and its `etag` is carried in the body (D-ADMIN01B-5).
- An engine API key on a command route is refused (400 with a session, CSRF/401 without); no
  delegated engineering credential exists yet (D-ADMIN01B-3).

## Alternatives

- A durable ledger now on `request_effect` (rejected, §3). Registering the E201 definitions in the
  schema registry (rejected for now: it changes the pinned 180-selection registry and triggers
  D-CODEORG01-2; the closed decoders are checked against the pinned definitions instead).
  Changing the CSRF/authentication order for F039 (rejected, §6). A full arbitrary-precision TS
  codec (deferred, §7).

## Revisit trigger

OPS01/FUND06/OPS02 land current control, budget roots and the job/effect owner (connect a real
`CommandProvider`, move the ledger to durable storage); the first kind owner installs an
authoring branch; a second runtime needs fractional or unbounded numbers in a fingerprint.
