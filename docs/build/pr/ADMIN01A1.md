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
