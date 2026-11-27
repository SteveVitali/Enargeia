# CODEORG13B — Frontend client unit tests by behaviour

- **Sequence:** 115q · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg13a
- **Branch:** stevenvitali/enargeia-v09-codeorg13b
- **PR base:** stevenvitali/enargeia-v09-codeorg13a while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG13A
- **Run:** `implement-spec spec=docs/tickets/115q_CODEORG13B__frontend-client-unit-tests-by-behaviour.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 465 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 180 KB (client.test.ts 134 KB, src public modules 15 KB, ADR-037/040/065 21 KB, slices 10 KB) ≈ 133k tokens at 3.5 bytes/token; edits ≈ 2,500 rewritten lines ≈ 30k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 233k tokens.

PR-Identity: CODEORG13B

## Goal

Split the 3,600-line `client.test.ts` by behaviour around shared client fakes, mirroring the `src/api` and `src/polling` modules.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- `frontend/tests/unit/client.test.ts` (moved by CODEORG13A), the public modules of `frontend/src/api` and `frontend/src/polling` (exports only), `frontend/src/wire.generated.ts` exports.
- Slice reports: app-tests APP-TESTS-01 (frontend)/-05/-11/-14/-15/-19/-21 and the client.test behaviour map. ADR-037, ADR-040 and ADR-065 cite client tests by description or position: read only those passages, to write their dated translation note in the run ledger.

## In scope — deliverables

1. `frontend/tests/unit/client-fakes.ts` first (fakes and flush helpers named by what they do), then `tests/unit/api/client.test.ts`, `tests/unit/api/registration.test.ts`, `tests/unit/polling/schedule.test.ts`, `tests/unit/polling/poll.test.ts` (and further files by behaviour as the map requires); `tests/unit/client.test.ts` is gone.
2. Wire literals in tests imported from `wire.generated.ts` or exported constants; TS subtests or table cases with names for repeated cases; scoped global patches.

## Out of scope

- Any production code change.
- Any change to an expected value or timing.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG13B --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Unit test count before/after equal by test-name map; every assertion mapped; each new file passes alone.

## Acceptance criteria

- [ ] **AC1** — `client.test.ts` is split into behaviour files over `client-fakes.ts`; `check_review.py landed --ticket CODEORG13B` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Every unit assertion survives (name map); unit suite passes with no lost test. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

## Requirement IDs to satisfy and stamp in the PR

B45 and this ticket's local ACs. No canonical REQ id changes owner; functional owners keep their verification.

## Cross-cutting invariants

- Manifest `## Cross-cutting invariants` 1–9 apply unchanged; this ticket changes no behaviour, wire/database identity, authorization, grant, codec, registry, validator, evaluator or loader ownership.
- Directive §7 (`docs/build/planning/v09/code-organization/directive.md`): exact wire/database identities, canonical/fixture bytes and digests, security/refusal semantics and every original test's intent are preserved; seals, sentinels, singletons and identity-compared classes exist exactly once (ADR-069 §8).
- No compatibility alias or second import path is left behind (ADR-069 §7). Historical records under `docs/build/**`, executed contracts and ADRs are not rewritten; amend by dated notes only.
- Held C11/D2-P31 contents, source acquisition, paid services, deployment, publication, messages beyond the PR workflow and merging stay out of scope.

## Operating clauses

- Every rule in `docs/tickets/00_MANIFEST.md § Operating rules` applies and gets a gap-table row (clock, CI at pushed head, status layers, history, deferrals, reporting, context/extension). B47/B48: one draft PR per ticket through the guarded `ticket-pr.py` path. Worker never edits GATE DECISIONS, OPEN FINDINGS, RETURN PASS or the harness line.

## Notes

- Owned decisions come from CODEORG01 (ADR-069, ADR-070, ADR-071, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-TESTS-01 (major, accept), APP-TESTS-05 (major, accept), APP-TESTS-11 (major, accept), APP-TESTS-14 (minor, accept), APP-TESTS-15 (minor, accept), APP-TESTS-19 (minor, accept), APP-TESTS-21 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T10:23:42Z — coordinator routing note (CODEORG13A review)

(1) frontend/tests/run-unit-tests.ts discovers only tests/unit/, so a single misplaced `*.test.ts` elsewhere under frontend/tests/ (e.g. tests/seed.test.ts) is silently skipped and the empty-discovery guard does not fire. The contract requires a seeded misplaced file to be either discovered or to fail the guard. When this ticket reworks the unit tests, make the runner refuse any `*.test.ts` under frontend/tests/ outside tests/unit/, with a seeded control. Correct ADR-098's "misplaced unit discovery now fails" claim in this ticket's ADR. (2) docs/engineering/architecture.md is stale on two rows: the polling row (~:389) still shows `client.ts` as "Today" and "api ← polling", although api/client.ts imports polling building blocks (ADR-098 §3); and ~:388 still names frontend/tests/shell.spec.ts for the Playwright server. Update both. (3) The eslint floating-promise exemption for node:test `test`/`describe`/`it`/`suite` also exempts an un-awaited `TestContext.test()` subtest. Narrow it to the module-level registrations if practical, with a control. Harness: claude-code/claude-opus-5-5/coordinator.

