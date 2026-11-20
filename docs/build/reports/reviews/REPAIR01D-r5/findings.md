# Independent affected recheck of REPAIR01D

**Return to root for repair on draft PR37.** Two major findings affect supported client-backed polls. A third finding concerns ordinary transport failures. The single-reader mounted shell and its disposal path passed their fixture checks.

## Major 1. A successful first read masks the second read’s terminal diagnostic

In `frontend/src/client.ts:825–834`, ownership of an invocation becomes closed if *any* participating delivery is closed. The second read can own a still-current terminal diagnostic at lines 709–732 and 945–959. At lines 926–936 the closed first delivery causes the actual error to be replaced with a generic 401.

The independent Node probe passed the same PollRequest into two consecutive reads on one WorkbenchClient. Capabilities returned a valid page. Registration then returned a closed typed Problem with a 13-second Retry-After. A subscriber called the public idempotent close during notification. With each of HTTP 401, 403, registration 404 and 503, the original observer received status 401, zero delay and no Problem. A later observer received the correct status, code and 13000 ms from that very response. Removing only the successful first read from the sequence restored the correct diagnostic in all four cases. Each case notified once, and a legitimate reset and registration read succeeded.

A composed view can tell a signed-in user that the session ended when access was denied, an object was absent, or a dependency was unavailable. A genuine 401 loses its typed detail too. The single-registration Shell does not trigger this sequence. Use the four `prior successful contribution=true` cases in `poll-check.mjs` and the matched false controls. No account or server guard was changed.

## Major 2. One visible transition makes two subscribers cancel each other’s refresh

In `frontend/src/client.ts:837–849` each poll independently starts a fresh invocation. Lines 543–556 retire all client reads before checking for a pending read to share. The set of refreshed clients belongs to each individual invocation (lines 854–865). The second listener for one document event therefore retires the GET that the first listener just started.

Two polls used the same client, registration path and document. Both got the same initial valid page through one GET. After one hidden transition and one visible transition, with unchanged session, binding, epoch and valid HTTP responses throughout, three total GETs had started. The first subscriber received 409 and the second received the valid page. One subscriber alone saw two successes from two total GETs. The class-valued asynchronous projection returned its normal value in the intact neighbor. The two-subscriber case expected one fresh shared GET and two valid observations.

This causes a false refresh failure and redundant traffic in a shared workbench view. The first subscriber can clear a usable display until its next poll. The observed Shell currently mounts one poll. This result applies to the exported shared interface. See the `one document visibility transition` cases in `poll-check.mjs`.

## Moderate 3. A consumer can change a peer’s ordinary network error

`frontend/src/client.ts:580–582` freezes ReadError only. Lines 909–923 and 938–943 pass an ordinary transport Error through to both failure callbacks by reference. On a single coalesced GET that rejected with a TypeError, the first observer annotated its error message. The second then read the first observer’s display text. When neither annotated, both saw the original transport message. See `transport-errors.mjs` and `transport-errors.log`.

Typed Problems and frozen decoded success pages passed the separate ownership checks. The observed defect affects the generic failure callback, including normal fetch-style TypeErrors. The current Shell does not render arbitrary exception messages. No authentication, cross-tenant disclosure or production effect was demonstrated by any of these probes.

## Independence and scope

The historical AMEND01/SEC01 verdict and remedies in early manifest lines 163–175 were seen before the screening correction. Root’s exact approved Plan extensions suffix was used on resumption. Historical predecessor interfaces and prototype/design records were used for requirements only. No prior REPAIR01D implementation findings, controls, or author rationale were opened before this freeze. This is a qualified affected recheck. The evidence does not establish the cause of an earlier hosted CDP failure.

Frozen 2026-11-20T03:06:04Z at HEAD 6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58, base 9dd7f7d33e28ebf1006d77b8dbbf93d6c6ca3a0e.

| Reviewed file | SHA-256 |
|---|---|
| frontend/src/client.ts | db63cd756e4217c5ec008b65b92e2542c1f2929b5c4ed0572e78f4c0896ed553 |
| frontend/src/index.tsx | b48faf89fd3b81daac1211bc4b835bc28901a9eb623e6d6e3298933d9b6f9008 |
| frontend/tests/client.test.ts | ea37e9c8d8c8f0305d49372309feddc74832348104de1369481db0d401850877 |
| frontend/tests/shell.spec.ts | 365fbbaa38233bc10ad90cd40cbb799662041e842a0008b5c2fb9fc3ee7dd16d |
| tests/engine/admin/admin01a1/browser_fixture.py | cc0e3c79110e25e467912ae2a0457878fd53653f7ba0b3ce22bfe12772e7bb0e |
