# ADR-050 — Scope visibility refresh to the physical read

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115d AC6–7, 115a deliverable 4, canonical §16.4 and E201 §3. Amends the visibility lifetime in ADR-046/047 and retains ADR-049 response deadlines.

## Context

At `be1034e3`, a single visible event started a fresh cursor A request immediately and a fresh cursor B request one second later. Chromium closed A’s connection before the server finished its valid response. B succeeded and A reported 409. Two observers waiting for their first registration binding exposed a second timing error. The second observer received the very same response seven seconds after its peer started projecting it. [Independent observations](../build/reports/reviews/REPAIR01D-r8/findings.md)

## Decision

Give each visibility dispatch an ordinal and carry it through timer wakes and asynchronous preparation. A physical GET records the most recent ordinal when the client reserves its promise. An older queued event can therefore recognize a read started after that event, including one started for a later dispatch. The request URL identifies the transport to share or retire. ADR-049’s normalized resource key continues to identify the server’s deadline.

| State at the requested URL | Action |
|---|---|
| Current pending GET started after the requested event | Join its promise. Ordinary direct callers also share the pending read. |
| Current settled visible result with an observer, fresh enough for the event | Join the existing delivery. The last observer releases the entry. |
| A physical GET is needed and the HTTP deadline is in the future | Wait, then check the available read, deadline, invocation and session again. Starting or settling a shareable read wakes waiters. |
| A physical GET is due | Reserve the new promise, retire any obsolete request at that URL and start transport if the new owner is still current. Reentrant cancellation or transport startup can install a successor. |

A fresh GET supersedes the previous projection at that URL and ends its eligibility to inherit a later refusal. An ordinary GET supersedes the previous projection within the same read generation. A genuine session or policy-epoch transition, scope loss, explicit disposal and manual registration refresh retain their client-wide retirement behavior. The terminal diagnostic uses its existing bounded reader and delivery checks. The app continues to own its projected values.

## Consequences

The staggered Chromium requests for both cursors finish with 200. The server observes A’s connection open until it sends the remaining bytes. First-bind peers can observe the fresh result at the first eligible time, including when the response establishes a replacement epoch. Releasing the last peer makes a subsequent reader issue another GET once the server permits it. Nine appended regression cases exercise these transitions through the public client. The complete preceding test file is a byte-identical prefix.

## Alternatives considered

Dividing an event by deadline lets one resource cancel another. Retiring the entire client on the first deferred bind can also cancel work started by a newer event in another observer. Treating every settled response as available would extend its lifetime beyond the last observer. A timer that checks only the next permitted GET can miss an active delivery.

## Revisit trigger

Recheck the resource identity and scope of retirement when a new operation shares a server deadline or when the client gains a new authority boundary.
