# ADR-042 — Preserve the successful fetch when establishing a policy epoch

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-19
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d AC6 and AC7, 115a deliverable 4, ADR-038 decision 3 and ADR-041

## Context

At `ea131ff3`, a normal call to `WorkbenchClient.registration()` returned the complete expected object and left its own fetch signal aborted. The client had finished decoding and validating the HTTP 200 response before using its epoch to retire all tracked reads. In hosted run 44623213748, both the mounted and direct registration requests returned 200, then Chromium failed to retrieve the mounted body for the equality assertion. Five local runs of that same browser journey passed at the failing hosted head. The evidence establishes the signal defect. Its contribution to the hosted CDP error remains uncertain.

## Decision

When a valid registration or capability response establishes or changes the current epoch, pass that read’s controller to the existing `retireReads(keep)`. All other pending reads retire. The client clears the previous observations and query state and checks the session and version again after notifying subscribers. The winning controller remains in the tracked set through that notification, so a subscriber that ends the session or disposes the client can still abort it. The request’s existing `finally` removes its controller on settlement.

## Verification and consequences

The original epoch-transition unit test checks that the new registration succeeds, the older capability request rejects even if it completes later, and only the current observation remains. The extension captures the signals supplied to the test transport. It requires a signal on each fetch, checks that the winning registration signal is live after both the initial and subsequent epoch transition, and checks that the pending capability signal is aborted before completing its late response. Every original assertion remains in place.

The mounted journey still compares the two HTTP statuses and the complete parsed response bodies after genuine sign-in, ordinary reset and renewed sign-in. Its observation method, request order and assertions are byte-identical to `ea131ff3`.

## Alternatives considered

Removing the winner from the tracked set early would prevent disposal during a synchronous authority notification from reaching that controller. Preserving every read across an epoch change would leave obsolete transports running. Moving the browser’s body observation would leave the demonstrated client defect in place.

## Revisit trigger

Recheck these lifetimes if response validation moves outside the query, if query cache cancellation semantics change, or if another consumer changes how epoch notifications and disposal interact.
