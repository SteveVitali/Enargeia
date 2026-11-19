## Summary

ADMIN01A1 mounts the first isolated Django/React engineering workbench. A verified mailbox holder can establish a password through a separate reset and explicitly sign in. The workbench registers the complete E201 design and displays only currently permitted registration metadata. FUND05 retains the operational capability GET. No domain mutation or writer grant is added.

Spec: `docs/tickets/115a_ADMIN01A1__authenticated-shell-and-capability-registration.md`. Product lineage: DATA00F1 `97cb4401`, then the coordinator's approved planning/runtime prefix through `7a935643`. This PR targets main after the operator merged #20–22. ADMIN01A2 is the successor.

## What changed

- One single-process FUND03 identity authority, one fixture Delivery sink, exact original account/form bindings, signed recovery intents, token-only mailbox verification, separate holder password setup and session/CSRF rotation and revocation. The restricted password-at-redemption API remains available to its existing callers.
- A version-bound catalog preserves 84 capabilities (79 producer rows and five cross-cutters), 70 resources, 772 ordered memberships, all 478 sole operation owners and 28 inherited duties. Original/O207/O208 associations retain complete HTTP envelopes, protocol conditions, aliases and both binary reads.
- The scoped reader checks current identity, exact operation, subject, tenant/realm/purpose, policy, lifetime and disclosure evidence. It rechecks before each large response chunk. Production defaults give a typed 503 without protected bytes, counts, receipts or budget roots.
- One React tree, no-JavaScript fallback, six module links, keyboard palette, scoped search, current-control banner, activity and inspection mounts. One same-origin client consumes the E201 seven-definition bootstrap with strict JSON, bounded reads, scoped polling and stale-response invalidation.
- Exact Node/npm, React, TanStack Query, TypeScript, ESLint, esbuild, Playwright and axe pins; generated wire types; locked install, offline checks, same-origin assets and updated engineering/consumer instructions. B35 changes the actual session teardown to remove the owned anonymous volume.

Decisions and primary toolchain evidence: `docs/adr/ADR-035-admin01a1-isolated-account-and-registration-boundary.md` and `docs/adr/ADR-036-admin01a1-workbench-toolchain-and-pg-teardown.md`.

## Requirements

Owned: REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021. A1 contributes to A2-owned REQ-UX-0500, REQ-UX-0501 and REQ-P2-ADMIN-0020. The full row-by-row original-layer mapping and outstanding producer/human obligations are in `docs/build/runs/ADMIN01A1.md`.

## Acceptance evidence

| AC | Required → achieved | Evidence |
|---|---|---|
| 1 | Engineered → fixture-verified | Normal mounted Django entry, source-bound registration, sole React/read client, actual served assets, fixed routes and B35 teardown. |
| 2 | Fixture-verified → fixture-verified | Three-stage complete source equivalence, fixed-ID substitutions, signed/revoked/expired/raced account cases, three original authorization negatives through the mounted reader and real anonymous-mount absence. |
| 3 | Staging-verified → met-engineered(D-ADMIN01A1-1) | Same fixture actor/scope/version through direct HTTP and browser, real default 503 and loss of injected access. Actual storage/current-control/job/original-budget/effect/receipt parity stays with OPS01/FUND06/OPS02, A2/B and PROOF04. |
| 4 | Engineered routing → met; human and representative runtime pending | Actual headless keyboard/axe/reflow and compressed shell measurement. D-ADMIN01A1-2 schedules the engineering-user/accessibility observer at H105, followed by G103/PROOF04. |
| 5 | Engineering and hosted verification | Clean detached lint with its own locked venv, full PG and frontend suites, reached-site mutations and tree/history checks. The worker closes after the code-head CI boundary. Coordinator independent review, repair, primitive audit and recheck follow under F-027. |

## Verification

**Final local verification.** The frozen, intentionally staged 41 product/test/config files matched SHA-256 manifest `ddefeae6e93c4819e4f785c9cbb6c272ae06830d14c575c678e694d8142dc90f`. After the final edit, make test exited 0: 1,824 Python tests with PostgreSQL in 215.23 s, no skips; 13 Node tests, no skips; three actual Chromium journeys in 14.3 s. The owned pinned PG18/PostGIS container 6177e57fb397 used linux/amd64, a random loopback port and 8 GiB tmpfs at /var/lib/postgresql, with no persistent mount. The runner removed that exact container. B41 free space immediately before launch was 19,178,040 KiB. Clean detached make lint exited 0 (177 formatted files, strict mypy 81 sources, generated-wire comparison, tsc and ESLint); separate locked venv and offline npm install. The clean worktree was removed and the original editable import resolved to /Users/stevenvitali/Enargeia/engine/__init__.py.

