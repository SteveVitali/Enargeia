## Verification status · 2026-11-25T20:32:16Z

**Ready for operator review (2026-11-26).** Exact-head CI passed on the code head: ci: pass #37@dc3fa14 (check 45723553325). The final records commit carries its own CI run. Claude Code took over as coordinator on 2026-11-25 (B54–B56). The original AC1–5 pre-fix and single-guard-removal comparisons now exist: [REPAIR01D-ac1-5-proof](../reports/REPAIR01D-ac1-5-proof/README.md) (receipts.json, harness.py, specs.py; ADR-066). Two fresh independent reviews accepted AC1–AC5 with the qualifications below and reproduced every receipt they sampled.

Qualifications, retained rather than relabeled as passes:
- AC1: the principal-ID checks in `_pending_owner` and `_redeemable` each cover the other, so neither can be caught by removing it alone. Removing both fails, and the public `_wire_challenge` layer has its own single-removal proof.
- AC3: building the action and replay records is infallible and yields identical values in either order, so their ordering cannot be observed. The replacement, metadata and binding order is proven.
- Exception-class failures (an escaped raw exception where a typed refusal is required) count where they are the deliverable's own defect: R6-03 untyped 500 and R6-06 missing-field dereference. `callable(available)` and the `_checked_scope` expiry guard are exception-only. The private `reader._current` test is disclosed.
- Several new checks already refused on the predecessor (typed policy nodes, `scope != prepared`, control witness). For these only the single-removal and intact halves apply.

Hosted CI on the pause head 5f5ab3b5 failed one Chromium case (F-038). Cause: the selection raced a 2 s cadence read that a visibility refresh cancelled. It is repaired in tests (ADR-065). The adjacent password-reset race (F-039) exposed a client gap. A superseded read's authority-loss 401 was discarded, so after the server rotated CSRF the replacement got 403 `csrf_rejected` and showed "Reload this page…". `WorkbenchClient` now closes the session on that 401 (client.ts, 6 lines; mutations prove the branch, session guard and status guard). A narrower pre-header abort window is deferred to ADMIN01B as D-REPAIR01D-F039. Independent review and recheck of all frontend changes: no major findings.

Hosted-only browser failures (F-041) were reproduced in a 4-CPU Linux container: Chromium reports some fully read fetches as cancelled. The capture helper now accepts that case only for complete JSON (ADR-068). Its latent hardening is deferred as D-REPAIR01D-2. A caller sweep (ADR-067) removes outgoing-document cadence reads from observed reloads.

## Account transitions and registration reads

FUND03 checks pending ownership under the lock before activation and after password preparation. Fresh redemption and retained mailbox evidence use the original purpose-bound validity interval. Restricted password changes prepare the replacement session, its generation bindings and metadata before changing account state. Public and restricted entry points retain their own error and replay contracts.

The registration reader classifies incomplete authority before returning metadata and rechecks both grants, visibility and included operations at release. WorkbenchClient owns refusal bodies through cancellation or settlement. The shell disposes of stalled transport when it leaves the page.

| Criterion | Corrected-tree evidence |
|---|---|
| AC1 / R6-01 | Missing or inconsistent pending ownership refused through both entry forms. A post-hash change leaves activation unapplied. |
| AC2 / R6-02 | Verification, email-change and reset interval tests cover clock shape, duration, exact edges and historical use after expiry. |
| AC3 / R6-05 | Session preparation and metadata failure preserve account state. Retry produces one replacement, preserves the API key and supports safe replay. |
| AC4 / R6-06 | Missing proof members, invalid generation and missing acknowledgement identity produce safe refusals. Restricted change-email and legitimate optional fields remain usable. |
| AC5 / R6-03 | Twelve grant members exercised separately at preparation, buffered release and first/later chunks on both grant operands. Mixed evidence preserves the 401/403/404/503 distinctions. |
| AC6 / R6-04 | Unit checks observe actual body cancellation. The mounted pagehide test observes the peer close before fixture teardown while a real 503 response is stalled. |
| AC7 | After genuine account setup, sign-in and permitted registration, ordinary reset retires the prior session’s view. New sign-in yields identical current mounted/direct registration. Independent dispositions remain pending. |

The baseline passed 2,047 Python tests, 34 Node tests and four Chromium tests. The corrected suite passed 2,245 Python tests, 35 Node tests and four Chromium tests. The 334 PG tests ran against the pinned PostgreSQL 18/PostGIS image. Clean detached lint and separate real default container/volume teardown passed. Local keyboard, axe, 320 CSS px reflow, doubled text, 44 px targets and the 153,600-byte compressed budget were exercised. All 21 account, 23 envelope and 44 documentary projection controls rejected their intended substitution. F032 child programs and F034’s original five-second assertion were conserved. Higher-layer service, source and human evidence remains owed under its original owners.

