# CODEORG02 — Test support, dependency guardrails and tooling foundation

- **Sequence:** 115f · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg01
- **Branch:** stevenvitali/enargeia-v09-codeorg02
- **PR base:** stevenvitali/enargeia-v09-codeorg01 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG01
- **Run:** `implement-spec spec=docs/tickets/115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 487 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 202 KB (tests/conftest.py, fund02 test_ownership and importers, conftests, harness, config, review checker ≈ 190 KB; slice sections ≈ 12 KB) ≈ 139k tokens at 3.5 bytes/token; edits ≈ 600 rewritten lines ≈ 7k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 214k tokens.

PR-Identity: CODEORG02

## Goal

Give the test suite one importable support package and the repository enforceable organization rules, so every later move is checked mechanically: a declared dependency-rules test, the codec sole-owner guard out of the codec tests, harness tests in one place, one Django test configuration, lint/type gates that cover formatting, tools and the review checker, and a current documentation entry point.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- `tests/conftest.py`, `tests/test_pg_teardown.py`, `tests/test_harness_config.py`, `tests/harness/anonymous_volume.py`, `tests/engine/foundation/fund02/test_ownership.py` and the four fund02 modules importing it, `tests/engine/foundation/fund03/conftest.py`, `tests/engine/admin/admin01a1/conftest.py`, every test file computing `parents[4]` (list: `rg -l 'parents\[' tests`), `pyproject.toml`, `Makefile`, `.github/workflows/ci.yml`, `engine/__init__.py`, `docs/README.md`, `docs/engineering/review/check_review.py` and `test_check_review.py`.
- Slice reports `foundation-tests.md` §4 items 03, 04, 06, 12, 19, 20 and §6; `app-tests.md` APP-TESTS-06, -07, -16, -17 and §6; `app-src.md` APP-08, APP-21, APP-22.

## In scope — deliverables

1. `tests/support/` as a real package (with `__init__.py`): `paths.py` (`REPO_ROOT` from `request.config.rootpath`-equivalent discovery, one table of packet/design lookups), `postgres.py` (typed `PgCluster` and database handle classes moved out of `tests/conftest.py`; `tests/conftest.py` keeps fixture declarations only), `django.py` (the single test Django configuration applied in a root `pytest_configure`; the fund03 and admin conftests keep only `override_settings` layers), `codec_guard.py`. `tests/harness/test_pg_teardown.py` and `anonymous_volume.py` keep working against the module that defines `pg_dsn` (update both consumers; keep `shutil`/`subprocess`/`DSN_ENV`/`__wrapped__` reachable as the teardown test needs).
2. `tests/architecture/test_dependency_rules.py`: an AST scan of `engine/` (recursive, asserts a non-empty file set) against one declared layer table that maps today's package paths to the target layers of architecture.md and lists the edges later tickets remove (each with its ticket). The table includes the test-support layer, which may import every engine package (ADR-069 §2: tests may import anything); no `engine` module may import `tests`. It also fails on an import of another package's internal module where that package declares `__all__`, and on ticket-ID tokens (`fund\d`, `data00`, `sem00`, `admin01`, `amend\d`, `OPS\d\d`, …) in new production path or module names — today's names are listed as known exceptions that each move ticket deletes. It carries the ADR-070 §1 synthetic-import exception table, empty and fail-closed: any production import of `engine.synthetic` fails unless its exact importer module and exact names are a row of that table citing an ADR (DATA03B adds the only planned row). The test pins the only names a row may ever allow: exactly `prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError`, `resolve_historical_scope_vector` and `HistoricalScopeUnavailable` from `engine.synthetic.corpus` (ADR-070 §1 as amended by ADR-071 §1), and a row naming any other name or module fails.
3. `tests/support/codec_guard.py` (the `_StringFolder`/`_DigestScan`/`codec_violations` machinery from `fund02/test_ownership.py:25-648`, public names) and `tests/architecture/test_codec_sole_owner.py` with the allowlist as one path-keyed table; the fund02 test modules import the support module instead of `test_ownership` (assertions unchanged).
4. One parametrized `tests/architecture/test_library_entry_points.py` replacing the six repeated pyproject/library-only checks (FOUNDATION-TESTS-20), each original assertion kept.
5. Harness tests `tests/test_harness_config.py` and `tests/test_pg_teardown.py` move to `tests/harness/`; the probe file written by `anonymous_volume.py` is renamed so it no longer shadows `test_mount.py`; one root-finding idiom.
6. A `pytest_collection_modifyitems` hook that fails a test using `pg_cluster` (directly or through a fixture) without the `pg` marker; `_offline` suffixes dropped (`fund01_2/test_install_offline.py` → `test_install.py`, `fund02_1/test_preflight_offline.py` → `test_preflight.py`).
7. Every `ROOT = Path(__file__).resolve().parents[N]` in tests replaced by `tests.support.paths.REPO_ROOT`.
8. `make lint` adds `npx --no-install prettier --check src tests playwright.config.ts eslint.config.js`; mypy `files` adds `tools` and `tests/support` (fix any reported issues without behaviour change).
9. The review checker runs in the gates (ADR-070 §5): `make lint` runs `python docs/engineering/review/check_review.py inventory` and `map`, plus `ruff check`, `ruff format --check` and `mypy --strict` on `docs/engineering/review/`; `make test` runs `pytest docs/engineering/review/test_check_review.py`; the CI checkout fetches full history (`fetch-depth: 0`), because both modes read the reviewed commit `df428f29`.
10. `engine/__init__.py` docstring becomes the package overview of architecture.md (current names, marked as moving). `docs/README.md` gains a current "Start here" section above its research index linking `README.md`, `docs/engineering/architecture.md` and `conventions.md`; the index stays, marked as history (APP-08).

## Out of scope

- Moving any production package (CODEORG03A–CODEORG12A).
- Regrouping round-named test files (area tickets).
- Contract-row builders and `role_conn` (CODEORG05B).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG02 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Removal-sensitive controls in a scratch copy: a seeded forbidden import (`engine/foundation/fund04` importing `engine.foundation.fund02_1`), a seeded internal-module import, a seeded ticket-ID module name and a seeded production import of `engine.synthetic`, a second, unlisted importer added to the exception table and an exception row naming a sixth name (for example `build_corpus`) each fail the dependency-rules test; a seeded `hashlib` digest site fails the codec guard; a seeded unmarked PG test fails collection; a moved directory with zero files fails the non-empty assertion; a seeded unmapped module fails `check_review.py map` from `make lint`.
- The Django configuration is the same whichever directories are collected: run `pytest tests/engine/admin` alone and `pytest tests/engine/foundation/fund03` alone and the full suite; all pass.
- `make test-pg-teardown` before and after (this ticket changes harness or path layout).

## Acceptance criteria

- [ ] **AC1** — `tests/support/` is a package; no test module imports another test module or a conftest file for the support code this ticket moves; conftest files declare fixtures only. *(deterministic · layer: engineered)*
- [ ] **AC2** — The dependency-rules (with the empty synthetic-exception table), codec sole-owner and library-entry-point tests exist, pass on the current tree, and each fails on its seeded violation (recorded receipts). *(deterministic · layer: engineered)*
- [ ] **AC3** — Django test settings are configured once; subset and full runs pass. *(deterministic · layer: engineered)*
- [ ] **AC4** — No test computes a repository root with `parents[N]`; the pg-marker hook rejects an unmarked PG test; `check_review.py landed --ticket CODEORG02` passes. *(deterministic · layer: engineered)*
- [ ] **AC5** — `make lint` checks Prettier formatting, type-checks `tools/` and `tests/support/` and runs the review checker; CI runs it at the pushed head; the full inherited suites and `make test-pg-teardown` pass with the collected-test map showing no lost test. *(deterministic · layer: engineered)*
- [ ] **AC6** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-08 (major, accept), APP-21 (minor, accept), APP-22 (minor, accept), FOUNDATION-TESTS-03 (major, accept), FOUNDATION-TESTS-04 (major, accept), FOUNDATION-TESTS-06 (major, accept), FOUNDATION-TESTS-12 (minor, accept), FOUNDATION-TESTS-19 (minor, accept), FOUNDATION-TESTS-20 (minor, accept), APP-TESTS-06 (major, accept), APP-TESTS-07 (major, adapt), APP-TESTS-16 (minor, adapt), APP-TESTS-17 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

