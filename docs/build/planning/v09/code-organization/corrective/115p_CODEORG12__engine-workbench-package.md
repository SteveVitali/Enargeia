# CODEORG12 — engine.workbench: the Django workbench, views and templates

- **Sequence:** 115p · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg11
- **Branch:** stevenvitali/enargeia-v09-codeorg12
- **PR base:** stevenvitali/enargeia-v09-codeorg11 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG11
- **Run:** `implement-spec spec=docs/tickets/115p_CODEORG12__engine-workbench-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. inputs ≈ 61 KB source + ≈ 142 KB tests ≈ 60k tokens; edits ≈ 2,500 lines. Estimated complete run ≈ 210k tokens.

## Goal

Move the workbench from `engine/admin/admin01a1` to `engine/workbench`, with the URL table separate from views, one template per page, domain-named modules, typed requests and its test server in test support.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/admin/admin01a1/` and its templates; `tools/generate_workbench_wire.py`; `Makefile` workbench targets; `tests/engine/admin/admin01a1/` (conftest, `browser_fixture.py`, `test_mount.py` helpers, `test_reader.py` fixture, `test_catalog.py` oracle loading; other files' imports and fixtures); `frontend/tests/shell.spec.ts:40-80`.
- Slice reports: app-src APP-01/-05/-06/-14/-15/-16/-17/-19/-21/-23/-26 and §2 Django wiring, §6; app-tests APP-TESTS-01/-02/-05/-07/-08 (move only)/-14/-15/-20. ADR-035–068 for transport invariants.

## In scope — deliverables

1. `engine/workbench/` per module-map.json: `urls.py` (table only), `views/` (`accounts.py`, `shell.py`, `assets.py`), `messages.py` (titles, messages, errors), `account_forms.py`, `account_operations.py` (rows selected by `operation_id`, proven equal to today's slices), `capability_catalog.py` (verify-and-parse once via `load_pinned_json`), `registration.py` (HTTP response built by the view, not by the read object; explicit check replaces `assert`), `routes.py`, `runtime.py`, `terms.py`, `settings.py`, `__main__.py` (port parsed once). `engine/admin/` removed.
2. Templates: one per page sharing partials; rendered HTML byte-equal per page and state (test). The ticket-ID copy in `workbench.html` ("until OPS01") replaced by the exact domain wording listed in the run ledger, with the asserting tests changed in the same commit.
3. `HttpRequest` typing; top-level imports (no function-local imports of `engine.schemas`); `parents[3]` replaced by `engine.checkout`.
4. Dotted strings and entry points: `python -m engine.workbench`, `DJANGO_SETTINGS_MODULE=engine.workbench.settings`, `ROOT_URLCONF`, Makefile, `tools/generate_workbench_wire.py` import (tool path unchanged; `wire.generated.ts` byte-equal).
5. `browser_fixture.py` → `tests/support/workbench_server.py` (one path constant used by `shell.spec.ts` and the pytest importer); admin tests → `tests/engine/workbench/` regrouped by behaviour (`test_account_forms.py`, `test_session_lifecycle.py`, `test_registration_read_refusals.py`, …) with helpers in `support.py`; the `registry_inputs` oracle loaded by path without `sys.path` mutation.

## Out of scope

- Serving the module list from one owner (APP-18; ADMIN01A2).
- Moving per-operation disclosure rules out of registration (ADMIN01A2/B).
- Frontend source changes (CODEORG13), shell spec restructuring (CODEORG14).
- Any change to routes, status codes, headers, session keys, salts or problem URNs.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG12 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Mounted workbench suites, account forms, registration refusal order and streaming release pass unchanged in intent; rendered HTML per page equal before/after.
- `make workbench` starts and serves `/workbench` from the checkout; `make test-browser` passes against the moved server.
- Checkout-only check: the moved entry points run from the checkout layout (named in the tests below); no standalone-wheel support is added.
- `make test-pg-teardown` before and after (this ticket changes harness or path layout).

## Acceptance criteria

- [ ] **AC1** — `engine/admin/` is gone; `check_review.py landed --ticket CODEORG12` passes; `urls.py` holds only the URL table. *(deterministic · layer: engineered)*
- [ ] **AC2** — Rendered pages, routes, headers and wire outputs unchanged except the listed copy; `wire.generated.ts` byte-equal. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — No test imports another test module; the browser server lives in test support. *(deterministic · layer: engineered)*
- [ ] **AC4** — Python, frontend unit and browser suites pass with no lost test. *(deterministic · layer: fixture-verified)*
- [ ] **AC5** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-11 (minor, accept), APP-01 (major, accept), APP-05 (major, adapt), APP-06 (major, accept), APP-14 (minor, adapt), APP-15 (minor, adapt), APP-16 (minor, accept), APP-17 (minor, accept), APP-19 (minor, accept), APP-21 (minor, accept), APP-23 (minor, accept), APP-26 (minor, accept), APP-TESTS-01 (major, accept), APP-TESTS-02 (major, accept), APP-TESTS-04 (major, adapt), APP-TESTS-05 (major, accept), APP-TESTS-07 (major, adapt), APP-TESTS-08 (major, accept), APP-TESTS-14 (minor, accept), APP-TESTS-15 (minor, accept), APP-TESTS-20 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 … CODEORG14 → ADMIN01A2.