The source contract is [115d](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/tickets/115d_REPAIR01D__atomic-account-transitions-and-current-registration-reads.md). The [run ledger](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/build/runs/REPAIR01D.md) records the original 115/115a contributions, failures, gap dispositions and ongoing debts. [ADR-041](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/adr/ADR-041-account-proof-and-registration-read-lifetime.md) records the decisions and the extension to the existing browser journey.

Requirement contributions are REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004 and REQ-P2-ADMIN-0021. A2 retains REQ-UX-0500, REQ-UX-0501 and REQ-P2-ADMIN-0020. FUND03 retains REQ-SEC-0001 and REQ-SEC-0002.

<!-- build-ticket: REPAIR01D -->

## Registration fetch lifetime repair · 2026-11-19T22:31:11Z

At `ea131ff3`, hosted run 44623213748 returned 200 for both registration requests, then Chromium could not retrieve the mounted body. A normal registration returned the expected JSON but aborted its own fetch signal. The client now keeps the controller for the read that establishes or changes the epoch and aborts obsolete reads. ADR-042 records the behavior and the added observations in the existing epoch-transition regression.

The regression failed at the winning-signal assertion before the fix and passed afterward. It also observed the pending capability request being aborted before its late completion. The original same-browser journey passed 5/5 times at the base and 10/10 times after the fix with Playwright retries disabled. All checks at `shell.spec.ts:505`, including deep equality of the two response bodies after renewed sign-in, remain intact. A causal link between the old signal defect and the hosted CDP failure is plausible but unproven.

On a separate exact copy, removing only the successful-read exemption made the same signal assertion fail. The intact copy passed. Fresh baseline and repaired full suites each passed 2,245 Python tests (334 PostgreSQL), 35 Node tests and 4 Chromium tests, with zero skips. Clean detached lint and both separate default-volume teardown checks passed. The earlier documentary checks cover the verified equal source, tool and oracle inputs only. F037, D-REPAIR01D-1 and the independent quality gates remain open. The coordinator retains the CODEORG01 hold.

## Replacement reads and mounted parity · 2026-11-19T23:04:42Z

A stream cleanup that reset the client and immediately requested a new registration could lose that request to the older cache clear. The client now retires only the outgoing query objects and publishes results only for the generation that owns them. Two normal-read regressions cover cleanup and transport-startup reentry. The independent Node and Chromium probes both returned the complete replacement with a live signal and a 200 observation.

Hosted run 44630154263 failed while Chromium was retrieving the mounted body. The same-browser journey now captures the real first fetch response in the renewed document and compares the entire decoded JSON with the direct GET for the same session, scope and version. Both 200 checks and the rendered success assertion remain. Changing one nested expectation failed the comparison. A separate controlled navigation demonstrated loss of the old DevTools body handle after whole-body parity had succeeded. The hosted log does not identify its precise eviction trigger. See ADR-043 and the repair evidence in the run ledger.

Clean detached lint, 37 Node tests, four Chromium tests and ten additional zero-retry lifecycle journeys passed locally. The 2,245 Python tests including 334 PG selections, real default volume teardown and original documentary source comparisons are predecessor evidence carried after input equality. F037 and D-REPAIR01D-1 stay open. Fresh recheck, full-ticket reviews, audits and final integration remain pending. CODEORG01 remains held.

## Preserve current-control failure on refresh · 2026-11-19T23:45:22Z

The same authenticated session returned 503 from the server while a second visibility event caused the workbench to prompt for sign-in. The shared client now preserves the one terminal response through refresh and sibling retirement. The poll reports its HTTP status, typed Problem and Retry-After. Explicit disposal releases the peer, real identity loss still prompts sign-in, and a reentrant callback can start and publish a valid replacement read. ADR-044 records the decision.

On the exact predecessor, the Node and mounted Chromium regressions both failed. The final original Node probe preserved the 503 Problem and 19-second delay. Both real Chromium interleavings showed OPS01 with one mounted request and a same-session direct 503. The separate pagehide case observed peer closure. The complete renewed 200/200 JSON comparison remains intact. Clean detached lint, 42 Node tests and four Chromium tests passed. Nine isolated frontend controls failed their intended comparisons and the intact copy passed. The run ledger identifies the exact source and proof inputs for the inherited 2,245 Python tests, 334 PG selections, default teardown, F032/F034 and documentary comparisons.

