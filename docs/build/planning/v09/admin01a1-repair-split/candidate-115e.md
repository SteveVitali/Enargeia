# REPAIR01E — Registration refusals and read disposal

- **Sequence:** 115e · **Phase:** admin · **Kind:** ticket
- **base_branch:** current checkout
- **Branch:** stevenvitali/enargeia-v09-repair01e
- **PR base:** preceding independently cleared REPAIR01D chainTip while open, otherwise reconciled operator-merged main. Record actual fork SHA and target at dispatch.
- **Depends on:** REPAIR01D, ADMIN01A1, FUND03
- **Run:** `implement-spec spec=docs/tickets/115e_REPAIR01E__registration-refusals-and-read-disposal.md`
- **Gate status:** proposed under B43. Root verifies D's quality disposition, this exact runtime and CI before dispatch. Parent A1 quality remains held at E close.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 hard 700,000 or actual available context if smaller. Use E-author in fit.json, including all final D interface/decision changes and rereads, with fresh preflight. No compaction.

## Goal

Keep loss of current registration evidence inside the existing typed response contract, and dispose of outstanding response-body work when the page leaves. R6-03 and R6-04 share a refusal boundary between the registration reader and its two read surfaces.

## Load (read these — do not re-read others)

Read this whole contract and the shared verification and close contract at docs/build/planning/v09/admin01a1-repair-split/verification.md. Read all E-author entries in that directory's fit.json. Read current AGENTS/SETUP/authorization/worker-context, full DEFERRALS, selected manifest/ledger, 115/115a including their dated corrections, normative/prose/A1 requirement and contribution views, E201 §§2–5/7/17, corrections R3/R4, browser-security and complete interpreted registration/HTTP/typed bootstrap rules. The original numbered findings in reports/reviews/ADMIN01A1-r6/original-findings.md define the six-finding boundary. Inspect the actual cleared D port and new ADR in the final read set. Re-read this ticket from disk at gap analysis.

## In scope — deliverables

1. R6-03. At the owner of the mounted registration read, validate all required GrantScope evidence before using it for lookup, comparison, projection or serialization. Check both the record and its member presence/types. Cover principal, tenant, principal scope ref, realm, purpose, operation and permission sets, expiry, policy epoch, and explicit affirmative policy, lineage and retention. Preserve current identity/witness first, exact binding and expiry, and original operation, stored subject and permission guards. Keep a known inaccessible subject indistinguishable from absence (404), and classify unknown current authority on a bound subject as the safe 503. An actual denied operation remains a 403 or a filtered row as the existing boundary requires. No catch-all around the gateway or iterator.
2. Use the same current owner before metadata lookup, at pre-serialization, at buffered release and before each bounded chunk. A refusal before a response starts uses the existing ReadFailure and typed Problem with no inventory. After streaming starts, stop cleanly before the next bytes without leaking an exception or appending an error body. For stored Subject values, validate each deciding member at the branch that uses it (actor, selected original scope/operation or kind). Preserve the existing row-specific guard and do not make unrelated optional fields universal requirements. The eight observed failures were GrantScope member absences. A wholly absent provider remains unavailable. Preserve valid limited visibility and direct HTTP/browser parity.
3. R6-04. Keep header-time scope retirement, clearing of dependent observations/display and one-time synchronous notification. Separately own the lifetime of a pending refusal body until it settles or the consumer disposes of it. Pagehide, unmount and an explicit later close must cancel a stalled diagnostic and release the actual transport. Reentrant close in the first notification must preserve the existing ordinary Problem result; reset or reentrant replacement isolates the new session. A retired request cannot publish into or cancel its replacement. Account for cleanup after success, refusal, cancellation and repeated disposal. Keep the public WorkbenchClient API, read coalescing, typed status/Retry-After, strict body limits and poll behavior.
4. The server chooses the wire failure. The client consumes the existing Problem, status and original read-versus-registration distinction. D owns the FUND03 authentication and current-evidence relation. E calls D's public interface; it does not inspect the account tables or duplicate any owner checks. No new endpoint, error schema, event API, durable cancellation or grant. Record these decisions in a new ADR.

Anchors to reconfirm at dispatch: engine/admin/admin01a1/reader.py GrantScope, _current, require_operation, RegistrationRead.response/_chunks, read_registration/recheck; engine/admin/admin01a1/urls.py _problem and the registration view; FUND03 IdentityAuthority.current_authority and authorization.context_problem. In frontend/src/client.ts inspect readJSON, refusal, WorkbenchClient.reset/close, invalidateRegistration/get and poll. Inspect the Shell effect/clear and pagehide/unmount in frontend/src/index.tsx. Tests/ports include test_reader.py, test_catalog.py, test_mount.py, browser_fixture.py, frontend/tests/client.test.ts and shell.spec.ts. Source limits and renderer isolation stay in the existing code.

## Out of scope

D owns account changes. FUND05 owns the operational GET. ADMIN01A2 owns common inspection components, ADMIN01B owns commands, OPS01 owns operational current-control proof, and CODEORG01 owns later layout. The observed outcomes were a typed-error failure and a read/connection that stayed open. The review observed neither protected disclosure nor stale display after refusal headers.

