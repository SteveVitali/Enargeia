# ADR-061 — Capture finite browser response bodies before Chromium releases them

- **Ticket:** REPAIR01D
- **Status:** Proposed for affected recheck
- **Date:** 2026-11-20
- **Harness:** codex-cli/gpt-6.2-astra/headless
- **Sources:** 115d deliverables 6–7, 115a deliverables 2, 4 and 5, account-flow §5, and the R19 review.

## Context

At f1893806 hosted CI saw the expected HTTP 200 for an empty registration. The R19 reviewer saw the expected HTTP 403 following step-up. In each case Chromium had already discarded the response when Playwright asked for its body. Neither attempt evaluated its body assertion. Hosted attempt 1 failed and attempt 2 was cancelled.

## Decision

For an assertion on the contents of a completed browser response, the test opens a DevTools session on the relevant page before its original action. Chromium pauses the matching response at headers. The test retains the binary body in memory, resumes the original request and detaches the session. The helper checks the main frame, resource type, method, endpoint, exact response URL and status. It requires one matching browser request, its actual Playwright response and one captured body. This also works for a script-free navigation. Each call is confined to a finite response and the original action.

The following comparisons move from a later DevTools read to the body captured from the same exchange. Status and header assertions still inspect the Playwright response.

| Original comparison at f1893806 | Captured representation and preserved expectation |
|---|---|
| Registration presentation, empty permitted GET | Decode UTF-8 JSON. HTTP 200 and an empty items array precede the existing current banner, time and empty-operation assertions. |
| Registration presentation, origin rejection | Decode UTF-8 JSON and compare the complete one-member object with code origin_rejected. The original middleware call, route fulfillment, 403 and unavailable-search assertions remain. |
| Shell size | Gzip the captured main-document bytes in the original HTML, JS and CSS sum, bounded at 153,600 bytes. Check the document's no-store and CSP headers on its response. |
| Registration expiry | The same visibility-triggered GET supplies HTTP 404, the Problem media type and the JSON code absent. The banner, observation retirement and fresh permitted reload still run. |
| Open tab following step-up | The same tab and stale CSRF state supply HTTP 403 and the JSON code csrf_rejected. Its subsequent reload link must return to the evaluation module and complete a permitted registration. |
| Failed ordinary sign-in | Decode the original POST 401 HTML as UTF-8. Match the complete request-ID expression including its following HTML delimiter. Check that exact identifier in the alert at both original layout sizes. |
| Failed escaped sign-in | Decode the original POST 400 HTML in each existing script and line-break variant. The same complete request-ID expression, focus, field, retry and recovered sign-in assertions run. |

## Consequences

The suite keeps its existing in-document clone for first-mounted registration parity and the independent direct API comparison. Asset and APIRequestContext responses keep their own body readers. The status-only observations use their existing path. Stream cancellation, stalled refusal, release and peer-closure scenarios run with the capture session detached. Browser bodies are transient and the helper records no response text or credentials.

## Alternatives considered

A later network-buffer read can fail after the response has left that buffer. A second HTTP exchange cannot establish the contents of the first. DOM text cannot establish the original wire representation or the compressed HTML size. A page-wide clone would add a reader to the streaming cases.

## Revisit trigger

Recheck response-stage interception, binary-body availability, request identity, peer closure and script-free navigation when changing the pinned browser, Playwright or the response carrier.