This remains a draft under F037 and D-REPAIR01D-1. The B51-withheld demonstrations remain UNVERIFIED. Fresh affected recheck, full-ticket review, whole-repair and blind whole-A1 audits, F036 and integration remain pending. CODEORG01 stays held.

## Shared registration delivery · 2026-11-20T00:32:34Z

A synchronous replacement by one subscriber now supersedes queued results from the previous read. Client-backed polling checks ownership before projection and presentation, and checks again after the callback before stopping or scheduling. Direct and polling consumers receive independent nested Problem data from one decoded HTTP response. The Chromium retry assertion now starts at the request that produced the genuine mounted 503. ADR-045 records the client contract and measurement.

Clean detached lint, 46 Node tests, all 11 independent frontend probe cases and four real Chromium journeys passed locally. Five isolated client decision removals and the mounted interval removal failed their intended comparisons. A passive preceding 200 yielded a measured count of one, with the rendered OPS01 state, direct 503 and open peer. Explicit disposal closed the loopback peer. Complete mounted/direct 200 JSON equality, keyboard, axe, reflow and enlarged text passed.

The run ledger records the input equality for the earlier 2,245 Python tests including 334 PG selections, default anonymous-volume teardown, F032/F034 and 21/23/44 documentary substitutions. F037 and D-REPAIR01D-1 remain open. The refused authentication demonstrations remain **UNVERIFIED**. The coordinator retains the fresh affected recheck, independent full-ticket review, both audits, F036 and final integration. CODEORG01 stays held.

## Poll ownership and refusal timing · 2026-11-20T02:45:24Z

Addressed both major and all three moderate findings from the fourth affected review. Function and wrapped projections now retain their originating reads. Coalesced success data is immutable, and a callback cannot impose an obsolete terminal decision or shorten server backoff. ADR-046 explains the caller migration, including the explicit standalone producer form.

Clean detached lint, 59 Node tests, four mounted Chromium tests and all 16 observer cases passed on product snapshot `445975b3a28a5c9d212156c913417863ebbdb8b5`. Three standalone calls in the observer copy used the new declaration with their original functions and assertions. Chromium witnessed the second visibility event before server release. Both early release and an omitted event failed the new comparison. Complete renewed HTTP 200 JSON parity and real pagehide peer disposal passed.

The run ledger records the exact input comparisons for the carried local 2,245 Python/334 PG checks, default teardown, F032/F034 and 21/23/44 source controls. F037 and D-REPAIR01D-1 remain open, the withheld authentication receipts remain UNVERIFIED, and the draft awaits the fresh affected recheck and all broader quality gates. CODEORG01 stays held.


## Compound polling and shared visibility · 2026-11-20T03:44:39Z

A poll now delivers the server’s current typed refusal even after a successful contributing read. Subscribers handling the same visible transition share the current GET for each resource and keep their own retry deadlines. A consumer can annotate an ordinary transport error without changing a peer’s diagnostic. ADR-047 records the decision.

Clean detached lint, 66 Node tests, four Chromium journeys, the supplemental settled-refusal journey, all 30 predecessor observer probes and 192 synthetic combinations passed. The renewed mounted/direct registration bodies matched. Pagehide closed the pending loopback response. The run ledger identifies the earlier local Python/PG, default teardown and source proofs carried forward after input equality, and records the exact failure comparisons.

AC6/R6-04 gains fixture evidence. AC7 retains its engineered contribution and D-ADMIN01A1-1. F037 and D-REPAIR01D-1 remain open. The original B51 demonstrations are UNVERIFIED. The draft awaits the fresh affected recheck, full-ticket review, both broader audits, F036 and final integration. CODEORG01 remains held.

## Retry deadlines across peer reads · 2026-11-20T04:20:45Z

Registration and capability polls now retain a 19-second Retry-After across an unrelated read in the same session and epoch. The second physical GET occurred exactly at the deadline. A changed epoch or replacement session permitted immediate refresh. The mounted suite also witnessed the resumed epoch clearing the prior search and two visibility events producing zero registration GETs after a settled 503.

Local clean lint, 73 Node tests, four Chromium journeys, 30 earlier public-client cases and 192 scheduling combinations passed. The nine individual frontend control changes each failed at the intended comparison. The frozen R6 scripts retain three observable differences from their proposed guarantees. ADR-048 documents producer-owned projections, settled GET lifetime and the supported fetch rejection contract. Original source, Python/PG and default teardown proofs carry forward by exact input equality. [Scoped evidence and outstanding duties](../runs/REPAIR01D.md)