## Tests to write and run

| AC | Decisive negative | Positive control and integration |
|---|---|---|
| E1 | Vary each of the 12 required grant members independently, including a missing slot on an otherwise exact grant. Cover malformed types and field-specific predicates. Establish safe outcome before the metadata/operation/evidence/serialization sentinel. Check no inventory, identifiers of restricted rows, count, cursor or existence signal. Test known wrong subject plus missing current-policy evidence as a separate precedence case. | Exact current subject and policy, effective permission and visibility yield only the permitted metadata. Keep typed, status-matching no-store Problem, unauthenticated/default witness cases, the three original authorization negatives, and the distinction between row filtering and a whole-read refusal. |
| E2 | Lose a deciding member after a valid preparation, immediately before buffered release and before first/later chunk. Assert the actual iterator exhausts normally with no next bytes. Exercise missing subject and authority facts separately. | Complete authorized buffer and multi-chunk read match their valid fixture and original bound. Existing late operation/visibility/subject changes still stop release. |
| E3 | Retire authority on refusal headers while a body is stalled; wait until the diagnostic reader is pending, then explicitly dispose. Observe body cancellation, promise settlement, absence of stale display and exactly one retirement notification. With a real loopback response also observe peer/response closure before server teardown or body completion. Bound waits and distinguish fixture cleanup from client cancellation. Verify the actual Shell cleanup path. | Deliver a complete typed Problem/status/Retry-After under ordinary and synchronous reentrant-close handling. Coalesced reads share its disposition. Replacement reset cancels only the old read and permits the new authorized one. Registration 404 loses scope, resource 404 preserves it; both 1/2 MiB bounds, split UTF-8, visibility/poll scheduling and supersession stay intact. |
| E4 | For each new guard/cleanup decision, meaningful fail-before plus a guard-specific removal on an import-verified copy. Confirm the exact named assertion, including a missing real cancellation; a promise merely ignored, rejected, or settled by server cleanup is insufficient. | Exercise D's valid mounted identity and current-session loss through the real registration handler and mounted client. Then execute every verification.md command, source comparison and teardown on E's final tree. |

For the eight previously unhandled missing slots, the proposed mapping extends the existing grant predicates: a subject that cannot match the authenticated principal/tenant/scope/realm/purpose receives safe absent; absent or malformed authority sets/expiry on an otherwise bound subject receive current_authority_unknown. A real, well-typed elapsed expiry keeps the existing 404. An empty well-typed set carrying no required permission keeps the existing 403. Known foreign subject plus missing policy still yields 404. Phase 4 and root should explicitly confirm absent identity member versus unknown whole-grant evidence from the originals before adopting this mapping. The alternative is 503 when the subject cannot be classified at all, retaining 404 for an established mismatch. Either interpretation must preserve the unchanged valid outcomes, pre-lookup protection and post-header clean stop.

Where an unrepresented combination of missing binding fields and unreadable current authority has no classification in the original contract or its accepted amendments, give root the exact cases and alternatives (inaccessible subject → absent; unavailable authority → current_authority_unknown). Preserve every established case and withhold the new precedence choice pending adjudication. Do not invent a diagnostic or expose the missing field.

## Acceptance criteria

- [ ] E1. Each incomplete grant has a typed, safe disposition with the documented subject/authority precedence and no lookup or disclosure. *(deterministic · layer: fixture-verified)*
- [ ] E2. The same validation governs initial, buffered and every chunk release, including a clean stop after previous bytes. *(deterministic · layer: fixture-verified)*
- [ ] E3. Page disposal cancels the actual outstanding diagnostic after authority retirement, with all ordinary, reentrant and replacement controls intact. *(deterministic · layer: fixture-verified)*
- [ ] E4. D/E integration uses one identity authority, one reader and one client. Complete copied-import proof and final verification, including mounted/browser and source checks. Injected authority evidence remains engineered. *(deterministic · layer: engineered)*
- [ ] E5. Verification green, every new behavior has decisive fail-before/removal proof, contribution IDs and local ACs in PR, controlled DEFERRALS homes and new ADR with generated index. Close own run/PR/BUILD_INDEX/CURRENT STATE, one done entry, and set the successor review block in the same commit. Clock dates, exact-head CI, actual harness and all operating clauses apply. Independent primitive reviews and the separate original-first A1 audit/adjudication stay with root. *(agentic · universal phase-gate AC · layer: engineered)*

## Requirement IDs to satisfy and stamp in the PR

Stamp local E1–E5 and R6-03/-04. Cite contributions to the 115a registration/shell duties of REQ-P2-EPI-0001/0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008 and REQ-P2-ADMIN-0001/0002/0004/0021, and A1's existing A2-owned UX/parity contributions. This row owns no canonical REQ or operation ID.

## Cross-cutting invariants

All nine current manifest invariants, verification.md and the parent source/human/runtime conditions apply. Actual engine operation availability comes from the domain owner.

## Operating clauses

Apply every current manifest Operating rule, with one row per clause in the gap analysis. Root owns the A1 hold through final blind and cross-repair adjudication. An E author close creates exactly one 115e index row and never serves as a second 115a close.
