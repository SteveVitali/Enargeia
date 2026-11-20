# ADR-048 — Preserve HTTP retry deadlines through same-epoch reads

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d criteria 6 and 7, 115a deliverable 4, E201 §§2–4, canonical §16.4. Amends ADR-047.

## Context

At `7f826f47` a second registration GET started in the same millisecond as a 429 that requested a 19-second wait. A successful capability read between the refusal and a visibility event had re-established the same opaque epoch. In the opposite direction, a registration transport failure released a capability poll from its deadline. The frozen observations also describe how application projections, delayed subscribers and injected transports behave. [Independent findings](../build/reports/reviews/REPAIR01D-r6/findings.md)

## Decision

Registration failure still retires display, observations and read handles. For scheduling, the client remembers the last validated epoch in the session. The first valid epoch and re-establishment of that same epoch preserve outstanding waits. A different validated epoch or explicit session replacement starts new scheduling lifetimes for both reads. An explicit manual registration refresh replaces registration’s wait. A document visibility event honors each participating observer’s outstanding deadline.

An HTTP failure supplies the wait for its own resource. A successful compound projection may use multiple reads. Its schedule holds for the current projection. If a contributing resource is replaced, each surviving response retains its own HTTP wait up to the delay the producer selected. The client records that wait from the validated response at delivery. The remembered epoch and wait carry scheduling information only. Every GET and display still follows the existing session, read-generation and validation checks.

The application supplies the value returned by a polling function or projection. `observe` receives the same value, including its prototype and private class fields. A producer handing mutable fields to a consumer must allocate those fields per delivery. A memoizing producer may share immutable state or make a fresh editable view for each callback. Poll samples scheduling fields before invoking each callback. The mounted Shell creates a fresh wrapper per projection and shares the client’s deeply read-only page.

Overlapping reads of the same resource and query share a physical GET, validation and native promise. During a visibility dispatch a delayed source can reuse a settled result while an observer still tracks its freshness. Once the last observer releases it, a later source can issue a fresh GET. Both readers in frozen observation 3 received current data and the second source bound after settlement and release.

Direct readers of a coalesced promise share its rejection. The client provides a stable typed ReadError with detached Problem data, and stable native fetch Errors with detached ordinary cloneable causes. Injected adapters that supply structured error detail should reject with a native Error and place that detail in its cause. Callers treating other adapter-defined rejection shapes as data must treat the shared rejection as read-only. Polling observers receive their own snapshots of supported diagnostic data.

## Consequences

Frozen observations 2 and 4 reproduce when application code mutates a shared application projection or a direct reader mutates a shared non-Error rejection. These cases are outside the independent-mutable-value guarantees above. Observation 3 measures a subsequent read after settlement. All three observations and their original expectations remain in the frozen record. The new class-valued consumer test exercises separately owned mutable state on one shared page. The existing native TypeError and nested-Problem tests exercise the recommended diagnostic contracts.

## Alternatives considered

Advancing one backoff counter during every cache retirement lost valid server deadlines. Keeping a failed registration’s policy epoch current would let scheduling concerns affect display validity. Cloning every generic projection discards class behavior. Keeping settled responses after all freshness observers have gone would require a separate cache validity and eviction policy.

## Revisit trigger

Recheck the decision when adding another read or manual refresh operation, a consumer requiring a settled response cache, or an adapter promising independently mutable custom rejection values.