Full-ticket quality remains held under F037 and D-REPAIR01D-1. B51 authentication demonstrations remain UNVERIFIED. A fresh affected recheck, full-ticket review, whole-repair and blind whole-A1 audits, F036 disposition and final integration remain pending.

## Resource deadlines during compound reads and projection · 2026-11-20T05:02:31Z

The poll now waits for every repeated resource. In the 37-second capability and five-second registration case, both GETs repeated at 37 seconds and the observer received the original five-second 429 Problem. Visibility during a pending 31-second projection produced one fresh GET at its deadline. Direct reads keep their public behavior. [Decision](../../adr/ADR-049-resource-retry-deadlines.md)

Clean detached lint, all 84 Node tests, four Chromium cases, all six frozen R7 probes, 30 prior supported cases and 192 scheduling combinations passed. Twelve isolated timing controls failed their intended comparisons. The run record identifies the exact input comparisons for the carried Python/PG, default teardown and source evidence, plus the failed development attempts. [REPAIR01D evidence](../runs/REPAIR01D.md)

AC6/R6-04 gains fixture evidence. AC7 retains its engineered mounted contribution. F037 and D-REPAIR01D-1 stay open. B51 authentication demonstrations remain UNVERIFIED. The fresh affected recheck, independent full-ticket review, both broader audits, F036 disposition and final integration remain due before CODEORG01.

## Shared visibility reads · 2026-11-20T05:46:00Z

A deferred visibility refresh now replaces only the obsolete GET at its own URL. In native Chromium both cursor reads completed with 200 and the server kept the pending connection open. A first-bind subscriber received its peer’s actively projected result at 8,000 ms, seven seconds earlier, with the same two physical GETs. Later visibility events still cancel obsolete reads. [Decision](../../adr/ADR-050-resource-freshness-across-visibility-events.md)

Clean detached lint, 93 Node tests, four mounted Chromium journeys, eight R8 probes, 36 earlier supported probes and 192 scheduling combinations passed. Nine new regression cases preserve the entire prior test prefix. Eight isolated substitutions failed the intended timing, delivery, cancellation or diagnostic comparison. Unchanged local Python/PG, default teardown and source evidence was carried forward by exact input comparison. [Evidence and proof scope](../runs/REPAIR01D.md)

AC6/R6-04 gains fixture-level transport evidence. AC7 retains its engineered mounted contribution. F037 and D-REPAIR01D-1 remain open, with B51 authentication demonstrations UNVERIFIED. Draft PR 37 awaits the fresh affected recheck, independent full-ticket review, both broader audits, F036 disposition and final integration before CODEORG01.

## 2026-11-20T06:21:35Z — Equivalent capability queries

A visible refresh now supersedes an older projection of the same capability query in either parameter order. The transport keeps caller order. Changed cursors, limits and filters remain independent. A direct GET made early cannot shorten a poll’s Retry-After, and a peer can join a due result while another observer is projecting it. [ADR-051](../../adr/ADR-051-capability-query-identity.md)

Clean detached lint, 101 Node tests, four mounted Chromium journeys, 49 earlier/frozen cases, 192 delivery combinations and six focused removal controls verified the repair. Native Chromium observed page-3 then 409 for both equivalent orders and page-2 only for the different cursor. Mounted/direct parity and physical peer closure passed. Prior Python/PG, teardown and source evidence is carried by exact input comparison. The draft awaits root’s fresh affected recheck, independent reviews, audits and integration. F037, D-REPAIR01D-1 and the CODEORG01 hold remain. [Run evidence](../runs/REPAIR01D.md)

## Full independent review correction

All three findings at 405cfd63 are corrected in the existing owners. Registration returns the safe 503 Problem on dependency timeout or connection loss before headers, and ends its stream normally after headers. Signup returns the actionable 400 form error for an unrepresentable terms value. FUND03 rejects malformed expected generations while retaining ordinary integer conflicts, credential replacement and genuine replay. [ADR-052](../../adr/ADR-052-account-and-registration-error-contracts.md)

On the reviewed predecessor, 21 of the 24 new repository cases failed at the intended comparisons. Four isolated copies each removed a single new decision and restored the corresponding failures. All 24 cases pass on the corrected product, alongside 13 supplemental direct checks and all four frozen reviewer probes. The malformed-generation controls stayed on the stale conflict path and checked all account effect stores.

Clean detached lint passed. The full suite passed 2,269 Python tests, including 334 PostgreSQL cases, 101 Node tests and four Chromium tests. A separate real default fixture confirmed both its container and its newly created anonymous volume were gone. Both account-replacement journeys, F032/F034, the 1,434 three-era HTTP associations and the 21/23/44 source substitutions were verified. The first suite attempt and the corrected path configuration are recorded in the run ledger.

