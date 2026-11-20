# REPAIR01D affected frontend findings

Head `be1034e3d4b8abfd248e106b39a8ada2aa72c423` compared with `c66b90dec9e6d9f553bc34ca52e178f32c2f0ae8`. The independent dispositions below predate release of the author’s evidence. Exact file and evidence SHA-256 values accompany this record in freeze.json.

## Major — one delayed resource cancels another resource’s current visible GET

At frontend/src/client.ts:1158 the first subscriber starts a refresh immediately. Line 1161 assigns a different Refresh object to a subscriber with a later deadline. When it wakes, lines 743 and 770–772 treat the same document event as another client-wide retirement. The earlier subscriber’s fresh response is still pending in the same session and policy epoch.

In the independent Chromium loopback check, two subscribers use the supported capability reader with distinct cursors. Both observe a first 200. A single visible transition starts A’s next GET. The server sends valid headers and holds A’s body. B honors its own one-second Retry-After. When B becomes due its GET completes, Chromium closes A’s connection before the fixture ends the response, and A’s unavailable callback receives 409. No later visibility event, manual refresh, disposal, epoch or session change occurred. With B’s delay set to zero, both subscribers receive their second success and A’s connection stays open until the server releases it. Both cases sent precisely two GETs per resource. The controlled-clock Node check independently observes the outgoing A signal changing to aborted at B’s seven-second boundary.

This violates 115a deliverable 4’s fresh visibility read and 115d criterion 6’s read-ownership and coalescing duties on the supported shared poll API. The two-request caller model is exercised in frontend/tests/client.test.ts by the compound-resource and shared-visibility tests. A real same-epoch read becomes a spurious conflict. This affects multiple consumers of the exported interface. The current Shell mounts one registration poll. The probe demonstrates loss of valid work and a failed fresh observation. It observed no protected disclosure.

Evidence in browser-peer.mjs, browser-final.log, browser-neighbor.log, independent.test.mjs and final-intact.log. The standalone Chromium fixture serves the actual client module and uses native fetch and real timers. The committed mounted suite provides the separate evidence for the real Shell. The base-visibility control fails earlier because B sends before its deadline at the prior head. That failure alone cannot establish the later physical cancellation there.

## Moderate — a subscriber already waiting for the same visible refresh receives it one interval late

At frontend/src/client.ts:88–95 the timer for a subscriber waiting before its first binding is restarted whenever the resource receives another deadline. Lines 749–756 enter this wait. A waiter checks whether the active refresh already has a shareable result only after waking and reentering share at line 765. The previously bound subscriber path can already join such a result through lines 1133–1135.

Two new subscribers to the same resource receive the same visibility event during a seven-second backoff. At clock 8000 the first obtains the next response with a renewed seven-second interval and starts a projection that is held open. The second timer task is staggered by one millisecond. By 8001 the second subscriber has received nothing. At 15000 it receives the same result without any additional GET. The successful pending-response neighbor delivers to both at their common deadline. The failed assertion concerns timely delivery within the same active refresh while a peer still observes the result. It requires neither a new GET nor storage of a response after all observers leave.

115d criterion 6 preserves coalesced delivery. The existing test “a peer waking just after the shared fresh GET validates can join that delivery” exercises this behavior for subscribers previously bound to a read. The newly waiting path delays the visible update by another entire Retry-After interval. The controlled timer models a microtask checkpoint between two eligible timer tasks. This second timing case has Node fixture evidence only. Evidence in independent.test.mjs and final-intact.log.

## Disposition

Return to root for a same-ticket repair and fresh affected recheck. Preserve the two affirmative deadline controls, physical cleanup, valid replacement sessions and the complete mounted/direct checks. The changed product and test paths are limited to frontend/src/client.ts and frontend/tests/client.test.ts. There was no Python or browser-fixture delta in this interval.

Independent freeze at 2026-11-20T05:17:32Z on be1034e3d4b8abfd248e106b39a8ada2aa72c423.

- frontend/src/client.ts — SHA-256 bb0e7d85ca50a4b97ca65fda64d75525ed416a19c362bdd73719816409c26835
- frontend/tests/client.test.ts — SHA-256 25bcdff07ad8c7f0464ed2c4ce5a2c66035e72789cb4bb6c9486eedb9d1d939a
