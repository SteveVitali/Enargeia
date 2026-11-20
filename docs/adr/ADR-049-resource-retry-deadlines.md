# ADR-049 — Apply HTTP retry deadlines before a poll repeats a resource

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d AC6–7, 115a deliverable 4, original 115, E201 §§2–4 and canonical §16.4. Amends ADR-048.

## Context

At `c66b90de` a 200 capability response requested 37 seconds and a 429 registration response requested five. The poll repeated both GETs at five seconds. In a separate case a validated registration requested 31 seconds. Visibility repeated it immediately while the application was projecting the result. Both observations came from timestamps at the fetch transport. [Independent review](../build/reports/reviews/REPAIR01D-r7/findings.md)

## Decision

The client records an absolute deadline for a validated page or a matching HTTP Problem at its resource. Registration has a fixed URL. Capability resources include their query values, with parameter names ordered for timing comparisons. Transport receives the caller's existing URL. A shorter response for the same resource preserves any longer outstanding wait. A success must win current ownership and bind its epoch before notifying application code. A stream still awaiting validation can be superseded under the existing read-lifetime rules.

Seconds run from completion of the response body. An HTTP date identifies an absolute time. The failure observer receives the HTTP status, safe Problem and original parsed Retry-After. Holding a decoded response in an asynchronous function, projector or callback cannot restart its HTTP clock. A producer forwarding a contributed HTTP interval uses that response's deadline. A distinct delay requested by a producer belongs to its projection. Standalone polling retains its own clock and scheduling contract.

The scheduler checks all bound resources on visibility, when arming a timer and when the timer wakes. A response completing after a sibling rejects can extend a scheduled wait. A poll also checks its actual query before it sends a GET, including on its first subscription or when its source chooses a different query. Waiting uses the poll's lifetime and rechecks the client when released. A deferred visibility event retains its fresh-read intent. Subscribers can share a current read from that event under the existing ownership rules. Explicit teardown cancels a waiting subscription.

The timing map survives display and query-cache invalidation in the same session and epoch. A genuine session or epoch replacement releases the old waits. Explicit manual registration refresh keeps ADR-048's registration-only replacement rule. Direct GETs retain their immediate public entry and overlapping promise behavior. A direct response can supply timing for a subsequent poll of that resource.

## Consequences

The first repeated pair in the 37-second case now starts at 37,100 ms from an initial clock of 100 ms. The observer still receives the complete 429 with 5,000 ms. A successful projection released at 30,100 ms still gets its requested fresh GET at 31,100 ms. A different cursor can be polled immediately. The regression suite retains every original assertion and adds physical request, delivery, and cancellation observations. The scheduler retains resource keys and deadlines in memory, and releases timing on session replacement.

## Alternatives considered

Computing the wait in the error callback loses other successful contributions. Computing it in the projector leaves a window before projection completes and makes the HTTP clock depend on application work. A single deadline for the whole client delays unrelated queries. Sharing a stored page after its read ownership ends would require a separate validity and retention contract.

## Revisit trigger

Recheck the key and lifetime rules when another pollable operation is added, query semantics change, or an operation defines a server limit shared across resources.
