# ADR-037 — Workbench reset eligibility, registration release and catalog binding

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** ADMIN01A1
- **Requirement ids:** REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115a deliverables 1–4 and AC1–4, the final parent 115 corrections, account-flow.md, E201 §§4/7/17 and corrections R3/R4, H6 §§2/4/5, browser-security.md response and release policy. Amends ADR-035 and ADR-036.

## Context

Round-one independent review found three cases where evidence of current eligibility could become stale and a browser test that measured pinch magnification without measuring text or layout. It also identified five study guards whose operation references survived registration while their complete definitions were only reachable in the underlying design. O207 changes SP-LOCK at its original E201 selector.

## Decision

1. FUND03 evaluates its existing sole active membership predicate for ordinary reset issuance and again after password hashing under the lock that commits redemption. The commit checks membership before consuming the challenge, installing a verifier, revoking sessions or advancing generations. The token-only and restricted methods share that commit. Historical public acknowledgements retain their independent current membership, mailbox and principal checks.
2. The filtered reader records every distinct included operation and repeats its existing operation authorization with fresh stored subjects and current scope when releasing the prepared response and before each chunk. The buffered path returns a safe Problem on loss. A stream stops before handing off its next bytes. In the worst case a check revisits each of the bounded catalog's 478 operations. A future transactional provider could supply one revision if it has authoritative coverage of every deciding input.
3. The authenticated HTML declares the current catalog stage and version from the same catalog used by the reader. WorkbenchClient takes that binding for registration. Its existing E201 capability GET interface and seven wire definitions stay in place. A registration read requires both declared strings to match and a nonempty policy epoch. Invalid reads drop cached observations. A new epoch invalidates older outstanding reads and replaces the visible page. The poll publishes only a current observation. Overlapping registration callers share the validated result and epoch transition. A new document binds its new client to the server declaration, while an explicit client reset can supply a replacement binding under the same realm and scope.
4. Catalog.study_enforcement() returns a detached copy of the complete ordered E201-contracts.json /x-study-enforcement array for the selected catalog stage. The original stage has the five original bodies. O207 and O208 retain the amended SP-LOCK input projection. Catalog.guard_definitions() keeps its existing overlay-only return contract. Together with operation().http() and source_identities(), these ports preserve the source, stage, version and operation associations. This adds documentary metadata to the in-process catalog. The filtered HTTP wire and domain handler ownership are unaffected.
5. H6 verification uses two separate fixtures on the mounted shell. The narrow fixture measures horizontal overflow at 320 CSS pixels. The enlargement fixture doubles text, measures actual computed font and control height, checks viewport intersection, contents and hit testing, and drives search, palette, dialog and focus restoration by keyboard. This evidence contributes to the engineering leg of D-ADMIN01A1-2. Actual H105 observations remain owed.

6. At 2026-11-18T21:01:13Z the coordinator directed a bounded correction to the DATA00F0 subprocess test after its output-capture race was demonstrated. The child still constructs its validator before emitting the readiness line. After that line, the parent waits at most five seconds for exit, kills and reaps a timed-out child, and consumes the two short result lines through the same text reader. A separate tiny pre-completed writer forces readiness and results into the pipe before the parent reads. The old mixed-reader implementation deterministically loses both lines in that case.

## Consequences

The new client argument is required for registration and optional for callers using only the existing capability GET. Two pre-existing client tests now supply their expected fixture binding so their original positive maturity and historical/nonstring rejection assertions still run at the response validator. The browser suite replaces its visualViewport.scale equality with rendered text, box, overflow and keyboard assertions. Its direct HTTP comparison saves the permitted response for the mounted invalidation checks. The DATA00F0 capture correction preserves the original shared-value child program, readiness and exit-code assertions, five-second post-readiness limit and both exact refusal strings. Original account and catalog expectations, source pins, lockfiles, handler owners and privilege grants are preserved.

H101 composed control, service, storage, budget, job and receipt evidence remains at D-ADMIN01A1-1. ADMIN02 owns durable identity. H105 owns real human/assistive-technology evidence. F-027 assigns the complete recheck and the separate primitive audit to the coordinator.

## Alternatives considered

A check before hashing would leave a gap during password work. The provider contract supplies no revision binding the actor, selected operation, selected scope and stored kind. The operation predicate is already the owner of those comparisons. Taking the version from a response would let that response declare its own validity. Rebuilding guard semantics in the workbench would duplicate decisions owned by domain handlers. Pinch magnification changes the visual viewport without requiring the text layout to change.

## Revisit trigger

Reassess on a change to the reset transaction or membership model, provider snapshot semantics, catalog versioning or study overlays, client lifetime or browser enlargement support. Actual control, durable identity and human claims follow their original gates.
