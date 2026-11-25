# ADR-067 — Quiesce outgoing documents across registration reloads

- **Date:** 2026-11-25
- **Status:** Proposed for affected recheck
- **Ticket:** REPAIR01D, AC6–7, finding F-038 (remaining callers); amends ADR-065, which is pushed and stays unchanged; parent 115/115a, ADR-063 and ADR-064
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Hosted CI run 45696250309 on head f2b9379a failed the same-browser journey in `checkRegistrationPresentation`, at the empty-registration reload after `hide_capabilities`: `request 1 failed net::ERR_ABORTED [fetch ordering: document 1; request 1 document 1; paused … status 200; response 1 status 200; … selected 1]`. A local probe repeated that step under the journey's context-wide route. It reproduced the same trace once in 30 rounds (0 in 180 later rounds). A page-side log showed that the reloaded document made a single registration fetch, with no abort and no visibility event. Request 1 therefore came from the outgoing document. Its cadence read started just before commit. Under context routing, Playwright reported that request after `framenavigated`, so ADR-064's commit count classified it as the new document's request. The outgoing document's `pagehide` then cancelled it. ADR-064 assumed that event order. Two other exposures remain. An outgoing read that finishes during the observation creates a second response with the same URL and status, which ADR-063 rejects as ambiguous. The reloaded document's own cadence read, 2 s after its bootstrap, can do the same before the uniqueness check runs.

## Callers that select a polled response by URL or status

| Site | Exposed? | Reason | Action |
| --- | --- | --- | --- |
| `checkRegistrationPresentation` empty step (shell.spec.ts, same-browser) | Yes | The outgoing document (after `holder.reload()`) polls 200 every 2 s. The reloaded document polls after its bootstrap. This is the hosted failure. | Fixed |
| Same, denied (Origin null) step | Yes | The outgoing empty document polls. Once the route is installed, its read gets the same 403. | Fixed |
| Same, seven routed cases | Yes (R only) | After the `200 {}` and invalid-bytes cases the client reports 502, which is not terminal, so polling continues. A misclassified outgoing read fails `status()` or has no response. | Fixed |
| `checkPreviousDocumentRefusal` (wake, `finished` 403 waiter, CDP reads) | Yes | A cadence 403 from the first reloaded document after the route install ends its poll before the wake. The deliberate refresh then never runs, and the `finished` waiter hangs. | Fixed |
| `withReloadedRegistration` no-referrer 403 (shell.spec.ts) | Yes (R only) | The outgoing document (after `holder.reload()`) polls 200. | Fixed |
| `refused` 503 `waitForResponse` with stalled refusal | Yes | A cadence read that reaches the server after `stall_refusal` takes the stall. The refresh then retires it before headers, and the replacement gets an unstalled 503. | Fixed |
| `withReloadedRegistration` measured shell reload (all journeys) | No | The outgoing document's last read was 503 `current_authority_unknown`, which is terminal, so its poll has stopped. The navigation capture selects a Document. | None |
| `withReloadedRegistration` restricted 403 | No | The outgoing document's last read was the denied 403, which is terminal. | None |
| `checked` `waitForResponse` after sign-in continuation | No | The outgoing page is /signin, which has no poll. The first response is the new document's bootstrap. Only the status is compared. | None |
| Expiry capture, cross-context reset, stale-token capture, held-transport clearing | Already fixed | Covered by ADR-065: quiesce, then reveal. | None |
| Pagehide-within-refusal, connection-lost and epoch-change steps | No selection | The assertions use UI or server state only. Each outcome is the same whichever read takes the routed reply. | None |
| `withResponseBody` sign-in submissions (sibling, escaped entry), stylesheet `waitForRequest`, response-body.spec.ts | No | These requests are not polled, or the page is a synthetic server page. | None |
| F-039 race tests | By design | The cadence read is the subject. Membership and order are asserted over all GETs. | None |

## Decision

`checkRegistrationPresentation` and `checkPreviousDocumentRefusal` now take the page's `trackRegistrationReads` tracker. For the duration of the check, an init script makes every document it loads report `hidden`. Each such document still sends its bootstrap GET, and its poll schedules the next read at least 30 s later. Before each observed reload and before each route installation, the check quiesces the outgoing document. The wake script in `checkPreviousDocumentRefusal` deletes that shadow before its deliberate refresh, so the outgoing document's single read during the navigation is still the intended 403. The no-referrer reload quiesces first. The stalled-refusal step quiesces before `stall_refusal`, and its first refresh becomes `reveal()`. The second visible refresh during the pending body is unchanged. `withReloadedRegistration` documents this precondition. Expected statuses, bodies, Problem codes, banners, `time`, panel and count assertions are byte-identical, and ADR-063's observer is unchanged.

## Evidence

Each check used a temporary, uncommitted injection into the same-browser journey that forces a poll read in the holder only while it reports visible.

| Forced trigger | Before | After |
| --- | --- | --- |
| Outgoing read finishes inside the empty-step observation | Fail: ambiguous provenance, two 200 | Pass 3/3; trigger suppressed (document hidden) |
| Same, denied step | Fail: ambiguous provenance, two 403 | Pass 3/3; trigger suppressed (document hidden) |
| Read immediately after the previous-document route install | Fail: `finished` waiter hangs | Pass 3/3; trigger suppressed (document hidden) |
| Read that reaches the server, takes the stall, and is retired before headers | Fail: "Checking current access…" | Pass 3/3; trigger suppressed (document hidden) |

Repeated `pagehide` triggers did not reproduce the misclassification (R) deterministically, so its evidence is the natural reproduction above. After the fix, no registration read can be in flight or due in the outgoing document, so no request remains to misclassify.

## Consequences

Reloaded documents within the presentation check render their bootstrap while reporting hidden. Rendering does not depend on visibility, and visible cadence supersession is covered by the client unit tests and the ADR-065 steps. If the client stops honouring `hidden`, the trigger fires again or the quiesce wait reports it.

## Revisit trigger

Recheck when the poll cadence or the `hidden` handling changes, when Playwright changes request-event ordering under routing, or when a new caller selects a registration response across a navigation.
