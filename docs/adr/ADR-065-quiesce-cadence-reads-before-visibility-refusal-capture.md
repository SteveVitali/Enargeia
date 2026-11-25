# ADR-065 — Quiesce cadence reads before visibility refreshes and pin the forced reset race

- **Date:** 2026-11-25
- **Status:** Proposed for affected recheck
- **Ticket:** REPAIR01D, AC6–7, findings F-038 and F-039; parent 115/115a, ADR-063 and ADR-064
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Hosted CI run 45503592574 on head 5f5ab3b5 failed the supplementary-character journey at its expiry capture. The ADR-063 observer reported that request 1 got 404 and then failed with net::ERR_ABORTED. Python, PostgreSQL and Node passed. The test had dispatched a visibilitychange on a visible page. The client's visible poll also starts a cadence read every 2 s.

A local in-page probe dispatched visibilitychange when the browser's fetch for a cadence 404 resolved, before the client handled it. It reproduced the same event order in 28 of 28 rounds, using synchronous and microtask dispatch and including one instrumented round. Instrumented stacks show what happens. The fresh visibility refresh calls `retire()` on the older cadence read and starts a new GET. The client's queryFn sees the aborted lifetime and cancels the old body (deliverable 6). The UI then shows "Registration is inaccessible or absent." from the new GET's Problem. The caller's `waitForResponse(404)` had selected the abandoned first response. ADR-063 rejects that selection, and its design treats two identical URL/status responses as ambiguous. The product behaved correctly, so this is a race in the test's request selection.

The same mechanism causes F-039 at the cross-context password reset. A cadence read that reaches the server after the reset gets 401, and `accounts.owner()` flushes the session and rotates the CSRF token. If a visibility refresh retires that read before the client handles it, the replacement GET gets 403 `csrf_rejected`. The Shell then shows "Reload this page to check your session. Sign in again if prompted." with no sign-in link, and the journey's `followSignIn` fails. This reproduced locally under load but not on CI. Coordinator routing: this outcome is safe and intended. Reads stop, no protected bytes are shown, and the guidance is deliberate. The extra reload before sign-in is deferred to ADMIN01B. Changing FUND03's authentication-before-CSRF order is a security-primitive change and needs its own contract.

The stale-token capture on the page opened before step-up has the same exposure. A cadence read can race its visibility dispatch. A cadence read after the CSRF rotation can also consume the 403 before the observation starts.

## Decision

| Existing step | Adjustment |
| --- | --- |
| Expiry capture in both same-browser journeys | Before `expire_registration`, report the document hidden by shadowing `document.hidden` and dispatching visibilitychange. The client then moves its next cadence read at least 30 s later. Wait until every main-frame registration GET counted since page creation has finished or failed. Inside the observed action, delete the shadow so the browser's own `hidden` (false) is current, and dispatch visibilitychange. Require that exactly one registration GET started during the observation. |
| Cross-context password reset in the same-browser journeys | Quiesce before the reset context starts. Reveal afterwards and require one GET with status 401, the "Sign in again" link and the existing absence checks. |
| Stale-token capture on the page opened before step-up | Quiesce in the same way once the page shows "Current registration checked.", before step-up begins. Reveal inside the observed action and require exactly one GET. |

A separate test, "a cadence read racing a cross-context reset ends in the session check", forces the F-039 race instead of relying on timing. An init script wraps the page's `fetch`. When armed, it dispatches visibilitychange as soon as the first 401 registration response resolves, before the client sees it. After the reset, the visible cadence read provides that 401. The test requires that the trigger fired and that the registration statuses after arming are some 200s followed by exactly 401 then 403. It requires the session-check text, no `time` or operation ID, and no "Sign in again" link. A further refresh and a completed later request must add no registration GET. The "Reload this page" link must lead to `/signin?next=`.

`frontend/tests/registration-quiescence.ts` holds the tracker. It is installed when each page is created. The ADR-063 observer is unchanged. The selected request must still complete its transfer, and its response must still be unique for its URL and status. Its existing controls still cover the R20/R21 false passes: a short body after headers, and an earlier aborted, pending or identical response that a later response must not inherit. Expected status, media type, Problem code, banner, `time` absence and recovery assertions are byte-identical.

## Consequences

The refusal capture runs after a hidden-to-visible transition instead of a synthetic visible-to-visible one. That transition is the one visibilitychange represents in practice. Visible cadence supersession is still covered by the client unit tests and the non-unicode stall and refresh steps. If the client stops honouring `hidden`, the idle wait or the one-GET count fails with a named message instead of an ambiguous transfer.

## Alternatives

Accepting failed peers in the observer's uniqueness join would remove ADR-063's fail-closed ambiguity. It would still be wrong when the browser finishes the abandoned transfer before the renderer cancels it. Neither view has a public cross-view request key. For F-039, keeping the journey timing-dependent would hide which outcome a run asserted. Quiescing alone would leave the safe secondary outcome unpinned. Waiting for a fixed delay or matching Playwright `timing()` to CDP values depends on timing or on Playwright internals. Selecting the first finished request still fails when the abandoned transfer finished.

## Revisit trigger

Recheck when the poll cadence, the visibility handling or `hidden` source in `frontend/src/client.ts` changes, when Playwright or Chromium changes headless page visibility, or when another caller captures a body produced by a visibility refresh. Revisit the forced reset test when ADMIN01B changes transport recovery or FUND03 changes the order of authentication and CSRF checks.
