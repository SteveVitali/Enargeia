# Independent affected recheck of REPAIR01D

Base `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58` • head `7f826f47ce23c4b9a084702bfe2928aadf963846`. The UTC freeze and exact source, test and evidence hashes are in freeze.json.

**Verdict: return to the same draft PR for repair.** Two major findings affect scheduling or consumer isolation. Two narrower cases affect the generic transport and sharing interfaces. Tests used ordinary local GETs or controlled local fetch promises. No production impact is asserted.

### 1. Major — a peer read cancels an outstanding HTTP Retry-After

At frontend/src/client.ts:847 a refused registration invalidates the cached epoch. A successful capability GET at the same server epoch subsequently takes the epoch-establishment branch at :881–884. Both use :476, which advances a client-wide backoff counter. The visibility handler at :1006 consequently clears the registration poll's outstanding deadline. The underlying session, credentials, resource and server instruction have stayed the same.

In projection-probe.mjs, the registration poll receives a typed 429 with a 19-second wait. With a successful peer capability read, an ordinary visible event sends a second physical registration GET at clock 100, the same millisecond as the first. With that peer omitted the two GETs occur at 100 and 19100. lifecycle-probe.mjs independently checks the opposite direction: an unrelated registration transport failure erases a capability poll’s 429 deadline. Both directions fail at pinned head. The installed single Shell poll uses the tested registration interface. These interleavings additionally use another supported reader. A client used by multiple panels can repeat a rate-limited request early. Keep the relevant resource/session deadline through unrelated reads.

### 2. Major — one subscriber can change a peer’s projection and schedule

At frontend/src/client.ts:1155 and :1186, poll accepts a generic projected value and passes its original reference to observe. Reading the scheduling fields just before one callback protects only that invocation. Two ordinary subscribers can share the frozen page and the same memoized projection. The declared API permits a mutable Observation and arbitrary additional fields. The installed Shell creates a new wrapper on each projection, which avoids this case in that caller today.

In projection-probe.mjs the two subscribers share one physical GET. The first consumes a label and changes its delivered wait. With a fresh projection per invocation the second receives `["ready"]` and 19000 ms and only one GET has run at 2 seconds. With a WeakMap-memoized projection the second receives `[]` and 0 ms, then initiates a second GET at 2 seconds. Both projections satisfy the same public interface. Preserve independent consumer data and scheduling across supported projections, or define and enforce an ownership contract that makes this use unambiguous.

### 3. Minor — a terminal observer can cause a duplicate GET within one visibility dispatch

At frontend/src/client.ts:670–676 the settled batch result is reused only while it has an observer already bound to it. At :945–953 the first terminal consumer releases that count. A second, already running subscriber to the same document event can be awaiting other work before calling registration. In lifecycle-probe.mjs the delayed subscriber then sends another GET for the same path. There is no intervening refresh or session/epoch change. The expected initial-plus-visible count of two becomes three. Keeping the first observer nonterminal yields two. Both consumers received valid results in the probe. The extra read defeats sharing and may sample a different response for the same visible transition.

### 4. Minor — plain-object transport rejections are mutable across direct consumers

At frontend/src/client.ts:831–850 a transport failure is copied for direct readers, but only an Error instance gets the cause accessor and frozen outer object. The one native shared promise rejects every consumer with the same reason. When a typed fetch adapter rejects with a plain structured object, consuming an array in that reason changes the next direct reader's detail. In lifecycle-probe.mjs the second reader sees `[]` in place of `[1]`. The original adapter object remains intact, and the TypeError-with-cause neighbor passes. This concerns the supported injected transport interface. Native browser fetch's usual TypeError took the passing path.

### Mounted evidence and its limits

The original pending-GET visibility assertion at frontend/tests/shell.spec.ts:399–405 counts physical requests and checks a status already present before the refresh. That assertion alone cannot identify which response reached React. An independent additive check put a search term into the prior epoch and verified the resumed epoch cleared it. The actual browser passed. The terminal fixture case separately proves that display cleared while the 503 body was still pending, that the mounted status settled after pipe release, and that a synthetic pagehide during the actual change notification physically closed the second loopback peer before teardown. Two visible events after a completed 503 also produced zero registration GETs through a subsequent real loopback-fetch barrier. The fixture's socket check samples closure while pending. The false flag on its successful completion is not a general socket-liveness guarantee. No earlier hosted CDP failure cause was established.

### Evidence boundary

Full pinned Node and Chromium suites passed, as did the generated-wire check, strict TypeScript and ESLint. The independent matrix produced five failing assertions and seven passing neighbors across twelve cases. Two separate ordinary frontend base/removal controls failed their intended comparisons and passed at intact head. See coverage.md, pinned-probes.log, pinned-projection.log and the two control result files. B51 authentication demonstrations remain UNVERIFIED. F037, the full-ticket independent review, whole-repair primitive audit, separate blind whole-A1 audit, final integration and broader owner verification remain open.

Independent freeze 2026-11-20T04:00:21Z
