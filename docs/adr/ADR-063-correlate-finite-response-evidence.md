# ADR-063 — Correlate finite response evidence with the selected browser request

- **Date:** 2026-11-20
- **Status:** Proposed for affected recheck
- **Ticket:** REPAIR01D, AC6–7, parent 115/115a, ADR-061 and ADR-062
- **Harness:** codex-cli/gpt-6.2-astra/high, server model and effort independently unverified

## Context

On CI head 9529f822 the same-browser empty-registration test stopped at its transfer comparison. The hosted log lacks the selected request and terminal event. On the pinned local browser, a separate reproduction recorded request 1 aborting before reload and request 2 finishing after reload. The page rendered the second response’s empty items array. The helper reported the first failure.

## Decision

| Previous comparison | Replacement |
| --- | --- |
| Compare the first terminal event across matching requests with the request returned by the action. | Record each matching Playwright Request’s terminal outcome from the start of the observation. Require successful completion of the exact Request owned by the returned Response. A previous failure, success or outstanding request cannot decide it. |
| Require one request and one captured body for the whole observation, then compare URL and status. | Require the selected Request’s response to be unique among observed responses with its full URL and status. Require one matching delivered Chromium response in the scoped frame, method and resource type. Read the one paused body with its Network request ID, URL and status. An unresolved or ambiguous match fails. |
| Detach unconditionally in cleanup, allowing detach failure to replace an earlier exception. | Keep the first observation error as the cause, include the ordering of document, request, response and terminal events, and propagate a detach failure when it is the first error. |

The seven original callers and expectations are byte-identical. Empty and refused registration retain their exact JSON and presentation checks. The shell keeps its CSP, cache headers and gzip sum. Expiry and stale-token checks keep their status, media type, code and recovery checks. Both failed sign-in submissions keep the complete request identifier and layout/recovery assertions. An event trace contains ordinal or protocol identifiers and statuses. It omits response bodies, headers, account inputs and URL query values.

## Limits

Whole-body interception can alter delivery timing. Its callers select finite fixture shell HTML, registration results or sign-in HTML. Physical cancellation, stalled consumption and peer closure use the existing uninstrumented tests. The null-Origin case exercises browser presentation and the forwarded middleware fixture. If a request fails before headers and the action is still waiting for a response, the action’s timeout remains visible with the request failure in the event trace.

## Revisit trigger

Recheck these comparisons when changing Playwright, Chromium, routing or the finite producers.
