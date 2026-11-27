# CODEORG12A — engine.workbench: the Django workbench, views and templates

- **Sequence:** 115p · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg11b
- **Branch:** stevenvitali/enargeia-v09-codeorg12a
- **PR base:** stevenvitali/enargeia-v09-codeorg11b while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG11B
- **Run:** `implement-spec spec=docs/tickets/115p_CODEORG12A__engine-workbench-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 428 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 143 KB (workbench source and templates 61 KB, tool/Makefile/settings support 15 KB, workbench tests' imports, fixtures and mount helpers ≈ 40 KB, test server 8 KB, shell spec lines 4 KB, slices 15 KB) ≈ 122k tokens at 3.5 bytes/token; edits ≈ 1,200 rewritten lines ≈ 14k; verification output ≈ 30k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 208k tokens.

PR-Identity: CODEORG12A

## Goal

Move the workbench from `engine/admin/admin01a1` to `engine/workbench`, with the URL table separate from views, one template per page, domain-named modules, typed requests, user-visible copy without ticket IDs and its test server in test support.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/admin/admin01a1/` and its templates; `tools/generate_workbench_wire.py`; `Makefile` workbench targets; `tests/support/django.py` (the suite's Django configuration, CODEORG02); `tests/engine/admin/admin01a1/` (conftest, `browser_fixture.py`, `test_mount.py` helpers, `test_reader.py` fixture, `test_catalog.py` oracle loading; other files' imports and fixtures); `frontend/tests/browser/shell.spec.ts:40-80`.
- Slice reports: app-src APP-01/-05/-06/-14/-15/-16/-17/-19/-21/-23/-26 and §2 Django wiring, §6; foundation-src FOUNDATION-SRC-11/-21; app-tests APP-TESTS-04/-07/-08 (move only). The workbench code cites no ADR; consult a transport ADR only where a test docstring cites it.

## In scope — deliverables

1. `engine/workbench/` per module-map.json: `urls.py` (table only), `views/` (`accounts.py`, `shell.py`, `assets.py`), `messages.py` (titles, messages, errors), `account_forms.py`, `account_operations.py` (rows selected by `operation_id`, proven equal to today's slices), `capability_catalog.py` (verify-and-parse once via `load_pinned_json`), `registration.py` (HTTP response built by the view, not by the read object; explicit check replaces `assert`), `routes.py`, `runtime.py`, `terms.py`, `settings.py`, `__main__.py` (port parsed once). `engine/admin/` removed. `__all__` in the package root, one import path per symbol (FOUNDATION-SRC-21).
2. Templates: one per page sharing partials; rendered HTML byte-equal per page and state (test), except the copy below.
3. User-visible copy without ticket IDs (APP-19), with the asserting tests changed in the same commit: in `workbench.html`, "Current control is unavailable until OPS01." becomes "Current control is unavailable: the current-control service is not connected."
4. `HttpRequest` typing; top-level imports (no function-local imports of `engine.schemas`); `parents[3]` replaced by `engine.checkout`.
5. Dotted strings and entry points: `python -m engine.workbench`, `DJANGO_SETTINGS_MODULE=engine.workbench.settings`, `ROOT_URLCONF`, Makefile, `tools/generate_workbench_wire.py` import (tool path unchanged; `wire.generated.ts` byte-equal).
6. `browser_fixture.py` → `tests/support/workbench_server.py` (one path constant used by `shell.spec.ts` and the pytest importer); workbench tests move to `tests/engine/workbench/` (imports, fixtures and patch targets updated; regrouping is CODEORG12B); the `registry_inputs` oracle loaded by path without `sys.path` mutation.

## Out of scope

- Regrouping the workbench tests by behaviour (CODEORG12B).
- Serving the module list from one owner (APP-18; ADMIN01A2).
- Moving per-operation disclosure rules out of registration (ADMIN01A2/B).
- Frontend source changes (CODEORG13A), shell spec restructuring (CODEORG14).
- Any change to routes, status codes, headers, session keys, salts or problem URNs.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG12A --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Mounted workbench suites, account forms, registration refusal order and streaming release pass unchanged in intent; rendered HTML per page equal before/after except the listed copy.
- `make workbench` starts and serves `/workbench` from the checkout; `make test-browser` passes against the moved server.
- Checkout-only check: `python -m engine.workbench`, `engine.workbench.settings`/`urls` and `capability_catalog.catalog()` run from the checkout layout (the mounted suite and `make workbench` above); no standalone-wheel support is added.
- `make test-pg-teardown` before and after (this ticket changes harness or path layout).

## Acceptance criteria

- [ ] **AC1** — `engine/admin/` is gone; `engine/workbench/` has the modules, views and templates above; `check_review.py landed --ticket CODEORG12A` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Rendered HTML per page is byte-equal except the listed copy; `wire.generated.ts` is byte-equal; `make workbench` and `make test-browser` pass. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — Full suites and `make test-pg-teardown` pass with no lost test. *(deterministic · layer: fixture-verified)*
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

- Owned decisions come from CODEORG01 (ADR-069, ADR-070, ADR-071, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-11 (minor, accept), FOUNDATION-SRC-21 (minor, accept), APP-01 (major, accept), APP-05 (major, adapt), APP-06 (major, accept), APP-14 (minor, adapt), APP-15 (minor, adapt), APP-16 (minor, accept), APP-17 (minor, accept), APP-19 (minor, accept), APP-21 (minor, accept), APP-23 (minor, accept), APP-26 (minor, accept), APP-TESTS-04 (major, adapt), APP-TESTS-07 (major, adapt), APP-TESTS-08 (major, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T20:11:31Z — coordinator routing note (CODEORG06 review and audit)

tests/architecture/test_dependency_rules.py keeps two internal-import entries labelled "removed by CODEORG12A": `admin01a1.accounts → engine.security.passwords` (password length bounds) and `admin01a1.settings → engine.security.middleware` (DJANGO_SECURITY_SETTINGS). ADR-084 records that the settings → middleware edge cannot simply be removed, because middleware is a public Django adapter module. Decide it here: expose the bounds and settings through a public seam, or record a public-framework-module rule in an ADR with a seeded control. Remove or rename each entry accordingly; the dependency test fails on a stale entry. Also, accounts.py gets `passwords` with `from engine.security import (..., passwords)`, which works only through Python's submodule fallback. Import the submodule explicitly (or use the chosen seam). Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T07:20:20Z — coordinator routing note (CODEORG11B review)

docs/engineering/architecture.md's `tests/support/` row (around line 327) lists contract_cases.py but not schemas.py, which now holds c202_entry. Add it when this ticket updates architecture.md for the workbench move. Harness: claude-code/claude-opus-5-5/coordinator.

