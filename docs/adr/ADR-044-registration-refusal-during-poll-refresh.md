# ADR-044 — Preserve the registration refusal across poll refresh

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-19
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d criteria 6–7, 115a deliverable 4, canonical §16.4, E201 §§2–4, ADR-038 and ADR-041–043

## Context

At `5bbcd37b` the server returned 503 when current control became unavailable. A second visibility event arrived after the client had cleared the earlier registration and before it finished reading that response. The fresh registration retired the pending body, then the poll displayed its own local 401. The same authenticated browser’s direct GET still returned 503. An ordinary read on the stopped client and a stalled response left uninterrupted both preserved the original diagnostic for its caller.

## Decision

WorkbenchClient records which HTTP refusal retired the shared scope before it cancels sibling reads or calls subscribers. All observers of that retirement share one bounded decode of the response. A fresh registration checks for a stopped client before touching read lifetimes. Subsequent reads still reject locally with 401 and issue no request. When this rejection belongs to a particular HTTP refusal, the poll observes that refusal’s status, safe typed Problem and Retry-After. The same rule applies to a pending sibling displaced by that retirement and to a later poll observing the settled refusal.

The poll checks that the retirement is still current when delivering its result. Disposal and session replacement discard the remembered diagnosis and cancel obsolete physical reads. An idempotent close during synchronous sibling cleanup or subscriber notification allows the winning diagnostic to finish. Page teardown retains its explicit disposal path. The poll checks its own generation again after a success or failure callback because that callback can reset the client and start a replacement read.

## Consequences

A genuine 401 still prompts sign-in. A 503 during a visibility refresh clears the previous rows, search and observation time immediately, then reports unavailable current control. Each visible refresh still reaches the ordinary read path. A genuine replacement uses its own session, catalog binding and transport. A stopped client retains one bounded error outcome until reset, disposal or collection. No timer or retry was added.

The existing Chromium account journey adds an extra visible event during a genuine stalled 503, checks the cleared display and peer state, compares the same browser’s direct 503, and re-enables the fixture for the original pagehide check. It also records the SHA-256 of the served JavaScript already measured for the size budget. The first renewed fetch and its complete JSON comparison with the direct HTTP 200 retain their exact prior observer and expectation. The Node additions exercise all four registration refusal statuses, explicit disposal after settlement, sibling cancellation and reentrant polling callbacks. No original assertion or fixture changed meaning.

## Alternatives considered

Changing the 401 wording would also affect real identity loss. Treating every stopped registration as another diagnostic read would change the local admission contract. A second fetch could observe a different state and would violate the terminal polling rule. Keeping only the numeric HTTP status loses the typed Problem and Retry-After. Waiting for the body before clearing the prior display leaves stale observations visible.

## Revisit trigger

Recheck these ownership and notification boundaries when another consumer polls the shared client, or when transport, response streaming or session replacement semantics change.
