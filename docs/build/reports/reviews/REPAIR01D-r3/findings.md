# Independent affected frontend recheck

**Return REPAIR01D to root for a same-ticket correction and fresh affected recheck.** One major client finding, one moderate client finding and one moderate test finding remain on `5fc4db6a2ea9baa2dc39afa6e0d56d67a57ee851`. The ordinary single-poll path preserves all four tested HTTP refusals and their typed diagnostics. The full unchanged Node and Chromium suites passed. The following failures came from additional independently derived probes.

## 1. Major · A coalesced poll can present the previous session’s HTTP diagnostic after a synchronous replacement

**Locations.** `frontend/src/client.ts` lines 447–456 share the winning registration promise, lines 597–607 check lifecycle ownership and throw the resolved HTTP error, and lines 700–710 and 738–740 deliver it to the poll consumer. The check at line 600 applies to a read made against an already-retired client. The winning promise carries a plain ReadError through the other branch at line 740.

**Observed.** Two public polls start the same registration before its response. Exactly one transport supplies the 503. In the first poll’s failure callback the caller resets the client to a valid replacement scope and starts a normal registration. The second poll’s still-queued failure callback then receives the full old 503, including its old synthetic request ID. The replacement read succeeds with 200. The second poll is still subscribed to the same client and publishes that obsolete refusal after the reset. Its terminal branch also stops that poll. The probe makes no changes to either consumer’s error and adds no delay to either read.

**Consequence.** A second shared-client consumer can show an obsolete dependency failure and lose subsequent refreshes while the new scope has a usable registration. This concerns pending callback delivery. Transport cleanup succeeded. The mounted application creates a fresh client on a full page load, and the mounted reset/re-login test passed. The two-poll defect was observed through the exported client and poll interfaces. No protected disclosure or failed replacement transport was observed.

**Evidence.** `delivery-probe.mjs` first test, `delivery.log`, exit 1 on the stale Problem comparison. The two no-change consumers in `replacement-neighbors.mjs` both correctly receive 503 and 23,000 ms. Explicitly refreshing poll generations after replacement also prevents the second observer seeing the old diagnostic. A repair should cover the interval between the winning shared promise settling and each still-subscribed poll presenting that result.

## 2. Moderate · A caller can consume part of the diagnostic replayed to later polls

**Locations.** `frontend/src/client.ts` lines 246–247, 597–606, and the mutable Problem members in `frontend/src/wire.generated.ts`. The promise kept by the client resolves to the same ReadError and nested Problem given to the direct consumer. A new poll reports that object again.

**Observed.** A valid 503 carries one safe next-operation ID. The direct caller consumes the item with the public typed array’s `shift()` method. A later, separate poll receives an empty list. No second transport occurs. HTTP 503 and Retry-After 23 s survive. The original server fixture still has its one operation. See `delivery-probe.mjs` second test and the exact difference in `delivery.log`. The unchanged-consumer case passes in `lifecycle-probe.mjs`.

**Consequence.** Two consumers can see different recovery actions for the same retained response. The current Shell reads the status only. The problem affects the shared typed API for callers that consume or transform the returned data. Retain a private diagnostic value and give each delivery a detached value, or enforce an immutable contract all the way through the nested fields.

## 3. Moderate · The mounted retry-count assertion includes ordinary reads before the refusal

**Locations.** `frontend/tests/shell.spec.ts` lines 554–560 start counting all matching requests before filling the search field and arming the fixture. Line 589 expects exactly one request. A successful visible read schedules the next normal poll in `frontend/src/client.ts` lines 634–642 and 732–736.

**Observed.** The isolated scheduling variant adds a passive wait for the next normal 200 after attaching the listener. It issues no GET and leaves every product byte, fixture, original assertion and expectation in place. The normal poll and intended refusal were both counted. The unchanged assertion failed with expected 1, received 2. The captured UI message was “Current control unavailable · OPS01”, direct status 503 and the peer-open check returned false for `peer_closed`. The original unmodified Chromium suite passed all four tests in the ordinary schedule. The scheduled variant ran once, exit 1 at the count assertion. See `shell-schedule.spec.ts.patch`, `playwright.config.ts.patch`, `scheduling.log` and `browser.log`.

**Consequence.** A healthy read that precedes the phase under test can fail CI when the controller yields long enough for a regular poll. Synchronize the measurement to the identified refusal and count subsequent refresh requests. Keep the genuine 503, rendered state and physical peer checks. The older hosted CDP failure has no established cause in this review.

## Independence and limits

The comparison base is `5bbcd37bbe30a36ba80aae37969aa1d15fd89524`. I read the actual changed frontend implementation and both test files in full, the complete code/test diff, mounted caller and source-derived interfaces. The approved early packet included historical plan/review summaries for other scopes, original ticket observations and comments in the actual code/tests. A diff name-status listing exposed names of prior r2 report and probe files. I did not open their contents, the author’s controls/rationale, ADR041+, author ledger, PR body or commit messages before this freeze. The filename exposure disclosed some prior topic names. The new delivery and scheduling probes above derive from the public interfaces, the original AC6 and the new code. This is an independent affected recheck. The 57-file early manifest contained no raw CDP error log. No causal inference is made from its absence or from the local green baseline.

Independent findings apply to ordinary fixture reads and presentation. The refused authentication pre-fix and authentication guard-removal evidence remains UNVERIFIED under B51. F037, full-ticket independent review, whole-repair primitive audit, separate blind whole-A1 audit, integration, outstanding exact-head checks and all original external or human gates remain with their owners. No ticket acceptance, readiness or stacking follows.
