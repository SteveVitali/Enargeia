# ADR-062 — Confirm completion of the observed browser transfer

- **Status:** Proposed for affected recheck
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Spec:** 115d AC6–7, 115a deliverables 2, 4 and 5, ADR-061 and the R20 finding
- **Harness:** codex-cli/gpt-6.2-astra/high

## Context

Chromium's response-stage interception can return a complete-looking JSON value or form label from a response that ends early. At 7f3251b3, the browser recorded a length mismatch while the test helper returned those bytes. The original assertions require the full representation from the selected request.

## Decision

The finite-response test helper registers Playwright request lifecycle listeners before the action. It accepts the captured bytes only after the exact request associated with the selected response emits `requestfinished`. A matching failure, page closure or crash before that event prevents a successful observation. The helper retains the single-request and single-capture checks, including frame, method, resource kind, URL and status. It removes its listeners and detaches the page's DevTools session on exit.

All seven callers retain ADR-061’s selected actor, original action and complete JSON, HTML, request identifier, status, header and size comparisons. No original expected value or fixture changed. Two loopback tests serve the same finite JSON or HTML bytes in a completed exchange and in an exchange that advertises 23 additional bytes. Each checks the selected request and its terminal state.

## Consequences

The known failure now rejects even when the partial representation contains the entire expected JSON object or form identifier. The original stalled-body, pagehide and socket-closure paths continue to run outside the observer. The two added presentation inputs exercise the typed authority banner and the untyped 403 fallback for JSON null.

## Alternatives considered

The pinned Playwright client resolves `Response.finished()` on its request-finished event. Its request-failed handler records the error and emits a separate event. Waiting only on the former can leave a failed exchange pending until the page closes. A comparison with Content-Length alone would also use an encoded wire length for potentially decoded bytes and would miss other transfer failures.

## Revisit trigger

Recheck both terminal event paths and the original wire comparisons when changing Chromium, Playwright, interception or the finite-response callers.
