# ADR-051 — One resource identity for equivalent capability queries

- **Status:** Proposed, pending independent review
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Sources:** 115d criterion 6, 115a deliverable 4, canonical §16.4, E201 §3 and the effective arch_c01_4 parameters. Amends ADR-050. ADR-049 governs HTTP deadlines.

## Context

At `0dd9d7b5`, one observer was still projecting page-2 when another observer received page-3 from a visible refresh of the same cursor and limit. Changing only the insertion order of those two parameters let the older observer publish page-2. The two URL strings differed, while the client's retry scheduler already treated them as the same query. [Independent R9 observation](../build/reports/reviews/REPAIR01D-r9/findings.md)

## Decision

Use the existing resource key from the validated, name-sorted query parameters for pending and observed reads, query-cache keys, retry deadlines, and notifications that supersede an older projection. The fetcher receives the URL constructed before sorting. Each supplied parameter and its value participate in identity. An omitted limit and an explicit default limit remain distinct. Session, generation and visibility-event checks still determine which read can satisfy a caller.

Capture the resource’s current absolute retry deadline on each physical read at startup. Direct callers may issue an early GET and share its promise. Polls can join a current read once its captured deadline has elapsed. This also covers a direct GET that remains pending across the deadline. A new Retry-After on that response governs the next GET while an eligible peer can still join the observed delivery. The existing wait rechecks availability, time and ownership on wake.

## Consequences

Reordered pending reads share one native promise. A newer visible observation supersedes a delayed same-query projection at a fixed epoch. A different cursor, limit or filter can finish independently. The pool keeps its existing release on last observer, and the new scheduling fact lives only on the read. The public API, application projection contract and original outgoing URL assertion are preserved.

## Alternatives considered

Sorting the URL supplied to fetch would change an existing transport contract. Using the caller-ordered URL for retirement allows two owners for the same query. Letting every pending direct read satisfy a waiting poll shortens an existing server deadline. Preventing all joins during backoff delays peers that can receive a result already obtained on time.

## Revisit trigger

Reassess the identity when the typed operation admits repeated parameter names, positional meaning, or a server-defined limit across multiple resources.
