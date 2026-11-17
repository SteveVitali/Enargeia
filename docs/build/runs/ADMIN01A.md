# Run ledger — ADMIN01A Authenticated shell, capability registration and accessible common inspection

- **Spec:** `docs/tickets/115_ADMIN01A__authenticated-shell-capability-registration-and-accessible-common-inspection.md` (full file incl. the two appended root integration notes read in full) and its packet `docs/build/planning/v09/packets/ADMIN01A/` — `normative.json` (SHA-256 `b037b965…`, decoded in full: all 7 dictionary entries used, 0 unused; every root read), `prose.md` (92 lines, full), `requirements.json` (decoded, 11 rows), `requirements-owner.json` (decoded `$pack` factoring, 11 roots / 116 nodes). `provenance.json` noted as non-normative.
- **Base:** `stevenvitali/enargeia-v09-data00f1` @ `114227c` (PR #16 open; stacked PR base, not main). `ba373e5` resume commit sits on top.
- **Branch:** `stevenvitali/enargeia-v09-admin01a`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** devin-cli/swe-2-high (foreground subagent)
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T~19:0xZ (first clock read 2026-11-17T20:07:48Z)
- **Closed:** (open — stopped at preflight boundary, see `## Stop record`)
- **ci:** not read — no code pushed yet.

## Stop record (context contract)

**Measured peak context at stop: ~190k of 262k tokens (72%), consumed entirely by mandatory reads — no implementation, test, or review budget spent.** The ticket's context contract requires a fresh noncompacted run and says: *"Measure actual peak; if your context compacts or truncates, STOP: commit nothing unverified, record the event in the run ledger, report immediately."* Remaining budget (~72k) cannot cover implementation, test output, self-review, gap analysis, CI and closeout for this ticket. Continuing would force compaction mid-run, which the contract forbids. **No code was written, committed or pushed. No verification was run or claimed.** This stop is reported to the coordinator with a split recommendation (below) — it needs a bounded reviewed scoped extension/split decision before re-dispatch, exactly the remedy the contract and the coordinator's 2026-11-17T17:52:29Z root note pre-identified: *"On a 256k harness, preflight first and split at the seam ADMIN01A shell/identity | common component library if it does not fit."*

Calibration: DATA00F1 (a single Python library ticket) measured peak 232k in this same harness. ADMIN01A is strictly larger (Django mount + closed 478-route registry + first Node/TypeScript/React toolchain + component library + headless-browser suite). The profile's own estimate (92,318) under-counts actual consumption by ~2×, consistent with the landed-run calibration in DEVIN_HANDOFF.md.

## Deferrals read

Full `docs/tickets/DEFERRALS.md` read first (BM-DEFER-01). Rows examined for ADMIN01A unblock:

- **D-FUND03-2** — per operator decision **B22**, ADMIN01A closes the *session/route-binding leg* (row → PARTIAL): Django session bound to the in-process `IdentityAuthority`, `cycle_key`/`rotate_token` on login, re-authentication and logout, `resolve()` route-to-view binding checks. The durable-store leg stays in its own window (ADMIN02). **Not discharged — no code landed.**
- **D-FUND03-1** — ticket owes an *annotation* (mounted shell + browser probes leg); stays OPEN for the H101 runtime verifier. Not landed.
- **D-FUND03-3** — constraint: mount no compromise/MFA recovery, no privileged operator/deployer control. Not landed.
- **D-AMEND01-2** — per B22 the trigger is the first ticket that *writes* each amended table (ADMIN01B, OPS02, OPS03 or ADMIN02); ADMIN01A writes no shared rows, adds no grants. Nothing owed by this ticket.
- **D-FUND02-1** — stays OPEN (FUND05 owns the mounted ONT-REG leg; ADMIN01 owes only its mount side once FUND05 lands).
- **D-DATA00J0-2** — verified by DATA00F0; flip requires a boundary dated after 2026-11-17 (F-005); this run is dated 2026-11-17, so it cannot flip here regardless.
- New rows ADMIN01A owes per its AC4/inherited duties (when it lands): a kind-P HUMAN-H105 row (owner: engineering-user/accessibility observer (H105) with the build coordinator; trigger: HUMAN-H105 readout, then GATE-G103/PROOF04; withholds actual keyboard/AT/journey claims), and an OPS01/FUND06/OPS02→PROOF04 row for positive current-authority paths (MET-ENGINEERED legs).
- Rows opened by this stop: none (a stop is not a spec deferral).

## Requirements (extraction for resume)

Owned requirement IDs (stamp in the PR): `REQ-UX-0500`, `REQ-UX-0501`, `REQ-P2-EPI-0001`, `REQ-P2-EPI-0005`, `REQ-P2-ELE-0007`, `REQ-P2-ONT-0008`, `REQ-P2-ADMIN-0001`, `REQ-P2-ADMIN-0002`, `REQ-P2-ADMIN-0004`, `REQ-P2-ADMIN-0020`, `REQ-P2-ADMIN-0021`. All are `admin_now_customer_later`/proposed-unratified P2 duties; ADMIN01A contributes at engineered/fixture layer; HUMAN/GATE legs stay owed (record `met-engineered(D-id)`).

## Acceptance criteria

- ADMIN01A-AC1 (engineered): exact owned typed interface + sole-writer behavior; source/field/purpose/current-authority; version/head/effect/budget/failure invariants; usable task-specific UI; honest disabled states.
- ADMIN01A-AC2 (fixture-verified): complete selected positive/adverse semantic oracles through entrypoints; decisive-removal mutants fail.
- ADMIN01A-AC3 (staging-verified): mounted API/browser parity, keyboard, real transactions, adverse paths in the isolated environment; `met-engineered(D-id)` where a higher layer is gated.
- AC4: human/keyboard/assistive/admitted-source/readiness claims stay at named HUMAN/GATE legs — `met-engineered(D-id)`, never claimed.
- Universal phase-gate AC: verification green, removal-fails tests, requirement ids stamped, deferrals, ADRs, BUILD_INDEX + LEDGER, operating clauses.

## Decoded normative content (for the resuming worker)

`normative.json` `roots` decodes to an ordered list of 10 values: (1) `Wire_e201_ops_1`-style `Operation` status schema; (2) `Problem` error schema (`type: urn:enargeia:engine:error`, 14 closed codes, status 400–599); (3) `Ref` union (VersionedRef|UnversionedRef); (4) `ActionAvailability` schema (`state` enum available/disabled/blocked/unsupported, `precondition_operation_id` may only be `e201_precondition_read` or null); (5) `authorization_negative_cases` (3 cases: author-cannot-lock, evaluator-self-review, revoked-suspend); (6) `capability_discovery_examples` (ARCH-C19 `e201_result_read`, ARCH-C20 `e201_delivery_read`, both `state: available` examples); (7) `Progress` schema; (8) `VersionedRef`; (9) `UnversionedRef`; (10) the two full capability descriptors `ARCH-C01` and `E201-OPS` (with `operations` arrays carrying method/route/permission/effect_owner).

Pinned sources (committed-byte SHA-256s, verified by this worker 2026-11-17): `E201-contracts.json` `2ec338fc…`, `E201-capabilities.json` `e905a747…`, `E201-journeys.json` `e17fa9eb…` (all equal the packet's `source_sha256`; the `effective_sha256` values differ — pin committed bytes). `E201-capabilities.json`: 84 capability entries, 478 unique operation ids, 478 unique (method, route) pairs (284 GET, 194 POST), 6 module values (`catalog`, `meaning`, `knowledge`, `evaluation`, `operations`, `access`) + 14 module-`None` producer rows (ONT-*/EVAL-* `integrates` rows). `fixed_denominator_rule` + `pruned_operations` (9) are top-level and must be honored by the registry.

## Plan (recorded for the bounded split; not executed)

Recommended split at the coordinator's pre-identified seam:

- **ADMIN01A-1 (shell/identity):** `engine/admin/admin01a/` — packet loader (pin `normative.json` sha256, decode rule shared with the test decoder convention); capability registry over the pinned `E201-capabilities.json` (all 84 entries retained, `fixed_denominator_rule` honored, every operation `unavailable`/typed Problem, owner naming per the root corrections: ADMIN01B receipts/status/lookup/dispatch, FUND06/OPS02 jobs/budgets, FUND05 ontology, OPS03 retention/lineage); `problems.py` E201 `Problem` emitter (validated against the packet `Problem` schema); Django settings (`DJANGO_SECURITY_SETTINGS`, `settings_problems` empty, `DATABASES={}`, cache sessions), `RouteTable` (shell HTML_GETs `/workbench` + six module routes + `/verify`/`/recover`, preauthentication FORM_POSTs signup/verify/login/reauthenticate/logout/recovery-request/recovery-complete, SAFE_JSON `/v1/workbench/bootstrap` + capability reads, all 478 engine op routes mounted as operation_id=None dispatching to typed `dependency_unavailable`/503 Problems — never a placeholder `budget_root_id`), `BrowserSecurityMiddleware` mount, single-process in-process `IdentityAuthority` wiring (cycle_key/rotate_token on login/reauth/logout, `resolve()` route bindings, `Delivery` → fixture sink, real wall clock), `MailSink`, static-asset same-origin serving with path-traversal refusal.
- **ADMIN01A-2 (common component library):** first Node/TypeScript/React toolchain (pinned `.node-version`, `package-lock.json`, `npm ci --ignore-scripts` in `make setup`, `tsc --noEmit` + ESLint in `make lint`, unit tests + pinned headless-browser keyboard/axe/reflow suite in `make test` — D-row if it cannot run in CI, `actions/setup-node` pinned by SHA in ci.yml); the one same-origin fetch client (meta CSRF, `credentials:'same-origin'`, `redirect:'error'`, strict JSON, Retry-After-aware bounded polling 2s/10s/30s); TanStack Query v5 (persistence/background-refetch/auto-retry/optimistic disabled); the common typed components (resource header, evidence badge, permission-aware action menu, version diff, paged table, progress/ledger, command preview, durable receipt, conflict resolver, obligation panel, command palette, error summary, blocked/unavailable states, graph-plus-table) with the §7 accessibility contract (44px targets, visible focus, ARIA grid, error-focus, 200%/320px reflow, reduced motion, no color-only status, no drag/canvas-only actions); six module screens over the registry with honest unavailable states; committed built assets (byte-reproducible build verified in CI) — record the choice in the ADR.

## Gap table

No gap rows — no implementation reached.

## Evidence log

- Reads completed: skills (implement-spec, self-review, build-memory), AGENTS.md, DEVIN_HANDOFF, worker-context, DEFERRALS (full), 00_MANIFEST (full), LEDGER (head through PHASE LOG tail + B1–B22), ticket (full incl. root notes), all four packet files (normative decoded in full; all dictionary ids used), context-profiles/ADMIN01A.json.
- Code reads: `engine/foundation/fund03` (browser.py full, identity.py full, catalog.py full, authorization.py full, context.py full, __init__), fund03 test conftest, pyproject/Makefile/ci.yml, data00f0/j0 interface surfaces, fund04 __init__, E201-contracts/capabilities/journeys structure and hashes (above).
- Environment: node v26.13.0, npm 11.20.0, registry reachable (HTTP 200), playwright chromium builds cached locally (chromium-1234/1243/1248).
- Verification run: none — nothing to verify; no green claim made.

## Evidence report

Stopped at the preflight boundary per the context contract; see `## Stop record`. No AC advanced; all ACs remain owed to the (split) successor run. No deferrals opened or closed. No deviations or canonical defects found. No CI read (nothing pushed).