The final three fresh Chromium loads measured raw HTML/JS/CSS 1,381 / 276,339 / 2,667 bytes. Combined gzip sizes were 87,019, 87,020 and 87,022 bytes against the 153,600-byte fixture target. The varying masked CSRF bootstrap affects HTML compression. The browser blocked external origins, observed no outside request, exercised 320 CSS-pixel reflow and 2× CDP page scale, and reported zero violations in the selected automated axe rules. No representative hardware/network timing, accessibility conformance or actual human/AT result is claimed.

An independent local HTTP walkthrough exercised the real process-local app and inspected both HTTP and restricted state. Anonymous deep link → 302. Signup → accepted/one fixture delivery. Token verification → active/one tenant/one owner membership/zero sessions/no password verifier. Separate reset → active; explicit signin → rotated session. Served assets matched the local build byte-for-byte (JS SHA-256 3107a9c2e8e2c54933152d877c1a7184d2c0da29d8943b5f7861d90255a86ae8, CSS d2a8a07531372e2f9ca56bf98c64a940500f85eb212eed3e5d99f8560021e9a8). Default registration → 503 current_authority_unknown, no receipt/budget root. Logout → session_ended and the protected deep link returned to signin.

The original baseline passed all 1,727 Python tests. A fresh baseline-only comparison failed 27 new tests as expected. Selected copied-code probes killed 61/61 Python and 26/26 frontend mutants, plus the independent B35 command mutation. All 122 fixed-ID substitutions of actual emitted catalog accessors were rejected by the independent source comparison. The run ledger records site, reached guard, import identity and failing test.

The real B35 probe recorded both the fixture-created container and its actual anonymous mount before session teardown and received exact Docker absence diagnostics afterward. Full PG verification used the pinned linux/amd64 PG18/PostGIS image with an owned 8 GiB tmpfs at /var/lib/postgresql, through the supported external DSN. Only owned resources were removed.

The local walkthrough observed one tenant, one owner membership and zero sessions after token-only verification. Explicit password setup and signin rotated the session. The default read returned 503 with no payload, count, receipt or invented root. Logout returned the deep link to signin. Pinned Chromium exercised the same-browser case, a holder changing browsers and a distinct initiator/holder. Automated keyboard, no-JS six-module navigation, axe, 320 CSS pixels and 2× CDP page scale are fixture evidence.

D-FUND03-2 is PARTIAL for the mounted session/route leg. Durable identity remains ADMIN02's. D-FUND03-1 stays OPEN. Actual staged, human, source, public and commercial proofs remain at their existing gates. No original fixture, oracle, source contract, handler owner or existing test assertion changed. The tree validator retains 11 documented warnings from superseded parent 115.

Harness: codex-cli/gpt-6.2-astra/headless, high requested/configured. The coordinator observed an effective context of 828,400; actual server effort and billed usage were not independently measured.

## Hosted boundary

2026-11-18T19:35:48Z — ci: pass #23@dfde1bf (check 44381074030). The code-head SHA `dfde1bf9204d511370546fe69c547aff6f23e8da` matched the pushed branch; all open stack checks passed. The following close commit contains build records only. The worker checks its new pushed SHA separately before returning.

Hosted Linux evidence read at 2026-11-18T19:35:30Z: 1,824 Python passes with PostgreSQL in 231.50 s, 13 Node tests, three Chromium journeys in 19.0 s. Tree 0 violations/11 superseded-parent warnings; history 0 violations/0 warnings.

2026-11-18T21:31:31Z — Follow-up to merged #23. The following section is the body for this repair PR.

## ADMIN01A1 independent-review corrections

This follows merged PR #23. Round one found three major defects, an enlargement-test gap and a missing set of documentary guard bodies. This PR repairs those findings on the existing A1 branch. The coordinator's complete fresh recheck and separate original-first primitive audit are pending. ADMIN01A2 stays on hold.

| Finding | Correction | Verification |
|---|---|---|
| R1 · ordinary reset | FUND03 verifies active membership after hashing and before challenge consumption or credential changes, under the commit lock. It independently checks historical acknowledgement release. | Mounted revocation during hashing leaves the verifier, challenge, prior session, effect keys and principal/tenant generations intact. Eligible reset succeeds once, including across restricted/public concurrent calls. |
| R2 · metadata release | The reader retains every included operation and revalidates its deciding stored subject on the current scope at response construction and before each bounded chunk. | 21 mounted cases vary independent actor, stored kind, original operation permission and original subject scope while preserving grant and visible capability identities. |
| R3 · stale registration | The server-rendered shell binds the sole client to its exact catalog stage and version. Pages require a nonempty epoch. Reset, invalidation and epoch changes discard stale client/display state. Overlapping polls share the validated outcome. | Empty and populated responses, unrelated versions, epoch loss/change, late completion, repeated reads and mounted removal of rows/search/observation time. |
| R4 · enlargement | The offline browser suite measures actual 200% text enlargement, layout, hit testing and keyboard interaction. | The enlarged palette and dialog search remain reachable and unclipped. Tab, Enter and Escape preserve focus. The separate 320 CSS-pixel overflow test still runs. |
| G1 · prior study rules | Catalog.study_enforcement() returns the complete original or stage-amended E201 guard bodies. O207 and O208 retain SP-LOCK's amended input projection. | Independent raw-source equality for five bodies in each stage. Documentary copying grants no operation authority. |

