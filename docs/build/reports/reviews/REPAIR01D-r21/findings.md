# REPAIR01D affected findings

Reviewed head `9529f8226ce58eacdec6559c5cea71cea7252139` against the test correction base `7f3251b325b9a0e4fcf21c1914a9bb2bc5a3bb76`. These findings concern the reliability and attribution of test evidence. The affected patch changes four test files.

## 1. Response interception can turn a cancelled transfer into a successful observation

At `frontend/tests/response-body.ts:50`, Chromium reads the entire response through `Fetch.getResponseBody` before the helper resumes delivery to the page. Waiting for the selected Playwright Request to finish is effective when the server breaks a transfer. It cannot recover the original timing once the observer has changed it.

Four paired Chromium runs used the same finite endpoint, actor behavior and two-part response. The first 20 bytes were a complete JSON value. The server scheduled 16 trailing whitespace bytes 320 ms later. The page aborted on its first read. Without interception all four requests produced AbortError and requestfailed/ERR_ABORTED. Each peer closed before the tail. With interception the page's first read contained all 36 bytes, all four requests emitted requestfinished, and the helper returned all 36 bytes as successful. An ordinary reader obtained all 36 in both configurations. An immediate abort at headers still failed under interception, but the server had already sent the tail. Each trial used one actual GET. See `diagnostics/cancel-repeat.mjs` and `diagnostics/logs/cancel-repeat.log`.

This is a false pass for an original-request transfer claim when consumer cancellation depends on delivery progress. It is not evidence of a failed account guard or restricted disclosure. The separately exercised physical stall/peer-close path uses no finite-body observer. Also, neither the CDP whole-body acquisition nor the retained list has a byte limit. In a bounded test the helper retained 2,097,153 bytes for a chunked registration response, before any application byte ceiling could constrain observer memory. See `diagnostics/logs/size.log`. Preserve the original transfer schedule, bound retention before allocation and keep the independently observed terminal outcome attached to the selected request.

## 2. The mounted middleware-denial assertion uses a substitute request

At `frontend/tests/registration-presentation.ts:32` the existing fixture runs `route.fetch` with a changed Origin and fulfills the browser request from the returned API response. The complete bytes captured for the browser belong to that fulfillment. The upstream response comes from a different client. On a harmless loopback fixture with the same route and browser `redirect: "error"`, an initial 302 followed by a 403 at a second path passed both the original URL/status and denial-body comparisons. The server saw two GETs. Continuing the browser request exposed its redirect refusal and produced only one server GET. A direct 403 neighbor worked in both cases. See `diagnostics/routed.mjs` and `diagnostics/logs/routed.log`. Chromium also stripped the attempted Origin override on the continued request, so replacing the method call alone is insufficient. This inherited caller supports a routed presentation test. An original middleware-exchange claim requires arranging the denial on the original incoming request and comparing that response.

## Failure diagnostics

At `frontend/tests/response-body.ts:88`, the helper waits for the action before inspecting the terminal event. With a mounted-style action awaiting response headers, a known pre-header request failure left the observation pending and surfaced only the action's response-wait timeout. Closing the page during acquisition instead surfaced a detach error from the finally block. Both refused bytes. See `diagnostics/logs/lifecycle2.log`. Preserve the first transfer or action error across teardown and allow a known terminal failure to end the observation. This is a diagnostic/lifetime issue, separate from the successful counterexample above.

## Frontend decisions

Both assigned AC6 distinctions have independent before, one-decision-copy and intact evidence. Their exact fixture scope, expected comparisons and neighboring outcomes are in coverage.md. The original AC1–5 historical account and release receipts remain UNVERIFIED. This review supplies no disposition changing that hold.