This is author verification on draft PR 37. B51's original authentication demonstrations remain UNVERIFIED. F036/F037, the fresh affected recheck, both whole-range audits and root integration remain open. [Run and gap evidence](../runs/REPAIR01D.md)

### R11 findings corrected on REPAIR01D

The reader now preserves FUND03's unreadable snapshot decision and expected transport failures as a safe 503 before headers and normal stream termination after headers. Signup validates the original closed ArtifactRef before checking its declaration. Restricted AccountAction validates the key and action before replay lookup or record construction. ADR-053 documents the one authorized change to an existing assertion. Unknown `grant_admin` must raise exactly 400 `invalid_request`, with equality across eleven account stores. Known unsupported actions still return refused records.

All 66 selected cases and all 49 frozen probes passed on corrected code. The final predecessor selection had 45 failures and 21 passing neighbors. Isolated classification controls failed at the intended status, stream end or stale/conflict/refusal comparison. Both genuine replacement flows passed. Clean detached lint and full tests passed with 2,334 Python (334 PostgreSQL), 101 Node and four Chromium. Separate default teardown verified live mount identity and subsequent container and volume absence. The 21/23/44 original source controls, three-era projection, F032 and F034 checks passed. Detailed evidence, attempt qualifications and AC/parent dispositions are in the REPAIR01D run ledger.

F036/F037, B51's original UNVERIFIED receipts, the fresh affected recheck, whole-repair and blind whole-A1 audits and root integration remain open. Draft PR 37 retains the parent quality hold.

## R12 correction of registration and signup errors

An expired session now receives the same 401 whether the identity snapshot reports an outage or raises a timeout or connection error. A live session with unknown authority receives 503. An unusable server privacy-terms declaration now produces 503 when a user posts valid input or submits the rendered form unchanged. The existing 400, 403 and 202 cases retain their distinct meanings. See ADR-054 and the final R12 section in the REPAIR01D run ledger.

All 69 new regression cases passed. On the predecessor, 21 failed and 48 passed. Five import-verified classification controls produced ten intended failed comparisons and six passes on unaffected neighbors. The preserved R12 probes passed 40/41. One stops before POST because it assumes that the form contains the server's malformed ID. The form now emits JSON null when the declaration is unusable. The maintained regression posts that form and verifies the private 503 and empty account and delivery stores.

Clean detached lint passed. Full tests passed 2,403 Python cases including 334 PostgreSQL, 101 Node and four Chromium. Both ordinary reset and restricted replacement reached a newly authorized registration after the stale session was refused. The separate default PostgreSQL teardown confirmed the new container and its anonymous volume were gone. The three-era comparison, 21/23/44 substitution checks and F032/F034 checks passed. All original maintained assertions, source pins and prior review bytes were conserved in this correction.

Draft PR 37 retains D-REPAIR01D-1, B51/F037 and the parent quality hold. The fresh independent recheck, whole-repair audit, blind whole-A1 audit, F036 disposition and final integration remain with the coordinator.

## Public acknowledgement and signup disclosure

FUND03 now rejects unrenderable retained public request IDs before verification or reset takes effect and when acknowledging an earlier result. The predecessor audit observed a data-predicate and template-rendering failure. An earlier account effect was inferred from source order. The normal generator emits ASCII.

Signup now displays the existing synthetic disclosure for any valid declaration of the same content, including a new ID or version. When the declared content is unavailable, the page explains why signup is disabled and the server refuses submission. All four submitted reference fields must still match. [ADR-055 and the decision table](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/adr/ADR-055-account-acknowledgement-and-signup-disclosure.md)

