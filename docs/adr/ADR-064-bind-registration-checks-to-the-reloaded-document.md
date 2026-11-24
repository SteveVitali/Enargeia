# ADR-064 — Bind registration checks to the reloaded document

- **Date:** 2026-11-24
- **Status:** Proposed for affected recheck
- **Ticket:** REPAIR01D, AC7 and parent 115/115a
- **Harness:** Codex child, requested gpt-6.2-astra/high, serving model and effort independently unverified

## Context

The outgoing Shell can complete a visibility poll while a native reload is waiting for its document. Chromium keeps the same main frame across that navigation. A middleware 403 with an unrecognized transport code and an invalid registration 200 both produce the same unverified banner and operation-search message. The R22 review observed that the test could combine the outgoing 403 with the incoming document’s UI and pass.

## Decision

For these finite fixtures, register listeners before starting the reload. Select the exact endpoint’s main-frame GET fetch when its request starts after the frame navigates. Obtain the response from that Request. Require one main-frame navigation across the operation. This also covers a bootstrap that starts before the reload’s load event. The ADR-063 observer continues to check the selected request’s transfer and bytes.

| Existing comparison | Adjustment |
| --- | --- |
| Empty and refused registration, plus seven routed presentation cases | Replace the pre-reload URL-only response selection with the new document’s request. Keep the original status, body, banner, time and scoped-operation expectations. |
| Measured shell reload alongside its registration | Keep the native reload’s finite document capture, no-store/CSP, size, authenticated context, expected registration status and visible operation. Bind the registration response to the reloaded document. |
| GET with referrer suppressed and restricted registration | Both still require 403 and their respective UI states. Each checks the response to the new document’s request. |

## Consequences

The mounted same-browser journey also gates one native navigation until the outgoing document finishes its middleware 403. The incoming document then receives a deliberately malformed 200. Chromium loader IDs distinguish the two, and the original denial comparison must report expected 403 and actual 200. The genuine 403 case still exercises the fixture’s forwarded null-Origin middleware request, body and presentation. That forwarding and the timing effects of finite body capture remain part of the evidence qualification.

## Alternatives

A response waiter installed after reload can miss a fast bootstrap. A main-frame response waiter installed before reload also observes the outgoing document. Putting a new-document requirement in the general body observer would reject a caller’s deliberate selection of an older response.

## Revisit trigger

Recheck request-start and navigation ordering if the browser, runner or registration bootstrap changes, or a fixture begins navigating more than once during a comparison.
