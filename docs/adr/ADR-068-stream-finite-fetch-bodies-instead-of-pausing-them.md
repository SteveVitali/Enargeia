# ADR-068 — Stream finite fetch bodies from the renderer instead of pausing them

- **Date:** 2026-11-25
- **Status:** Proposed
- **Ticket:** REPAIR01D, AC6–7; amends ADR-061 for fetch captures only; narrows ADR-062 for one locally cancelled fetch case; ADR-063 unchanged; corrects the cause recorded in ADR-067; hardens the ADR-064 and ADR-067 helpers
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

### Locally cancelled complete fetch bodies (2026-11-25T23:30:00Z)

A second traced run (not committed) isolated the residual below. In both failing refusal captures (a 404 Problem and the stale-token 403), the page read every byte and then saw a normal end of stream (`done: true`, not an error). Chromium emitted `Network.loadingFailed net::ERR_ABORTED canceled=true` with no `loadingFinished`, within about 0.1 ms of that end of stream. Before the cancellation, the document made no reader or stream `cancel` call, aborted no fetch signal and called `AbortController.abort` nowhere. The only later abort is the poll's own invocation lifetime, which is not wired to the fetch signal and came after Playwright had already reported the failure. The client does not cancel a refusal body, so no product change is warranted.

With the capture disabled entirely (no `Fetch.enable`, no streaming; Playwright's context route only), the same `ERR_ABORTED` still hit 3 of 30 journeys: two on 200 registration reads and one on a 403. A second run of 30 had none. The cancellation is therefore Chromium's, not the capture's. In the Blink sources examined, `ResourceLoader::HandleError` aborts the body loader, and the stream ends normally only if the data pipe has already been completed, so a page-visible end of stream means the network exchange completed. The workbench's wsgiref responses carry no `Content-Length`, so no network event can confirm completeness once Chromium reports the cancellation.

For `kind: "fetch"` only, `withResponseBody` accepts a selected request whose terminal is `failed net::ERR_ABORTED` only if all of these hold:

- its own `Network.loadingFailed` reported `canceled: true`, after streaming began;
- the response is JSON (`application/json` or `+json`) without a non-identity `Content-Encoding`;
- a declared `Content-Length` equals the byte count;
- the bytes decode as strict UTF-8 and parse as one JSON object or array.

A strict prefix of a JSON object or array never parses, so a short body still fails. Every other failure keeps ADR-062's message and fails. Its ordering record then shows `request N cancelled after a complete body`. Navigation and submission captures are unchanged.

From an independent review, `withReloadedRegistration` now also binds its selected read to Chromium's per-document loader ID, as `checkPreviousDocumentRefusal` does. It requires exactly one main-frame document request during the reload, the same position among the main frame's registration GETs in both the Playwright and the DevTools order, that document's loader ID and the same status. The registration read tracker clears its pending set on each main-frame commit. The workbench performs no same-document navigation, and a replaced document's reads can no longer report. Both changes ran in every journey above. No seeded-defect control exercises them.

## Evidence

All counts are same-browser journeys in the 4-CPU container.

| Helper | Passed | Failures |
| --- | --- | --- |
| ADR-061 pause (d90e0882) | 23/30 | ERR_ABORTED at the empty, denied and expiry captures, and 2 `checkPreviousDocumentRefusal` failures |
| Pause plus 100 ms before resume (probe only) | 29/30 | 1 `checkPreviousDocumentRefusal` (second document missing) |
| Streamed fetch capture | 28/30 | ERR_ABORTED on two 403 refusal captures: denied (line 66) and stale token |
| Streamed, traced (probe only) | 28/30 | ERR_ABORTED after a complete body on a 404 Problem and the stale-token 403 |
| No capture at all (probe only) | 27/30, then 30/30 | ERR_ABORTED on two 200 reads and one 403 |
| Streamed plus complete-cancellation acceptance (this ADR) | 40/40 consecutive (one worker) | none; the full browser suite then passed 31/31 once |

`response-body.spec.ts` passes unchanged on macOS. It covers:

- the complete exchange, and a truncated one that yields `ERR_CONTENT_LENGTH_MISMATCH`;
- the abort, pending, ambiguous and short correlations;
- page closure.

Four loopback controls cover the cancellation path. The page reads a held 403 JSON exchange and then cancels it, or the server resets it. The complete body passes. A 12-byte prefix fails, a complete body under a `Content-Length` 7 bytes larger fails, and a complete chunked body ended by a reset fails. Each control was checked against a seeded defect, and the defect was then removed:

- the 94b0f20c helper fails the complete case;
- dropping the JSON-completeness check fails the prefix and declared cases;
- dropping the length check fails the declared case;
- accepting any failure as a cancellation fails the reset case.

The earlier short-transfer, correlation and page-closure controls still pass, and the whole file passed 140/140 in a 10-repeat run. On macOS, `make test-browser` passed 31/31 at default timeouts, and `make lint` and the 108 frontend unit tests passed.

## Consequences

A streamed fetch body is the bytes the renderer delivered, which is what the page parses. Truncation and transfer failures still fail the selected request's terminal check. A locally cancelled fetch passes only with a complete JSON object or array. A fetch caller with a non-JSON body, or with a bare JSON scalar, cannot use the cancellation path. If Chromium drops `Network.streamResourceContent`, the capture fails visibly with "Expected exactly one captured body" or a stream error, not silently.

## Revisit trigger

Recheck on any Chromium or Playwright update, any change to fetch body consumption in the client, any server framing change (a declared `Content-Length` would allow an exact length check), or any new fetch caller of `withResponseBody`.
