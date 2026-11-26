# ADR-046 — Bind workbench polling to the originating reads

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d criteria 6–7, 115a deliverable 4, canonical §16.4, E201 §§2–4, ADR-038 and ADR-041–045

## Context

At `9dd7f7d3` a valid manual refresh could finish while an asynchronous projection still held the preceding result. A scalar projection and a wrapper both lost the association stored on the original page. The same race affected a 429 and an offline transport error. Supplying a valid catalog binding during a 503 callback could leave the replacement poll stopped. Two observers could also share mutable success data or override a newly returned polling deadline.

## Decision

The shared client binds each poll invocation to the requests it actually starts or joins. Function and object sources receive a `PollRequest`. Pass that object to `client.registration(request)` or `client.capabilities(params, request)` for each contributing read, including reads started after an await. The invocation retains its dependencies through wrapping, projecting to scalars, rejection and delivery. A visible refresh retires the prior generation once per participating client. A subsequent physical request for the same query also supersedes its pending projection when the epoch stays equal. A separate query can retain its own current result.

Each read captures its starting session and version. The winning epoch change or registration failure owns the version advance caused by processing that response. A scope-losing HTTP response owns the bounded Problem decode through header-time retirement and synchronous notification. Polls waiting for that retirement can receive the complete diagnostic after settlement. A direct read on the stopped client receives its local 401. An explicitly cancelled pending diagnostic delivers 401. A settled result superseded by an active replacement delivers 409 with no old detail or retry delay. New direct callers can keep using `registration()`, `registration(true)` and `capabilities(params)`.

**Internal API correction.** A source independent of the workbench client now uses `poll({ standalone: read }, …)`. Its read function receives the original boolean freshness flag. A client-backed invocation with zero bound reads reports a local 502 and stops. An adapter that assembles several responses must pass the invocation to each client read. The poll can check only those declared dependencies. Ownership of application work independently scheduled after a delivery stays with that application.

Concurrent direct callers retain the same native promise and share validation and transport. Validated registration and capability pages are deeply read-only. Consumers can use `toSorted()` or copy the portion they need to edit. The public wire representation and order remain intact.

The poll captures the terminal flag and retry deadline before invoking the consumer. It handles visibility reported during the callback after checking for stop or replacement, so a continuing owner honors the full server backoff and a replacement can resume on its own cadence.

## Consequences

The mounted Shell forwards its request to registration. The existing unit cases with standalone clocks or independently constructed refusals now declare their producer explicitly. Client-backed helpers forward the request, including the capability sibling test. All original assertion expressions are retained in order. The mounted test adds two assertions to the real account journey. A browser listener records the second visible event and the displayed status within that event. A private fixture pipe releases the genuine 503 body only after the event, and confirms the response was still pending. Fixture shutdown releases any outstanding wait. The separate pagehide path still observes the live peer close before body release.

## Alternatives considered

Associating ownership with a decoded object or thrown error loses the association when a projection wraps a value or a transport reuses an error. Capturing only the synchronous call stack misses a read started after an await. Inferring independence from an unbound callback would accept both genuine standalone producers and adapters that discarded their read context. An eight-second delay let a settled terminal banner satisfy the earlier mounted check.

## Revisit trigger

Revisit when a new workbench consumer combines additional resources, changes the scope of visibility refresh, supports an additional transport, or requires editable per-consumer copies of successful pages.
