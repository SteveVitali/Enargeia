# ADR-043 — Retire obsolete reads and observe the first mounted registration response

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-19
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d criteria 6–7, 115a deliverable 4, ADR-038, ADR-041 and ADR-042

## Context

At `76b7423d`, cancelling a stalled response body could synchronously run its stream cleanup. When that cleanup reset the public client and immediately requested a valid registration, the outgoing retirement cleared the new query too. Both the independent Node and Chromium probes saw the replacement signal abort. The subsequent epoch assignment and notification also ran after the reset.

Separately, hosted run 44630154263 observed two HTTP 200 responses after a genuine password reset and renewed sign-in. Playwright tried to obtain the mounted JSON by asking Chromium for a retained network resource after the direct GET. Chromium reported no data for that resource. The equality assertion had no mounted body to compare. The pinned Playwright implementation adds its navigation hint to protocol errors generally. The hosted log does not identify a navigation or establish why Chromium lost those bytes.

## Decision

Advance the read generation and detach the previous promises and observations before aborting their transports. Take a snapshot of the query objects before running cancellation callbacks and remove only those objects. Keep the successful read’s controller through epoch adoption as specified in ADR-042. Commit an epoch change or invalidation before cleanup. Check the initiating session and generation before publishing the result, and notify only for the applicable authority transition. A fresh read displaced during cleanup rejects. A transport that returns from synchronous startup after a reset cannot claim the replacement’s shared promise. Disposal closes the active session in one transition and can still cancel a diagnostic on an already closed session.

The browser assertion originally required the entire parsed JSON from the first mounted registration GET after renewed sign-in to equal the entire direct registration JSON for the same actor, scope and catalog version. Both 200 assertions and the rendered success status are part of that contract. The test now observes that same GET at native fetch startup in the new document. It passes the original arguments and fetch promise through to the client and reads JSON from a clone of the actual response. The observer is scoped to the fixture registration URL and GET, restores native fetch after its first match, removes the initialization script, and releases the captured result after retrieval. The independent network-event status check identifies the main frame’s fetch. The original direct GET uses the same cookie context and freshly bootstrapped CSRF token. The equality assertion still compares both complete objects, including all nested fields.

## Consequences

The regular client retains coalescing, typed decoding, obsolete-body cancellation and the winning signal. In the mounted test the browser tees one successful, bounded fixture response in memory. Production assets contain no observer. A failed fetch or JSON decode fails the test. A local mismatch control changed one nested maturity value solely in a copy of the direct expectation and failed at deep equality. In a separate experiment the actual mounted body equalled the direct response, then a deliberate navigation made the original DevTools handle unreadable. That demonstrates the observer’s lifetime dependence. The exact hosted eviction trigger remains unknown.

## Alternatives considered

Clearing the entire live query cache after an abort reaches queries created by cancellation callbacks. Keeping all earlier queries would leave stale transport running. Starting an extra registration request for the mounted observation would measure another response. Merely requesting the DevTools body sooner would still depend on its retention. The in-page clone observes the response delivered to the mounted caller without issuing a request.

## Revisit trigger

Recheck this decision when query cancellation semantics, registered transport or the mounted response format changes. A future unbounded or streaming export would require a separate observation method.