The frozen final checkout passed make test with 1851 Python tests in 1602.76 seconds, including PostgreSQL 18.6, 20 Node tests and 3 mounted Chromium journeys in 52.3 seconds. No skips. The three mounted HTML/JS/CSS gzip totals were 87378, 87378, 87379 bytes against the 153,600-byte target. Clean detached make lint passed Ruff, formatting (177 files), strict mypy (81 modules), generated wire equality, TypeScript and ESLint. The loopback walkthrough measured text from 16 to 32 px and the focusable palette button from 44 to 66 px.

An earlier run found a DATA00F0 test capture race (1,849 passes, one failure). A retry was interrupted after 255 passes when the coordinator directed a capture-only repair. A single text reader now preserves both exact refusal lines under the original five-second post-readiness bound. The deterministic completed-writer test failed before the correction and on restoring the old capture in an isolated copy.

**Sensitivity and custody.** 30 distinct targeted mutants, including the coordinator-directed subprocess capture regression, failed the intended checks in an import-verified copy. Another 199 actual catalog accessor substitutions failed their source oracles, including 77 study-body substitutions. The real B35 default harness removed its own observed anonymous volume and container. The exact-command mutant failed independently of Docker automatic cleanup. The full suite used the pinned linux/amd64 PG18/PostGIS image on an owned 8 GiB tmpfs. Release pins, source/fixture digests, operation owners and existing no-preclaim coverage were preserved. ADR-037 records the two client test setup changes and the replaced pinch-scale assertion.

| 115a acceptance | Required and achieved layer | Evidence or remaining duty |
|---|---|---|
| AC1 · bootstrap and registration | Engineered, verified in fixtures | Fixed account routes, declared catalog identity, full documentary port, same-origin read client, B35 and locked build. |
| AC2 · ordinary and adverse evidence | Fixture-verified | Account/reader/browser/teardown, raw three-stage comparison of 84 capabilities, 70 resources, 772 memberships, 478 operations and 28 duties. D-FUND03-2 remains PARTIAL with durable identity at ADMIN02. |
| AC3 · composed parity | Staging required, MET-ENGINEERED(D-ADMIN01A1-1) | Direct and mounted injected reads. Actual control, storage, budget, effect, job and receipt proof remains with the named owners and PROOF04. |
| AC4 · evidence routing | Engineered routing, H105 actual-human leg open | Automated browser enlargement and focus. D-FUND03-1 and D-ADMIN01A1-2 retain the original runtime and human tasks. |
| AC5 · verification and close | Local engineering verification complete | Exact-head hosted CI is read at the PR boundary. The independent recheck and primitive audit follow worker close under F-027. |

Owned requirements are REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004 and REQ-P2-ADMIN-0021. Contributions are REQ-UX-0500, REQ-UX-0501 and REQ-P2-ADMIN-0020. The engineering/fixture evidence preserves the original source, human and deployment gates.

[Ticket 115a](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-admin01a-r2/docs/tickets/115a_ADMIN01A1__authenticated-shell-and-capability-registration.md) · [Repair evidence and per-file hashes](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-admin01a-r2/docs/build/runs/ADMIN01A1.md) · [ADR-037](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-admin01a-r2/docs/adr/ADR-037-admin01a1-review-corrections.md)

### Hosted code boundary

