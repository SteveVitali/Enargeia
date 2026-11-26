# CODEORG13 — Frontend client modules and unit tests

- **Sequence:** 115q · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg12
- **Branch:** stevenvitali/enargeia-v09-codeorg13
- **PR base:** stevenvitali/enargeia-v09-codeorg12 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG12
- **Run:** `implement-spec spec=docs/tickets/115q_CODEORG13__frontend-client-modules-and-unit-tests.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. inputs ≈ 74 KB source + ≈ 135 KB unit tests ≈ 60k tokens; edits ≈ 6,000 lines moved. Estimated complete run ≈ 220k tokens.

## Goal

Split `frontend/src/client.ts` and `index.tsx` into responsibility modules, organize frontend tests into unit and browser directories with recursive discovery, and split `client.test.ts` by behaviour around shared fakes.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `frontend/src/`; `frontend/tests/client.test.ts`, `response-lifetime.test.ts`, `transport-refusal.test.ts`; `frontend/{package.json,playwright.config.ts,tsconfig.json,eslint.config.js}`; Makefile frontend targets.
- Slice reports: app-src APP-07/-18/-19/-28; app-tests APP-TESTS-01 (frontend)/-05/-11/-12/-16/-19/-21 and the client.test behaviour map. ADR-041–068 (client invariants); ADR-065 cites tests by position (dated note).

## In scope — deliverables

1. `frontend/src/api/` (`json.ts`, `registration.ts` with the type named `Evidence` like the server, `client.ts` `WorkbenchClient`, errors), `frontend/src/polling/` (`schedule.ts` `RetrySchedule`, `visibility.ts`, `pool.ts`, `poll.ts`), `frontend/src/shell/` components from `index.tsx`; entry points `index.tsx`/`account.ts` and the esbuild output names unchanged; exported API unchanged (re-exported from one public module for tests); `capabilities()` documented as pending FUND05.
2. UI copy naming tickets (`index.tsx:35,235-245`) replaced by the exact domain wording listed in the run ledger; the asserting tests change in the same commit.
3. `frontend/tests/unit/` mirroring `src/` (client tests split along the behaviour map; `client-fakes.ts` first; flush helpers named by what they do), `frontend/tests/browser/` (specs) and `frontend/tests/browser/support/` (helpers), with `node --test` recursive glob, Playwright `testDir: "tests/browser"`, and a guard that each runner discovers a non-zero number of tests; tsconfig/eslint/prettier paths updated; ESLint `no-floating-promises` (type-aware) for tests, with deliberate `void` kept explicit.
4. Wire literals in tests imported from `wire.generated.ts` or exported constants.

## Out of scope

- Restructuring Playwright specs and browser helpers (CODEORG14).
- Any change to polling timing, retry schedule, ownership or transport behaviour.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG13 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Unit test count before/after equal (by test name map); bundle bytes may change only by module boundaries — the gzip budget test (153600) passes; served JS behaviour verified by the full browser suite.
- Seeded misplaced test file is still discovered or the non-zero guard fails.

## Acceptance criteria

- [ ] **AC1** — `client.ts` and `index.tsx` are split into `api/`, `polling/` and `shell/`; no ticket ID in user-visible copy. *(deterministic · layer: engineered)*
- [ ] **AC2** — `frontend/tests/{unit,browser}` with recursive, guarded discovery; `client.test.ts` split by behaviour with shared fakes; no unit test lost (name map). *(deterministic · layer: engineered)*
- [ ] **AC3** — `make lint`, unit and browser suites pass. *(deterministic · layer: fixture-verified)*
- [ ] **AC4** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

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

- Owned decisions come from CODEORG01 (ADR-069, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-07 (major, accept), APP-18 (minor, adapt), APP-19 (minor, accept), APP-28 (minor, adapt), APP-TESTS-01 (major, accept), APP-TESTS-05 (major, accept), APP-TESTS-11 (major, accept), APP-TESTS-12 (major, accept), APP-TESTS-14 (minor, accept), APP-TESTS-15 (minor, accept), APP-TESTS-16 (minor, adapt), APP-TESTS-19 (minor, accept), APP-TESTS-21 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 … CODEORG14 → ADMIN01A2.