Clean detached lint and tests passed on the corrected product. **2,412 Python** including **334 PostgreSQL**, **101 Node**, and **4 Chromium**, with zero skips. Separate default teardown confirmed the new container and anonymous volume were gone. Five data-only predecessor and copied-decision comparisons failed at the intended assertions, with intact neighbors. The frozen ID probe needed two additional evaluator builtins on the corrected predicate. Both account-to-registration journeys, original 21/23/44 source controls, F032/F034 and historical pins passed. All prior maintained assertions were preserved. [Correction evidence and remaining acceptance duties](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/build/runs/REPAIR01D.md#changes-and-decisive-comparisons)

The second whole-repair audit has returned its two findings. The affected recheck, separate blind whole-A1 audit, F036/F037 disposition and root integration are pending. B51 keeps the original authentication demonstrations UNVERIFIED. PR 37 stays draft.


## 2026-11-20T12:47:45Z — Five browser and acknowledgement corrections

ADR-056 records the supported browser input, transport and public-result decisions. In Chromium the legitimate holder entered the complete 90-code-point credential, set it by ordinary recovery, signed in and completed step-up. A refused fallback now offers browser guidance and an actual missing grant gives the restricted message. After reset or logout in another tab the old shell clears its data and offers sign-in with its server-checked local return. Public verification and reset now check that the original request ID and prospective or retained generation survive the supported response representation.

Clean detached verification on product snapshot `14655ccc78868d372c45813979d16ab61e0173e1` passed lint, 2,419 Python tests including 334 PostgreSQL cases, 102 Node tests, six Chromium tests and separate live container/volume teardown. The original 21/23/44 controls, independent 25, planning 33, all three-era joins, F032/F034, source conservation and genuine restricted replacement integration ran. The mounted and data-only controls failed on the old behavior and on their isolated single-decision copies. The new tests preserve all 81 existing mounted assertions. See the dated run-ledger section for the per-AC gap table, bounds and failed diagnostic attempts.

The retained generation and ID observations concern internal data and rendering. External reachability, an incorrect account effect and downstream receipt impact remain unestablished. The inherited 320 px/doubled-text combined overflow stays separately qualified. B51/F037 still leaves the five original AC1–5 proof pairs UNVERIFIED and individual AC6 coverage partial. Both whole audits are performed. Draft pending fresh affected recheck, root's F036/F037 disposition and final integration.


## 2026-11-20T12:59:55Z — Definitive verification after author readback

The three original ASCII journeys and a separate Unicode holder journey ran in the definitive suite on `8255b00e17a3296ebb55db666db3c3d6ce38db81`. Clean lint, 2,419 Python tests with 334 PostgreSQL cases, 102 Node tests and seven Chromium tests passed. The upper measured mounted payload was 91,241 compressed bytes. The earlier wrapper-accounting failure and the successful full rerun are recorded in the run ledger. The original B51/F037 and independent review holds continue.

## 2026-11-20T14:18:18Z — Session recovery, registration status and native password entry

**Draft. Three of the four R15 findings have fixture-level corrections. Finding 2 remains partial.** A stale sibling can reload its original module and recover registration after the holder confirms their password. A genuinely lost session reaches sign-in through the existing safe destination. The shell distinguishes an inaccessible-or-absent registration from a failed fetch. Signup's masked field has a keyboard-operated Show/Hide control.

Enhanced forms refuse observable multiline insertions. The original native direct-assignment comparison still fails all twelve CR/LF/CRLF cases across four forms. Exact form POSTs still accept those passwords. An opaque fill or script-free edit can lose characters before the page sees them. Root retains the representation decision. The sibling-logout test changed its navigation locator as enumerated in ADR-057. All 103 preceding assertion expressions survive in order.

Clean detached `make lint`, `make test` and separate `make test-pg-teardown` passed on dff2834babdbc780af9e569fab266715c6c283f8. The full suite ran 2,425 Python tests including 334 PG, 102 Node and nine Chromium tests. The separately observed container and anonymous volume were removed. The detailed source, comparison, reuse and acceptance dispositions are in the latest run-ledger entry and ADR-057. The five original B51 proof pairs remain UNVERIFIED and individual AC6 proof remains partial. Fresh affected recheck, F036/F037 and final integration remain with root.


## 2026-11-20T18:29:26Z — R16 corrections on draft PR 37

The mounted workbench now refuses CR/LF-bearing replacements when the final event exposes the original text, returns the legitimate holder to the submitting tab’s module, and describes a verified permission denial, an unverified response, a dependency failure and a current empty registration according to the observed evidence. The fixed sign-in POST and seven account operation schemas retain their original CSRF, preauthentication, credential and permission checks.

On detached product snapshot `118a235a97e4b320cc9c3dcf2da4c480096f82df`, clean lint, 2,430 Python tests including 334 PostgreSQL cases, 102 Node tests and nine Chromium journeys passed. The default teardown separately observed its actual new container and anonymous volume, then confirmed the absence of both. The corrected browser passed 53 presentation comparisons. The predecessor failed 38 of them, and eleven single-decision copies failed their intended comparisons. The mounted suite separately exercised the real middleware origin refusal and successful empty HTTP 200. The original 21 account, 23 envelope, historical 44 and independent 25 controls passed at their specific comparison boundaries. The 33 planning controls and real account replacement-to-registration journey passed separately.

**Flagged assertion adjustment.** ADR-058 enumerates the single revised expected banner string for `current_authority_unknown`. It identifies OPS01 as the witness owner while preserving the genuine HTTP 503, retired data, single physical request, peer lifetime and recovery checks. [Decision](../../adr/ADR-058-signin-return-and-registration-presentation.md) · [Run and acceptance evidence](../runs/REPAIR01D.md)

The twelve opaque native-field equality failures remain open. Five original protected AC1–5 proof pairs remain UNVERIFIED under B51/F037. AC6 individual coverage remains partial. Both whole audits have been performed. The fresh affected recheck, F036/F037 disposition and final integration belong to root. D-REPAIR01D-1 and the parent readiness hold continue.

## 2026-11-20T19:13:57Z — R17 account error reflow

ADR-059 wraps the full generated request ID in all account error summaries. The mounted 401 and valid same-tab retry retain focus, linked help and the originating module. The neutral, failed and successful pages fit at 320 pixels with 16-pixel text and 800 pixels with 32-pixel text. The predecessor exceeded 320 at 355 pixels. Removing the one CSS declaration in an isolated build reproduced the failure at 363 pixels. The corrected build passed the retained 16-state accessibility probe and all existing browser assertions.

Tested product e24193ed323fa86c53e21168d7e2a1327b2f0eb6. Clean detached lint, 2,430 Python including 334 real PG, 102 Node and nine Chromium journeys passed. Separate default teardown verified the exact new container and volume absent. The ticket run ledger records the fresh source controls, qualified historical reuse, failed attempts and per-criterion dispositions. Prior CI attempt 1 failure and same-head attempt 2 pass remain attributed to 82107e0d.

Draft quality hold continues. AC1–5 original protected pairs remain UNVERIFIED, AC6 individual proof is PARTIAL and twelve opaque native password comparisons remain open. Root owns the fresh affected rendering recheck, F036/F037 and final integration. Both whole audits have been performed.

## 2026-11-20T21:04:56Z — Lossless credential entry on the existing draft

The four HTML account forms now offer a masked, script-optional escaped password entry mode. Ordinary autocomplete and signup Show remain available. The separate ASCII JSON string preserves CR, LF, CRLF, backslashes, quotes and supplementary characters. FUND02 decodes once under a 1,538-character bound. FUND03 remains the credential owner. No original assertion was changed. [ADR-060](../../adr/ADR-060-lossless-html-password-entry.md)

| Acceptance scope | Result |
|---|---|
| 115a D2 and related UX/SEC contribution | All twelve original values reached the four owner dispatches exactly through escaped entry. The native assignments still lose all twelve. Six Chromium holder journeys passed with and without JavaScript. |
| 115d AC7, fixture layer | Real ordinary and restricted replacement, stopped stale reads, renewed direct/mounted equality, served-asset and import provenance. |
| Full local verification | Detached `af78d65f5fa86cc71c6ec0061b776104a539d58f`: lint passed; 2461 Python including 334 PG, 102 Node, 15 pinned Chromium; real default teardown confirmed container and volume absent. |
| AC1–5, AC6, universal gate | B51’s five original pairs remain UNVERIFIED. Individual AC6 accounting and independent affected recheck/integration remain with root. PR 37 stays draft. |

Separate snapshot and control outcomes, before/removal qualifications, unchanged source sets, failed attempts and individual requirement/invariant/operating-rule rows are in the [run ledger](../runs/REPAIR01D.md). Receipt root `/private/tmp/enargeia-repair01d-r19-20261120T200528Z/diagnostics/author`. The local offline npm cache missed a tarball; verified private installed bytes supplied the run. No additional whole audit, done/index entry or successor admission.

## 2026-11-20T22:09:48Z — Browser response observation and physical read lifetime

Harness: codex-cli/gpt-6.2-astra/headless

ADR-061 records seven assertion adaptations. The tests capture the original finite response at headers, retain its bytes and continue the same browser request. They compare the original empty items, refusal codes, request identifiers and compressed HTML budget. Each of the HTTP 200 and 403 observer omissions failed at its intended caller in an isolated copy. The intact suite exercised the original recovery and same-session parity paths.

Against aaeb1491, new tests isolate disposal after a refused response reaches the query but before reader attachment, plus unread successful responses with unexpected status or media. Frozen and copied client modules also distinguish fetch-signal cancellation, a late response, an attached reader, unused media, subscriber close, subsequent physical disposal and reentrant replacement. On pinned Chromium the original frontend and a copy changing only Shell disposal back to close both left the peer open. The intact pagehide case and a separately instrumented real React unmount observed closure before releasing the stalled response or ending the fixture.

Final detached lint, 104 Node tests, all 15 mounted cases and four extra zero-retry runs of the two previously intermittent journeys passed. The served workbench bundle was `2e2a5360973e1236efae099be6e6dd78284ffcd3752f412d6ff03c5391f6b868`. Offline npm installation failed ENOTCACHED. A private copy matched 113 installed package records and 4,262 paths, with separate inodes. This verifies installed bytes only. The earlier 2,461 Python tests including 334 PG, separate default teardown and original source comparisons remain attributed to the verified R19 inputs and receipts.

AC6 has additional individual fixture evidence. Some later poll ownership, diagnostic and presentation decisions still lack complete before/copy attribution. The scoped matrix and receipt hashes are in the coordinator handback at `enargeia-repair01d-ac6-proof-20261120T201936Z`. The earlier hosted attempt 1 failure and attempt 2 cancellation at f1893806 both stand. The current correction needs its own hosted result and affected recheck. B51/F037, D-REPAIR01D-1 and the parent hold continue.

## 2026-11-20T22:59:52Z — Require the selected browser request to finish

The finite-response observer now waits for successful completion of the exact Playwright request before returning Chromium’s captured bytes. All seven original mounted comparisons retain their expected values. On loopback, the predecessor and a copy removing only the terminal comparison returned complete-looking JSON from a 403 GET and request-ID HTML from a 401 POST when each transfer ended 23 bytes short. The intact helper rejected both transfers and returned both complete neighbors. ADR-062 records the observation change.

Two AC6 presentation checks now isolate the decisions identified by R20. Removing only the typed authority selector changed that banner to the generic message while its dependency and untyped neighbors stayed correct. The historical Shell gave all three replies one OPS01 banner. Removing only the JSON object check threw on null while a supported 403 object kept its code. The historical client already handled null but lost the supported code. The intact client passed both cases.

Fresh isolated verification passed full lint, all 104 Node tests, all 17 Chromium cases (15 original and two finite-transfer regressions), and 596 intact Python account and registration tests. The stock mounted JS SHA-256 was 2e2a5360973e1236efae099be6e6dd78284ffcd3752f412d6ff03c5391f6b868. Physical closure checks ran outside the observer. Offline npm installation missed a tarball. The private installed copy matched the lock, 113 installed package records, file contents, modes and links, with separate inodes. Historical full PG, default teardown and source studies retain their prior attribution only. No fresh run of those checks is claimed.

The same-thread preflight limitation is recorded in reports/REPAIR01D-account-proof-preflight.md. AC1–5 historical pre-fix and protected-removal receipts remain UNVERIFIED. D-REPAIR01D-1, the parent quality hold and the block on successor stacking continue. Fresh affected review and exact-head CI are pending at this commit. Harness codex-cli/gpt-6.2-astra/high, server identity independently unverified.

## 2026-11-20T23:47:30Z — Select the finite body and completion from the same request

The finite browser helper keeps a terminal result for each Playwright Request. It checks the selected response against a unique delivered Chromium response and the paused body's network ID. Local reproduction at 9529f822 showed an earlier aborted GET incorrectly rejecting a later 200 with empty items. The hosted failure at that head did not record enough information to establish its cause. ADR-063 lists the exact comparison changes. All seven original callers have their original bytes.

Clean lint, 104 Node tests and 25 Chromium tests passed locally, including the untouched same-browser journey. Eight added ordering/cleanup cases passed intact and failed their targeted comparisons on the predecessor and on seven individually verified decision copies. The prior helper already refused genuinely ambiguous and incomplete transfers. The new failure assertions also require correct attribution. A second mounted run introduced an earlier aborted request before the original empty comparison and passed the complete account journey.

The earlier independent R21 review closed the two outstanding AC6 decision proofs. The AC1–5 historical pairs, fresh affected review and exact-head hosted result remain separate quality duties. This PR stays draft. Harness codex-cli/gpt-6.2-astra/high, server identity and effort independently unverified.


## Native reload and registration

On the same authenticated browser journey, the outgoing document finished a middleware 403 and the reloaded document received a malformed 200. The original check accepted that pairing. The corrected fetch selection made the original denial assertion report the incoming 200. Removing only the request-start condition in a copy restored the false pass. The genuine forwarded middleware 403 and original body and UI expectations passed. Detached lint, 104 Node tests and 25 Chromium tests passed locally. Fresh affected review and exact-head CI remain pending for this change. [ADR-064](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/adr/ADR-064-bind-registration-checks-to-the-reloaded-document.md) · [Browser receipts](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-repair01d/docs/build/reports/REPAIR01D-reload-selection/receipts.json).