2026-11-18T21:39:55Z — PR [#24](https://github.com/SteveVitali/Enargeia/pull/24) targets main. Code SHA `88c3ea0bcfa1f4062acd10dbb4f9d15758b1cf50`. ci: pass #24@88c3ea0 (check 44402618654). [Hosted check](https://github.com/SteveVitali/Enargeia/actions/runs/44402618654/job/135149386938). The code, branch, provider-check and PR SHAs agree. This repair remains at the engineered/fixture layer. Root's full independent recheck and separate original-first primitive audit are pending. The record-only head is checked separately before worker handoff.

2026-11-18T23:21:38Z — Follow-up to merged PRs #23 and #24. The following section is the body for the round-two repair PR.

## ADMIN01A1 round-two repairs

This follow-up addresses the nine findings from the complete independent review of the authenticated workbench. The coordinator will run a fresh affected recheck and a separate blind audit across the whole A1 diff. ADMIN01A2 stays held.

| Finding | Change and proof |
|---|---|
| R2-01 | FUND03 checks current principal, verified mailbox and sole eligible owner under lock at issuance, redemption, replay and credential use. Removed-control tests stop before the forbidden verifier write, credential, delivery, consumption, revocation or receipt copy. Valid flows still work through the fixed forms. |
| R2-02 | Malformed epochs, actor identities, selected original-operation facts or grant bindings deny at the deciding predicate. Tests cover initial lookup, buffered release and both early and later chunks. Exact typed positive grants still return their permitted rows. |
| R2-03 | Registration and capability pages share an authority lifetime. A change in opaque epoch invalidates previous observations, pending reads and selected UI state. Tests exercise different cursors, both completion orders and both cross-surface directions. A listener closing the session also prevents publication of its pending response. |
| R2-04 | A visible generation starts a fresh authorized HTTP read after the known Retry-After deadline. Holding the earlier request in pinned Chromium requires a second physical request. Ordinary same-generation callers still coalesce. |
| R2-05 | A real permitted e201_semantic_operator_registries_post wraps in results and palette at 320 CSS pixels. Continuation links use the shared 44-pixel target. A measured continuation grew from 288×44 to 288×112 at 200% text. |
| R2-06 | Mount inspection and evidence writes run after the default fixture owns cleanup. Each fault injection removed exactly the owned container with its volumes. A real default session verified disappearance of its container and actual anonymous volume. |
| R2-07 | All seven fixed account adapters expose a safe request ID and code. The focused summary links to the selected form or present sign-in control. The local walkthrough followed the summary by keyboard. Middleware transport failures keep their own safe format. |
| R2-08 | ReadError exposes a typed Problem only for the operation's declared error media, valid schema and matching HTTP status. Wrong-media 401/403/503 still stop the client. |
| R2-09 | Both short-output DATA00F0 probes keep one reader and start their five-second deadline after readiness. Delayed-parent output, slow preparation and post-ready kill/reap were exercised. Both original child programs and exact result assertions match the baseline bytes. |

**Verification.** The final 19-file source/test hash manifest is 9428100d0aad75a7aadec8c18f64f542cb90f6a06c9598a7fdbe5e48f2b8f306. Full lint passed in a clean detached checkout with its own locked environment. A separate loopback Chromium walkthrough matched both served assets to the build, direct registration to the mounted view, and exercised account error focus, enlargement, reflow, revocation and logout. A restored copy passed source comparison across all 1,434 complete HTTP associations, 84 capabilities, 70 resources, 772 memberships and 28 duties in every stage. The 44 source substitutions and 248 additional accessor substitutions overlap. Each of 72 targeted removal/substitution runs reached the controlled site and failed the intended regression.

The existing browser fixture now adds a long permitted ID and explicitly selects its original arch_c01_4 for the earlier parity assertion. Keyboard Enter activates its continuation. DATA00F0's changed test setup only selects the shared capture helper. Original oracles, source and dependency pins, validators and domain handler owners retain their identities. ADR-038 records those decisions.

An initial offline image lookup failed before startup. An early full-suite attempt was deliberately interrupted after its code changed. The following intermediate run passed 1,938 Python tests, 25 Node tests and three browser journeys. Two further self-review cases changed the tested identity implementation, so the exact final suite is recorded separately below. Both intermediate services were removed.

| Acceptance | Achieved evidence and remaining duty |
|---|---|
| AC1, engineered | Fixed owner/session forms, server-side discovery checks, one client, six-module shell, locked toolchain and B35 at their normal entry points. |
| AC2, fixture-verified | Adverse and positive account/metadata/read/browser/cleanup cases. D-FUND03-1 stays OPEN. D-FUND03-2 stays PARTIAL for ADMIN02 durable identity. |
| AC3, staging required | MET-ENGINEERED(D-ADMIN01A1-1). Actual composed service/control/storage/job/budget/effect/receipt proof remains with OPS01/FUND06/OPS02 and PROOF04, with A2/B contributions. |
| AC4, engineered routing | D-ADMIN01A1-2 retains H105 actual engineering-user/AT observation, G103 and PROOF04. Actual source, runtime, quality and commercial gates remain at their original triggers. |
| AC5, engineering and hosted CI | Source, tests, self-review, gap analysis, isolated sensitivity, verification, records and exact-head CI. Fresh recheck and blind audit remain coordinator-owned. |

Owned requirements are REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004 and REQ-P2-ADMIN-0021. Contributions are REQ-UX-0500, REQ-UX-0501 and REQ-P2-ADMIN-0020.

[Ticket 115a](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-admin01a-r2/docs/tickets/115a_ADMIN01A1__authenticated-shell-and-capability-registration.md) · [Round-two run and evidence](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-admin01a-r2/docs/build/runs/ADMIN01A1.md) · [ADR-038](https://github.com/SteveVitali/Enargeia/blob/stevenvitali/enargeia-v09-admin01a-r2/docs/adr/ADR-038-admin01a1-current-owner-and-read-lifetime.md)

### Final local verification · 2026-11-18T23:29:13Z

Full make test exited 0 on the reviewed 19-file freeze 9428100d0aad75a7aadec8c18f64f542cb90f6a06c9598a7fdbe5e48f2b8f306. **1940 Python tests passed in 598.21 seconds, including all 334 collected PostgreSQL cases, 25 Node tests passed, and three pinned Chromium journeys passed in 54.2 seconds.** No skips. The original checkout used the supported external DSN to its owned linux/amd64 postgis/postgis:18-3.6@sha256:4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4 container with a random loopback port and 8 GiB tmpfs at /var/lib/postgresql. Launch free space was 33,953,771,520 bytes. Its only mount was the verified tmpfs. Exact owned container acafa1967801b62f31bb99c341d8ea02cdc4186beb8349336d62821a65ad2e91 was removed and its absence confirmed. Credential provided: yes. The three mounted HTML/JS/CSS raw sizes were [1565, 277648, 2690] bytes. Combined gzip totals were [87561, 87558, 87558] bytes. Final detached make lint passed, including strict mypy on 81 sources, generated-wire equality, TypeScript and ESLint. The real default B35 teardown separately confirmed its container and anonymous volume absent. All restored copy hashes matched, its owned worktree was removed, and the original editable import resolved to /Users/stevenvitali/Enargeia/engine/__init__.py.

### Round-two worker close · 2026-11-18T23:37:20Z

PR [#25](https://github.com/SteveVitali/Enargeia/pull/25) targets main. The repair code commit is 04fca6ffeb9063e0d106669478f5ff8bacbea591. ci: pass #25@04fca6f (check 44421328497). The code-head CI boundary was read at 2026-11-18T23:37:05Z. The PR, remote branch, committed source hashes and hosted check head agreed. [Hosted check](https://github.com/SteveVitali/Enargeia/actions/runs/44421328497/job/135214786693). Local build-memory tree validation preserved all 11 known parent-115 warnings and both c1b73fba..HEAD and 97cb4401..HEAD history checks reported zero violations and zero warnings. The next commit carries build records only. Its pushed head requires a separate CI read.

Closed: 2026-11-18T23:37:20Z
Harness: codex-cli/gpt-6.2-astra/headless
Runtime: gpt-6.2-astra and high effort configured/reported, effective window 828400. Server effort and billed usage remain independently unverified. The coordinator owns the fresh affected recheck and separate blind audit over the full A1 diff. ADMIN01A2 remains held.

## ADMIN01A1 round-three repair · 2026-11-19T01:07:54Z

The independent recheck of 2027ee24 found eight remaining defects. This follow-up repairs the existing 115a workbench ticket. Baseline Chromium failed the normal account journey at an unstyled 18px link and failed again on rerun.

| Finding | Change and evidence |
|---|---|
| R3-01 | FUND03 prepares generation increments and surviving credential bindings under the lock before ordinary reset consumes proof. Missing former-tenant and credential dependencies fail in pure preparation. A mounted refusal precedes consumption. A valid reset advanced the current and former tenants once, rebound a neighbor's session and preserved exact-key replay. |
| R3-02 | Fresh and historical account paths resolve the same indexed request ID, purpose and stored verifier. Pure lookup removals fail. Fixed-path tests cover verification/reset, public/restricted entry and fresh/historical proof, including a genuine acknowledgement after expiry. |
| R3-03 | Missing redemption principals return the declared safe 403. Malformed mailbox evidence suppresses delivery while the public request returns 202. The old owner and removed checks failed the new tests. |
| R3-04 | The authenticator and retained context both expire at the exact idle deadline. One second before, at, and one second after were checked. The old comparison reached the refresh sentinel. |
| R3-05 | Inaccessible subjects receive 404. A missing, malformed or oversized policy epoch on an otherwise bound scope receives 503, before lookup and again at release. Removing the guard reached the metadata and release sentinels. |
| R3-06 | Registration 404 closes the shared scope, notifies dependents once and stops the poll, including for untyped error bodies. An individual absent capability page preserves registration. The copy controls varied classification, notification, media and parsing. |
| R3-07 | Both surfaces use the effective 256-scalar epoch limit. The list reader enforces 1 MiB while consuming bytes. Supplementary characters, split UTF-8, missing/incorrect Content-Length, the exact boundary and the first excess byte were exercised. The local bootstrap retains its separate limit. |
| R3-08 | The account target check awaits the linked sheet before measuring rendered geometry. Deliberately delayed delivery passes. Restoring the old helper or removing the account target rule measured 18px against 44px. Removing identifier wrapping failed the 320px reflow assertion. Actual text growth, keyboard and axe coverage continue. |

**Testing choices.** The coordinator accepted pure owner validation/preparation removals, fixed-path no-effect sentinels and valid positives for R3-01/02. The author did not execute full defective redemption or receipt-release demonstrations for those findings. The baseline lacked equivalent isolated preparation/common proof functions. The separate original-first review preserves its own evidence. ADR-039 identifies the existing empty/malformed-epoch status assertions and browser readiness setup that changed. Their no-disclosure, 44px, long-ID and reflow oracles remain. Source, fixture, dependency and digest pins are unchanged.

**Requirements and acceptance.** REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004 and REQ-P2-ADMIN-0021. The REQ-UX-0500/-0501 and REQ-P2-ADMIN-0020 contributions retain their original owners and layers.

| Criterion | Achieved evidence and remaining duty |
|---|---|
| AC1 engineered | Single FUND03 and workbench owners, existing six-module shell, original/O207/O208 registration, generated E201 reader and B35 harness. |
| AC2 fixture-verified | Account and release controls, scoped client and pinned mounted browser. All 1,434 HTTP associations matched, retaining 84 capabilities, 70 resources, 772 memberships, 478 operations and 28 duties. All 44 source substitutions were detected. The real default B35 session confirmed both its owned container and anonymous volume absent. Removing --volumes failed the command-path control. |
| AC3 staging | Injected positives are met-engineered(D-ADMIN01A1-1). OPS01/FUND06/OPS02 and PROOF04 retain actual current control, storage, budget, job and receipt proof. |
| AC4 engineered routing | D-FUND03-1 keeps H101, D-FUND03-2 remains PARTIAL for ADMIN02, and D-ADMIN01A1-2 keeps the actual H105 observations. B22 grants remain with each first writer. |
| AC5 verification | Local and hosted results are recorded below. The coordinator still owns the fresh affected recheck and separate blind audit from 97cb4401 through final HEAD. ADMIN01A2 remains held. |

A separate local Chromium session drove signup, verification, ordinary reset, explicit sign-in and keyboard navigation. Default/injected/lost registration returned 503/200/503. HTTP and DOM agreed on arch_c01_4. The styled action measured 44×288 CSS pixels at a 320px viewport. The served JS and CSS matched the locally built assets.

See [ticket 115a](../../tickets/115a_ADMIN01A1__authenticated-shell-and-capability-registration.md), [ADR-039](../../adr/ADR-039-admin01a1-reset-atomicity-and-registration-refusal.md) and the [run ledger](../runs/ADMIN01A1.md).

### Final round-three local verification · 2026-11-19T01:24:38Z

Full make test exited 0 on the final nine-file freeze 53ab4403eb1c8561ce5a2497f9c94d89620064fe32787015f7cbb5bb319f64ed. 1977 Python tests passed in 1352.51 seconds, including all 334 PostgreSQL tests. All 29 Node tests and all 4 pinned Chromium tests passed with zero skips. The three full mounted journeys measured 87602, 87604, 87604 compressed HTML/JS/CSS bytes against 153,600. The separate delayed-stylesheet test measured the same original target oracle.

The isolated service used linux/amd64 postgis/postgis:18-3.6@sha256:4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4 with an 8 GiB tmpfs at /var/lib/postgresql, a random loopback port, no data volume and the supported ENARGEIA_TEST_PG_DSN. Credential provided: yes. The runner checked the 5 GB host floor throughout, removed its own container 83b7dc1e4e46e53a6b57abc53a8bf54155d0952ecd2718ace50029c66de5d4d2 and confirmed its absence. The separate default-harness container and its anonymous volume were also confirmed absent.

Final clean detached make lint passed Ruff and formatting (179 files), strict mypy (81 sources), generated wire equality, TypeScript and ESLint. The removed worktree had its own locked offline environment. B35 teardown, session/realm behavior, valid concurrent replacement and exact source checks are recorded above.

The earlier no-pull Docker attempt returned 125 before creating a container. The pinned image was then installed. The first full run on the earlier test freeze was intentionally interrupted (make process -15, wrapper 241) after a pure test gained the extra row-identity assertion. The runner confirmed its own container absent. Neither is counted green. The earlier 150-case Python and 29-case Node targeted passes, the exploratory delayed-CSS check and clean intermediate lint are separate from the final results.

### Round-three worker close · 2026-11-19T01:31:53Z

[PR #26](https://github.com/SteveVitali/Enargeia/pull/26) targets main with code commit e7e43d07c428ad219fa1acbb422be5413f36c127. The provider head and pushed branch matched the tested commit. The stack boundary read at 2026-11-19T01:31:36Z reported ci: pass #26@e7e43d0 (check 44436954520). The tree validator found zero violations and the 11 known superseded-parent 115 warnings. Both 7160dd7..e7e43d07 and 97cb4401..e7e43d07 passed with zero violations and zero warnings. PRs 23, 24 and 25 remain their original merged records.

This records-only closeout receives its own pushed-head CI check. The coordinator retains the review hold for the fresh affected recheck and separate blind audit across the entire 97cb4401..final range. Layer fixture-verified for A1, injected composed positives engineered only.

Closed: 2026-11-19T01:31:53Z
Harness: codex-cli/gpt-6.2-astra/headless
Runtime: same repair3 thread, high configured, effective window 828400, pre-close observed peak 453697 as of 2026-11-19T01:31:46Z. Revised complete-run estimate 662219 within the 700000 ceiling. Server-side effort and billed usage are independently unverified.

## ADMIN01A1 round-four repair · 2026-11-19T03:27:14Z

This follow-up repairs the six findings from the independent ADMIN01A1 recheck at 4fa511c3. The operator merged #29 with the CODEORG01 insertion and coordinator admission records. CODEORG01 remains next, behind the A1 review hold.

| Finding | Author disposition and decisive evidence |
|---|---|
| R4-01 | FUND03 prepares generations before the first shared write at all nine affected restricted transition paths. Evidence includes immediate key rotation, administrative suspension, accepted compromise recovery, email change and five advancing account actions. Both the original code and moving preparation back across the write boundary reached first-write sentinels in all nine cases. Nine real positive transitions committed with the intended generations and key states. Unsupported membership/MFA operations retain their original refusal. |
| R4-02 | The planner requires both stored credential counters to match the credential's own authoritative principal and tenant before awarding any new binding. Sixteen pure cases cover stale, future and incorrectly typed counters for the affected owner and a neighbor. All sixteen failed on the original planner. Four single-predicate removals failed. The normal reset preserved the legitimate API key and neighbor session, rejected all earlier contexts and acknowledged the original result after proof expiry. The inconsistent planning rows had no indexed secret and their plans were never applied. |
| R4-03 | The mailbox resolver checks the single-use method and the resolved verification or change-email proof. Binding includes the challenge ID, principal, mailbox, purpose, consumed state and time, proof kind/reference and verifier index. All eighteen pure malformed-evidence cases failed on the original resolver. Actual historical verification remains usable through legitimate reset and expiry. The fixed public and restricted entries retain generic initiation, separate holder password setup and safe acknowledgement. |
| R4-04 | Each required policy, lineage and retention flag must be explicitly true. Missing proof on a bound subject returns the declared 503 before lookup or buffered release. A stream stops before its next chunk. Wrong realm still returns 404. Twelve original cases failed and three wrong-realm controls passed. Removing each flag from the fixed predicate reached the protected lookup sentinel. The three original authorization cases each reached their declared guard on the fixed reader. Removing the corresponding operation, independent-actor or selected-original check made the test interrupt at the pre-serialization sentinel. |
| R4-05 | The shared client invalidates both surfaces and notifies subscribers on scope-losing headers before waiting for Problem bytes. Invalid registration retires observations and allows recovery. Explicit reset cancels pending diagnostics and prevents a response from entering a replacement session. Coalesced callers receive the original valid typed Problem and Retry-After while the refusal still belongs to them. A loopback server held its first body byte after 503 headers. The subscriber had already cleared the previous capability observation. After release the client delivered the typed error, then accepted a newly established scope. Individual page absence, visibility, polling and reentrant close/reset retain their separate tests. |
| R4-06 | The committed streamed-body matrix accepts 2,097,152 bootstrap bytes and cancels at 2,097,153, and retains the 1,048,576/1,048,577 list boundary. Both surfaces exercise split UTF-8 with absent and falsely small length headers. Changing the bootstrap limit to 3 MiB or 1 MiB or the list limit to 2 MiB failed on an import-verified copy. The baseline product already had the correct limits. |
| F-034 | Both prior review failures expired during lazy issue-path formatting. Validator bytes and the deep-case and time-limit ASTs matched 97cb4401, 2027ee24, 4fa511c3 and the starting HEAD. The unchanged isolated depth-128 case passed in 0.24 seconds of test call time on Python 3.13.18. Both full author runs passed the original five-second test. The cause of the earlier failures is undetermined. Root owns F-034 disposition. |

**Verification.** Final seven-file SHA-256 manifest `8caafc9ac6193c575dd34341b707d89a8bbeb0ac3d1ca7df30195ee9fdc1a773`. Full `make test` passed 2,047 Python cases in 304.85 seconds, including all 334 PG cases, 34 Node cases and four Chromium cases, zero skips. Every file matched the freeze before and after the run. Compressed mounted HTML/JS/CSS totals were 87,769, 87,772 and 87,767 bytes against the 153,600-byte target. Detached `make lint` passed Ruff and format checks on 181 files, strict mypy on 81 sources, generated-wire equality, TypeScript and ESLint. Original editable import and worktree restoration were verified.

The disposable full-suite service was linux/amd64 PostgreSQL 18.6/PostGIS 3.6.4 on the pinned image digest `4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4`. The supported DSN used a random loopback port and an 8 GiB tmpfs at `/var/lib/postgresql`, with max/min WAL 256/80 MB, WAL keep 0 and fsync off. Credentials provided: yes. The runner enforced the 5 GB floor and confirmed removal of its container. The default harness separately removed its own container and anonymous volume. A copied removal of only `--volumes` failed its exact command test while external-DSN isolation passed.

The final targeted copy matrix matched **44/44 expected outcomes**, five positive and 39 expected-negative runs including baselines. Three separate source-defined authorization cases passed fixed and failed their corresponding removal before serialization. All three complete catalog stages and 1,434 method/path/operation associations matched the independently replayed sources, including 84 capabilities, 70 resources, 772 memberships, 478 operations and 28 duties. The separate 44 product projection substitutions, 21 account source substitutions and 23 documentary envelope substitutions were detected. A separate mounted Chromium drive verified the served JS and CSS against the build, signup/verification, separate password setting, explicit sign-in, keyboard continuation and default/injected/lost registration at 503/200/503. The 320-pixel viewport and document agreed and the tested action measured 44 × 288 CSS pixels.

| Live criterion | Evidence layer and remaining duty |
|---|---|
| AC1 | Met at the engineered layer. D1 and D3 retain the single six-module shell and versioned catalog. D2 and D4 use the existing identity and transport owners. D5 and D6 retain the pinned frontend and B35 teardown. |
| AC2 | Met at the fixture layer. Committed account/reader/client tests, copied guard controls, mounted browser and real default teardown ran. The source fixture, expectation digests and five-second oracle retain their original bytes. |
| AC3 | Staging required. Injected browser/API positives are met-engineered(D-ADMIN01A1-1). OPS01/FUND06/OPS02 and PROOF04 own actual control, service, storage, budget, jobs and receipts. A2 and B retain their inspection and command contributions. |
| AC4 | Met for engineered routing. D-FUND03-2 remains PARTIAL for durable identity at ADMIN02. D-FUND03-1 and D-ADMIN01A1-2 retain H101/H105. Actual human/AT, source and commercial evidence is owed at its original gates. B22 routes grants to each actual first writer. |
| AC5 | Local engineering and fixture verification met. Pushed-head CI is recorded at each boundary. The coordinator owns the fresh affected recheck and separate blind audit of 97cb4401 through the final close. |

A1 owns REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004 and REQ-P2-ADMIN-0021. Contributions to REQ-UX-0500, REQ-UX-0501 and REQ-P2-ADMIN-0020 retain the original owners and required layers. ADR-040 records the decisions and two extended pre-existing client tests. All original server-side assertions remain intact. The new checks use isolated synthetic records, no-effect planning and first-write sentinels. The author did not exercise a defective credential revival or receipt disclosure.

### Round-four code-head verification · 2026-11-19T03:33:57Z

[PR #30](https://github.com/SteveVitali/Enargeia/pull/30) targets main. The operator merged #29 at the coordinator-only head 4c90026b before this follow-up. Code commit c48558857009d4339e5e374c25422996d45cf986 matched the pushed branch, provider PR and actual workflow head. The stack boundary read at 2026-11-19T03:33:27Z returned ci: pass #30@c485588 (check 44451669304). [Workflow 44451669304](https://github.com/SteveVitali/Enargeia/actions/runs/44451669304)

The final-freeze default teardown independently confirmed container 100f99e7ddb9300ddbfee99098a19e9fa90c2d61d790a4d784f93ffe8e2c3512 and anonymous volume 3476b5033ab74a4db24b2f244afe164cf9b08c5e243df3a47a990a619dcb7668 absent. On a separate frontend copy, all 29 original tests passed with only the original bootstrap raised to 3 MiB. The committed boundary test failed against those same modified client bytes. All three source-defined authorization controls reached the intended guard on the fixed reader and the pre-serialization sentinel on its corresponding removal.

The tree validator returned zero violations and the eleven known superseded-115 requirement warnings. Full history 4fa511c3..c4855885 and 784ead9f..c4855885 returned zero violations and zero warnings. The coordinator retains the REVIEW hold for its fresh affected recheck and separate blind 97cb4401..final primitive audit before CODEORG01. [Ticket 115a](https://github.com/SteveVitali/Enargeia/blob/c48558857009d4339e5e374c25422996d45cf986/docs/tickets/115a_ADMIN01A1__authenticated-shell-and-capability-registration.md) · [ADR-040](https://github.com/SteveVitali/Enargeia/blob/c48558857009d4339e5e374c25422996d45cf986/docs/adr/ADR-040-admin01a1-generation-preflight-and-registration-invalidation.md) · [Run ledger](https://github.com/SteveVitali/Enargeia/blob/c48558857009d4339e5e374c25422996d45cf986/docs/build/runs/ADMIN01A1.md)
