# ADR-068 — Stream finite fetch bodies from the renderer instead of pausing them

- **Date:** 2026-11-25
- **Status:** Proposed (partial: see Residual)
- **Ticket:** REPAIR01D, AC6–7; amends ADR-061 for fetch captures only; ADR-062 and ADR-063 unchanged; corrects the cause recorded in ADR-067
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Hosted CI runs 45696250309 (f2b9379a) and 45702461522 (d90e0882) failed the same-browser journey at the empty registration step: `request 1 failed net::ERR_ABORTED [... paused … status 200; response 1 status 200; network … status 200; request 1 failed net::ERR_ABORTED; selected 1]`. Run 45503592574 (5f5ab3b5) failed the same way on the expiry 404 capture without a reload. Run 44833560687 (9529f822) shows the same pre-ADR-063 signature.

The failure was reproduced at the pinned Playwright 1.64.1 image (`mcr.microsoft.com/playwright:v1.64.1-noble`, headless Chromium) on Linux with the container limited to 4 CPUs, like the hosted runner. Before that limit it passed 70/70. At d90e0882 it failed 7/30 journeys, at the empty (line 46), denied (line 66) and expiry captures and inside `checkPreviousDocumentRefusal`. A temporary page and DevTools trace (not committed) showed the following.

- The aborted request carried the reloaded document's loader ID. ADR-064's commit count had classified it correctly. ADR-067's outgoing-document explanation does not cover this failure.
- The page's fetch read the complete 205-byte body, saw end of stream and rendered "Current registration checked.". No `AbortController.abort`, reader or stream `cancel` ran in that document. Chromium still emitted `Network.loadingFailed net::ERR_ABORTED canceled=true` between the last chunk and end of stream.
- The 403 and 404 captures followed the same pattern: the body was fully read before the reported cancellation.
- Without the journey's context route the step still failed 6/30, so Playwright's routing layer is not required.
- With a 100 ms wait before `Fetch.continueRequest` the artifact disappeared (0/30). With a 100 ms wait before `Fetch.getResponseBody` it fell to 1/30. A smaller test page never showed it (0/2000).

The cause is the instrument, not the product. ADR-061 pauses the response, reads the body and resumes. DevTools then hands Blink a complete body and its completion together. On a busy renderer just after a reload, Blink can report that exchange as cancelled after delivering every byte to script. The workbench client neither aborts nor discards its bootstrap read. A delay only lowers the rate, and no protocol event marks when resuming is safe.

## Decision

For `kind: "fetch"`, `withResponseBody` pauses only at the request stage. For the paused request it first sends `Network.streamResourceContent` on its own session, then resumes the request. It awaits neither command. If it awaited the stream command, a pending main-frame navigation would hold that command. In `checkPreviousDocumentRefusal` the held navigation waits for the read, so the capture would deadlock (observed). The reply supplies any buffered bytes. Each later `Network.dataReceived` supplies a chunk. The body completes at that request's `Network.loadingFinished`. `Network.loadingFailed`, a failed stream command, or completion before streaming began produces an error. The response is never paused, so Chromium delivers it through its ordinary path.

Navigation and submission captures keep the ADR-061 response-stage pause. ADR-062's requirement is unchanged: the selected request must emit `requestfinished`. ADR-063's correlation is unchanged: full URL, status, frame, method, resource type and network request ID. A streamed capture takes its status from that request's `Network.responseReceived`, and a capture without a status cannot match. All callers, expected values and fixtures are byte-identical.

## Evidence

All counts are same-browser journeys in the 4-CPU container.

| Helper | Passed | Failures |
| --- | --- | --- |
| ADR-061 pause (d90e0882) | 23/30 | ERR_ABORTED at the empty, denied and expiry captures, and 2 `checkPreviousDocumentRefusal` failures |
| Pause plus 100 ms before resume (probe only) | 29/30 | 1 `checkPreviousDocumentRefusal` (second document missing) |
| Streamed fetch capture (this ADR) | 28/30 | ERR_ABORTED on two 403 refusal captures: denied (line 66) and stale token |

`response-body.spec.ts` passes unchanged on macOS. It covers:

- the complete exchange, and a truncated one that yields `ERR_CONTENT_LENGTH_MISMATCH`;
- the abort, pending, ambiguous and short correlations;
- page closure.

The full local browser suite passed except one stale-token 403 capture, which was the same residual.

## Residual (unresolved)

With the response no longer paused, the empty 200 capture (the hosted failure) did not fail in 30 runs. A 403 refusal capture still fails about 1 in 15 journeys. In the pause-mode page trace of a 403 capture, the client read all 27 bytes, Chromium then reported `canceled=true`, and only after that did the stream report end. The only `AbortController.abort` came after end of stream, and no reader or stream `cancel` ran before it. That trace was recorded under the pause, so the remaining 403 failures were not traced separately. This change is therefore not a complete fix for determinism. The remaining cause has not been isolated. A Blink cancellation when the stream closes before loader completion has not been ruled out, and neither has a client path specific to the refusal decode.

## Consequences

A streamed fetch body is the bytes the renderer delivered, which is what the page parses. Truncation and transfer failures still fail the selected request's terminal check. If Chromium drops `Network.streamResourceContent`, the capture fails visibly with "Expected exactly one captured body" or a stream error, not silently.

## Revisit trigger

Recheck on any Chromium or Playwright update, any change to fetch body consumption in the client, or any new fetch caller of `withResponseBody`.
