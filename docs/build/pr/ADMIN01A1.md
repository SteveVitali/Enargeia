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
