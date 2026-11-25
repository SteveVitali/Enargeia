# ADR-065 — Quiesce cadence reads before visibility refreshes and end the session on a retired 401

- **Date:** 2026-11-25
- **Status:** Proposed for affected recheck
- **Ticket:** REPAIR01D, AC6–7, findings F-038 and F-039; parent 115/115a, ADR-063 and ADR-064
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Hosted CI run 45503592574 on head 5f5ab3b5 failed the supplementary-character journey at its expiry capture. The ADR-063 observer reported that request 1 got 404 and then failed with net::ERR_ABORTED. Python, PostgreSQL and Node passed. The test had dispatched a visibilitychange on a visible page. The client's visible poll also starts a cadence read every 2 s.

A local in-page probe dispatched visibilitychange when the browser's fetch for a cadence 404 resolved, before the client handled it. It reproduced the same event order in 28 of 28 rounds, using synchronous and microtask dispatch and including one instrumented round. Instrumented stacks show what happens. The fresh visibility refresh calls `retire()` on the older cadence read and starts a new GET. The client's queryFn sees the aborted lifetime and cancels the old body (deliverable 6). The UI then shows "Registration is inaccessible or absent." from the new GET's Problem. The caller's `waitForResponse(404)` had selected the abandoned first response. ADR-063 rejects that selection, and its design treats two identical URL/status responses as ambiguous. The product behaved correctly, so this is a race in the test's request selection.

The same mechanism causes F-039 at the cross-context password reset. A cadence read that reaches the server after the reset gets 401, and `accounts.owner()` flushes the session and rotates the CSRF token. If a visibility refresh retires that read before the client handles it, the client used to discard its response, including the 401. The replacement GET carries the rotated-out token and gets 403 `csrf_rejected`. The Shell then showed "Reload this page to check your session. Sign in again if prompted." with no sign-in link, and the journey's `followSignIn` failed. This reproduced locally under load but not on CI. Reads stopped and no protected bytes were shown, but the outcome depended on timing. Deliverable 6 makes the shared client own response lifetime and retire on authority-loss headers. The independent review routed the correction there. That supersedes the earlier ADMIN01B deferral. FUND03's authentication-before-CSRF order is unchanged.

The stale-token capture on the page opened before step-up has the same exposure. A cadence read can race its visibility dispatch. A cadence read after the CSRF rotation can also consume the 403 before the observation starts.

## Decision

**Client (deliverable 6).** In `WorkbenchClient.read`, a response whose read lifetime is already aborted still has its body cancelled, and its data is never published. If its status is 401 and no reset or other retirement has advanced the client session since the read began, it now calls `close()`. That retires every read, including the replacement GET, notifies authority subscribers exactly once and stops the client. The poll then reports 401, and the Shell shows "Session ended. Sign in again." A retired 200 or 403 is still discarded. A 401 from a read retired by a reset cannot close the new session.

Unit tests in `frontend/tests/client.test.ts` use the real `poll`, mock timers and a transport that honours abort. They resolve a cadence read with 401 and, before the client runs, dispatch the visibility refresh that retires it. The test requires one notice, a single 401 failure that the replacement's later 403 cannot replace, no further GET after 60 s, and a stopped client. Removing the new branch fails that test. Dropping its session check fails the reset neighbour. Dropping its status check fails the 403/200 neighbour and seven existing supersession tests.

| Existing step | Adjustment |
| --- | --- |
| Expiry capture in both same-browser journeys | Before `expire_registration`, report the document hidden by shadowing `document.hidden` and dispatching visibilitychange. The client then moves its next cadence read at least 30 s later. Wait until every main-frame registration GET counted since page creation has finished or failed. Inside the observed action, delete the shadow so the browser's own `hidden` (false) is current, and dispatch visibilitychange. Require that exactly one registration GET started during the observation. |
| Cross-context password reset in the same-browser journeys | Quiesce before the reset context starts. Take the next registration request from a bounded `waitForRequest` armed before reveal. Require that its response is 401, the exact text "Session ended. Sign in again.", one GET and the existing absence checks. |
| Stale-token capture on the page opened before step-up | Quiesce in the same way once the page shows "Current registration checked.", before step-up begins. Inside the observed action, arm a bounded `waitForRequest`, reveal, and return that request's response. Require exactly one GET. |
| Sibling page after logout | Replace the substring check with the exact session-check text. Logout ends the session server-side without a 401 read, so the CSRF refusal is the expected result. The test then follows "Reload this page". |

A pair of tests, "a cadence read meeting a cross-context reset ends the session (forced race / unforced)", covers F-039 without depending on timing. An init script wraps the page's `fetch`. In the forced test it is armed, and it dispatches visibilitychange as soon as the first 401 registration response resolves, before the client sees it. After the reset, the visible cadence read provides that 401. The forced test requires that the trigger fired. After arming, the requests must be some 200s, one 401, then exactly one replacement GET that was cancelled or got 403. The unforced test requires the 401 to be the last GET. Both require the exact text "Session ended. Sign in again." and its link. They require no `time` and no operation ID. A further refresh and a completed later request must add no registration GET, and the link must lead to `/signin?next=`. With the client branch removed, the forced test fails on the session-check text and the unforced test still passes.

`frontend/tests/registration-quiescence.ts` holds the tracker. It is installed when each page is created. The ADR-063 observer is unchanged. The selected request must still complete its transfer, and its response must still be unique for its URL and status. Its existing controls still cover the R20/R21 false passes: a short body after headers, and an earlier aborted, pending or identical response that a later response must not inherit. The F-038 expected status, media type, Problem code, banner, `time` absence and recovery assertions are byte-identical.

## Consequences

The refusal capture runs after a hidden-to-visible transition instead of a synthetic visible-to-visible one. That transition is the one visibilitychange represents in practice. Visible cadence supersession is still covered by the client unit tests and the non-unicode stall and refresh steps. If the client stops honouring `hidden`, the idle wait reports "registration reads settle while the document is hidden", or the one-GET count fails, instead of an ambiguous transfer. The reset, expiry and stale-token waits are bounded at 15 s with named messages. The same-browser journeys have a 120 s test timeout because they take 26–39 s on a loaded host.

## Alternatives

Accepting failed peers in the observer's uniqueness join would remove ADR-063's fail-closed ambiguity. It would still be wrong when the browser finishes the abandoned transfer before the renderer cancels it. Neither view has a public cross-view request key. For F-039, keeping the journey timing-dependent would hide which outcome a run asserted. Pinning the session-check outcome as intended would accept a timing-dependent extra reload that deliverable 6 already rules out. Reordering FUND03's authentication and CSRF checks would change a security primitive. Waiting for a fixed delay or matching Playwright `timing()` to CDP values depends on timing or on Playwright internals. Selecting the first finished request still fails when the abandoned transfer finished.

## Revisit trigger

Recheck when the poll cadence, the visibility handling or `hidden` source in `frontend/src/client.ts` changes, when Playwright or Chromium changes headless page visibility, or when another caller captures a body produced by a visibility refresh. Recheck the retired-401 branch when read lifetimes, session advancement or `close()` semantics change, or when ADMIN01B changes transport recovery. Recheck the race tests when FUND03 changes the order of authentication and CSRF checks.
