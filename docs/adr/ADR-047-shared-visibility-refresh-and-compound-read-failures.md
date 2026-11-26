# ADR-047 — Share visible refreshes and preserve the originating read failure

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d criteria 6 and 7, 115a deliverable 4, canonical §16.4, E201 §§2–4 and ADR-038, ADR-042, ADR-044–046

## Context

Two polls can observe a single document transition, and one poll can combine registration with a capability page. At `6f093e68`, a successful contribution hid a later HTTP refusal in the same poll. Two visible subscribers retired each other’s new GET. Two observers of a network failure could change each other’s error message. The full observations and their controls are in [the affected review](../build/reports/reviews/REPAIR01D-r5/findings.md).

## Decision

A successful projection requires every contributing read to be current at delivery. A failure can account for the exact client generation its own response retired. The poll checks the reporting read and every other dependency outside that retirement at delivery and after the callback. A pending or settled observer of the same terminal retirement can await its one bounded diagnostic. Explicit disposal yields local 401. Replacing a cancelled pending diagnostic yields 401, while replacing a settled diagnostic yields 409. Both discard the obsolete body detail and delay.

The document has one visibility listener while it has subscribers. Each dispatch gets a fresh identity. A client retires its previous reads once for that refresh. Participating subscribers share a native promise per resource, including across asynchronous source preparation while the observed result remains current. A later physical GET supersedes that resource. Invalidation clears the refresh maps. An observer whose Retry-After is still running requests a fresh read at its own deadline. Another subscriber becoming visible cannot shorten the wait. A manual refresh, epoch change, registration invalidation or session replacement advances the backoff generation. The existing public read and poll signatures continue to apply.

A shared transport rejection keeps a private snapshot for polling callbacks. Native Error readers share a frozen direct failure. A reader inspecting a nested cause receives a detached copy. A polling callback receives its own diagnostic, so it can annotate it for display. The native fetch TypeError retains its message and cloneable cause. A transport value that cannot be cloned has a safe Error fallback.

## Consequences

Seven additional tests use the existing public client and polling interface. They cover mixed outcomes, body cancellation versus settlement, delayed projections, cross-subscriber sharing, separate deadlines and independently mutable observer diagnostics. The original tests remain a byte-identical prefix. The mounted shell uses the same client and teardown entry. Its single-subscriber browser journey and the shared-interface Node tests establish different parts of the contract.

## Alternatives considered

A per-subscriber refresh issues competing GETs. A permanent result cache would allow a later event to reuse old data. Giving a failure the authority of every earlier successful dependency loses the deciding HTTP response. Giving success that same exception would allow stale data to be presented. Freezing only the top-level field of a shared error leaves a mutable nested cause.

## Revisit trigger

Recheck the lifetime and delivery tests when a new consumer introduces a transport or scheduling source with different freshness, cancellation or error semantics.
