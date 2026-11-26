# CODEORG13A — Frontend client modules and test layout

- **Sequence:** 115q · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg12b
- **Branch:** stevenvitali/enargeia-v09-codeorg13a
- **PR base:** stevenvitali/enargeia-v09-codeorg12b while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG12B
- **Run:** `implement-spec spec=docs/tickets/115q_CODEORG13A__frontend-client-modules-and-test-layout.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 380 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 95 KB (client.ts/index.tsx/account.ts 59 KB, frontend config 10 KB, two small unit tests 6 KB, browser spec/helper imports 10 KB, slices 10 KB) ≈ 109k tokens at 3.5 bytes/token; edits ≈ 1,600 rewritten lines ≈ 19k; verification output ≈ 30k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 199k tokens.

PR-Identity: CODEORG13A

## Goal

Split `frontend/src/client.ts` and `index.tsx` into responsibility modules, replace ticket IDs in user-visible copy, and organize frontend tests into unit and browser directories with recursive discovery and non-zero guards.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `frontend/src/`; `frontend/tests/response-lifetime.test.ts`, `transport-refusal.test.ts`; the imports and paths of `frontend/tests/client.test.ts` (moved whole), `shell.spec.ts`, `response-body.spec.ts` and the six browser helpers it moves (`registration-presentation.ts`, `registration-quiescence.ts`, `registration-reload-race.ts`, `reload-registration.ts`, `response-body.ts`, `signin-reflow.ts`); `frontend/{package.json,playwright.config.ts,tsconfig.json,eslint.config.js}`; Makefile frontend targets.
- Slice reports: app-src APP-07/-18/-19/-28; app-tests APP-TESTS-12/-16. The client code cites no ADR.

## In scope — deliverables

1. `frontend/src/api/` (`json.ts`, `registration.ts` with the type named `Evidence` like the server, `client.ts` `WorkbenchClient`, `errors.ts`), `frontend/src/polling/` (`schedule.ts` `RetrySchedule`, `visibility.ts`, `pool.ts`, `poll.ts`), `frontend/src/shell/` components from `index.tsx`; entry points `index.tsx`/`account.ts` and the esbuild output names unchanged; exported API unchanged (re-exported from one public module for tests); `capabilities()` documented as pending FUND05.
2. UI copy naming tickets replaced by these exact strings, with the asserting tests changed in the same commit (APP-19):
   - `index.tsx:35` "Current authority could not be verified. OPS01 owns the current-control witness." → "Current authority could not be verified: the current-control service is not connected."
   - `index.tsx:235` "Common inspection panels are unavailable until ADMIN01A2." → "Common inspection panels are not available yet."
   - `index.tsx:237-238` "Ontology registration requires FUND05. Retention and lineage inspection require OPS03." → "Ontology registration, retention and lineage inspection are not available yet."
   - `index.tsx:244-245` "Command receipts and status are unavailable until ADMIN01B. Jobs and budgets require FUND06 and OPS02." → "Command receipts, status, jobs and budgets are not available yet."
3. Test layout: `frontend/tests/unit/` mirroring `src/` (`client.test.ts` moved whole to `tests/unit/client.test.ts`, split by CODEORG13B; the two small unit tests to `tests/unit/api/`), `frontend/tests/browser/` (specs) and `frontend/tests/browser/support/` (helpers, same names until CODEORG14), with `node --test` recursive glob, Playwright `testDir: "tests/browser"`, and a guard that each runner discovers a non-zero number of tests; tsconfig/eslint/prettier paths updated; ESLint `no-floating-promises` (type-aware) for tests, with deliberate `void` kept explicit.

## Out of scope

- Splitting `client.test.ts` (CODEORG13B).
- Restructuring Playwright specs and browser helpers (CODEORG14).
- Any change to polling timing, retry schedule, ownership or transport behaviour.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG13A --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Unit test count before/after equal (by test name map); bundle bytes may change only by module boundaries — the gzip budget test (153600) passes; served JS behaviour verified by the full browser suite.
- Seeded misplaced test file is still discovered or the non-zero guard fails.

## Acceptance criteria

- [ ] **AC1** — `frontend/src/client.ts` is gone; the api/polling/shell modules exist; no user-visible string names a ticket; `check_review.py landed --ticket CODEORG13A` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Both runners discover recursively with non-zero guards (removal-sensitive); unit and browser suites pass with no lost test. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-07 (major, accept), APP-18 (minor, adapt), APP-19 (minor, accept), APP-28 (minor, adapt), APP-TESTS-12 (major, accept), APP-TESTS-16 (minor, adapt).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

