# CODEORG12A — engine.workbench: the Django workbench, views and templates

Spec: docs/tickets/115p_CODEORG12A__engine-workbench-package.md (incl. the 2026-11-26T06:27:26Z admission and the routing notes 2026-11-26T20:11:31Z (CODEORG06) and 2026-11-27T07:20:20Z (CODEORG11B)); coordinator brief: also adopt `engine.checkout.repository_root()` for the remaining workbench readers and correct `engine/checkout.py`'s docstring (CODEORG09/10A routing)
Base: 248e4345 (local tip of stevenvitali/enargeia-v09-codeorg12a at dispatch; CODEORG11B's code, CI run 45956415333 success; #52 ready, unmerged)
Branch: codeorg12a-work in /Users/stevenvitali/Enargeia-wt/codeorg12a (coordinator pushes stevenvitali/enargeia-v09-codeorg12a; PR base stevenvitali/enargeia-v09-codeorg11b while #52 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only (package move, views split, templates, guards, docs). Phase 5.3 is the base-vs-head differential through Django test clients, `make workbench`, the mounted workbench in Chromium and the wheel probe; PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T07:20:49Z (git reflog: branch codeorg12a-work created)
Closed: 2026-11-27T07:52:46Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md read first (the rules, every OPEN/PARTIAL row and the dated notes since
CODEORG02). No OPEN row is unblocked to DONE by this ticket: D-ADMIN01A1-1/-2 withhold staging and
human legs (OPS01/FUND06/OPS02/PROOF04, H105); D-CODEORG02-1 closes at CODEORG12B. Locator notes
appended for D-ADMIN01A1-1, D-ADMIN01A1-2 and D-CODEORG02-1. No row opened or closed.

## Requirements

1. `engine/workbench/` per module-map.json: `urls.py` (table only), `views/` (`accounts`, `shell`,
   `assets`), `messages.py`, `account_forms.py`, `account_operations.py` (by `operation_id`,
   proven equal to the slices), `capability_catalog.py` (verify-and-parse once via
   `load_pinned_json`), `registration.py` (response built by the view; explicit check replaces
   `assert`), `routes`, `runtime`, `terms`, `settings`, `__main__` (port parsed once);
   `engine/admin/` removed; `__all__` in the root, one import path per symbol.
2. One template per page sharing partials; rendered HTML byte-equal per page and state except
   the copy.
3. APP-19 copy: "Current control is unavailable: the current-control service is not connected."
4. `HttpRequest` typing; top-level imports; `parents[3]` → `engine.checkout`.
5. Dotted strings and entry points (`python -m engine.workbench`, settings, `ROOT_URLCONF`,
   Makefile, the tool import; `wire.generated.ts` byte-equal).
6. `browser_fixture.py` → `tests/support/workbench_server.py` (one constant in `shell.spec.ts`);
   tests → `tests/engine/workbench/` (imports, fixtures, patch targets); `registry_inputs` by path
   without `sys.path` mutation.
7. Routing notes: decide the two internal-import entries (seam or public-framework rule with a
   seeded control), import `passwords` explicitly; add `tests/support/schemas.py` to the
   architecture.md `tests/support/` row; correct `engine/checkout.py`'s docstring.

## Acceptance criteria

- AC1 `engine/admin/` gone; `engine/workbench/` modules, views, templates; `landed` PASS.
- AC2 rendered HTML byte-equal except the copy; `wire.generated.ts` byte-equal; `make workbench`
  and `make test-browser` pass.
- AC3 full suites and `make test-pg-teardown` pass with no lost test.
- AC4 verification green; removal-sensitive controls; B45 + ACs stamped; deferrals; ADRs; guides
  and AGENTS note; run ledger, PR body, BUILD_INDEX, LEDGER.

## Plan

Baseline → `git mv` → registration release seam → documents/catalog/operations → account_forms →
messages and views → templates → settings/`__main__`/root → tests and server → dependency rule →
consumers (Makefile, tool, spec, probe, docs) → differential, controls, wheel probe → closeout.

## Test matrix

| AC | planned evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG12A --rev HEAD`, `map`, `live`; dependency rules (empty known tables) |
| AC2 | base-vs-head differential (every route × method × state, CSRF/Origin/Fetch-Metadata/engine-key/host/multi-process, account flows and errors, registration matrix buffered/streamed/revoked); `make lint` wire `--check`; `make workbench` curl; `make test-browser` |
| AC3 | offline suite, review self-test, frontend unit, Chromium; collected ids before/after with a map |
| AC4 | new tests (`test_page_copy`, `test_registration_release`, `test_workbench_server`, selection tests, Django-free and public-module controls) each with a scratch-copy removal control; patch-target interception controls |

## Progress

- 2026-11-27T07:30Z baseline recorded (lint 0, offline 2781 passed / 533 deselected, review self-test 356, frontend unit 108, Chromium 31, 3314 collected, map PASS, landed FAIL 166).
- Move, split, seams, templates, guards; checkpoint; landed PASS; lint 0.
- Differential (315 exchanges), controls 12/12, wheel probe, `make workbench`; docs; closeout.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 modules per map; `engine/admin/` gone | engineered | engineered | met | `landed` PASS (0) at 045d35a2 (FAIL 166 at base); `engine/workbench/` tree; ADR-094 §1 |
| D1 `urls.py` table only; `views/` by area | engineered | engineered | met | `engine/workbench/urls.py` (9 lines); `views/{dispatch,accounts,shell,assets,problems}.py` |
| D1 `messages.py` | engineered | engineered | met | titles, messages, errors and the three inline strings |
| D1 `account_operations` by `operation_id`, equal to slices | fixture-verified | fixture-verified | met | `_selected`; `test_account_operations_are_the_rows_the_reviewed_slices_selected`; refusal test; control `operation-selection-check-removed` |
| D1 `capability_catalog` parse once via `load_pinned_json` | fixture-verified | fixture-verified | met | `documents.pinned_document`; differential: every catalog view and account operation equal (ADR-094 §7) |
| D1 `registration`: view builds the response; explicit check | engineered | engineered | met | `RegistrationRead.release`; `views/shell.py::_registration`; `test_registration_release.py`; controls `django-import-in-the-registration-read`, `explicit-provider-check-removed` |
| D1 `__main__` port parsed once | engineered | engineered | met | `settings.ENARGEIA_WORKBENCH_PORT`; `make workbench` on 18731 served |
| D1 `__all__` in root; one import path per symbol (FOUNDATION-SRC-21) | engineered | engineered | met | `engine/workbench/__init__.py`; tool imports `catalog` from the root; Django-free (child-process check + seeded control) |
| D2 one template per page; byte-equal per page and state | fixture-verified | fixture-verified | met | `templates/account.html` layout + `account/*.html`; differential: 308 of 315 exchanges identical, `render_ack` identical |
| D3 APP-19 copy | engineered | engineered | met | `workbench.html`; `test_page_copy.py`; control `ticket-id-copy-restored`; no prior test asserted the old copy |
| D4 `HttpRequest`; top-level imports; `parents[3]` → `engine.checkout` | engineered | engineered | met | `account_forms`, views; `grep parents[` empty under `engine/`; checkout docstring corrected |
| D5 dotted strings and entry points; wire byte-equal | fixture-verified | fixture-verified | met | settings/`ROOT_URLCONF`/Makefile/tool/server; `make lint` wire `--check`; SHA 986d335c… before and after |
| D6 server in support, one constant; tests moved; oracle by path | engineered | engineered | met | `tests/support/workbench_server.py` (typed); `WORKBENCH_SERVER_MODULE`; `test_workbench_server.py` + control; `spec_from_file_location` |
| D7 routing: internal imports decided; `passwords` explicit | engineered | engineered | met | `PUBLIC_FRAMEWORK_MODULES` + `public_framework_module_problems`, six seeded controls, scratch controls `public-framework-module-*`; `from engine.security.passwords import MAX_LENGTH, MIN_LENGTH` (ADR-094 §12) |
| D7 architecture.md `tests/support/` row (`schemas.py`) | engineered | engineered | met | Current layout row lists `schemas.py` and `workbench_server.py` |
| Patch targets still intercept (APP-TESTS-04) | engineered | engineered | met | controls `runtime-`, `read-`, `release-`, `limits-`, `form-operation-patch-target-bypassed` |
| Tests: before/after inventory, no lost test | fixture-verified | fixture-verified | met | 3314 → 3338: 523 renamed (path), 24 new, 0 lost (test-id-map.json) |
| Tests: moved resources byte-identical | fixture-verified | fixture-verified | met | `password_input.html`, `password_entry_help.html`, `wire.generated.ts` equal; `workbench.html` equal but for the copy; `account.html` split (D2) |
| `make test` with PostgreSQL; `make test-pg-teardown` | fixture-verified | not run locally | met-engineered (F-045) | Docker Desktop hung (F-045, coordinator instruction); hosted CI runs pg; no PostgreSQL harness or path code changed |
| `make workbench`, `make test-browser` | fixture-verified | fixture-verified | met | evidence log |
| Wheel probe; checkout-only entry points | engineered | engineered | met | wheel-probe.json: support modes equal label by label |
| Import identity from the original checkout | engineered | engineered | met | `/Users/stevenvitali/Enargeia/engine/__init__.py` |
| CI at the pushed head (`ci-boundary.sh --stack`) | engineered | pending | coordinator | coordinator pushes and reads CI |
| Out of scope: routes, statuses, headers, session keys, salts, URNs | — | unchanged | met | differential |
| Out of scope: test regrouping, APP-18, disclosure rules, frontend source, spec restructuring | — | not done | met | only imports/aliases/patch targets in moved tests; the spec's server launch only |
| Cross-cutting invariants; single owners; no alias | engineered | engineered | met | no second codec/registry/validator/loader (codec guard passes, former-owner control retargeted); no alias |
| B45 layout preflight (conventions 1, 9–20, 21–27) | engineered | engineered | met | names by responsibility; dependency rules; HttpRequest; no assert; views build HTTP; checkout via `engine.checkout`; deviation recorded (ADR-094) |
| Operating rules (clock, history, deferrals, harness, reporting) | engineered | engineered | met | dates from `date -u`; appended records only; harness lines |

## Evidence log

- `make lint`: exit 0 before and after (`inventory`, `map`, `live` PASS; wire `--check`; Prettier).
- `uv run pytest -m "not pg"`: before 2781 passed / 533 deselected; after 2805 passed / 533 deselected (106.7 s).
- `uv run pytest docs/engineering/review/test_check_review.py`: 356 passed before and after.
- `npm --prefix frontend run test:unit`: 108 passed before and after. `make test-browser` (Chromium): 31 passed before and after, starting the moved server by module.
- `check_review.py landed --ticket CODEORG12A --rev HEAD`: FAIL (166) at 248e4345, PASS (0) at 045d35a2; `map` PASS.
- Differential (differential.py, differential-summary.json): 315 exchanges per tree; the 7 that differ are the signed-in shell pages and differ only by the listed copy; `render_ack`, every catalog view and the account operations equal; statuses seen 200, 202, 204, 302, 400, 401, 403, 404, 405, 503 (buffered, streamed 20 chunks, revoked mid-stream after 1 chunk, denied 403, expired 404, no control/provider 503, after logout 302/401).
- `make workbench` (ENARGEIA_WORKBENCH_PORT=18731): `/workbench` 302 → `/signin?next=/workbench`; `/signin` 200 with `Cache-Control: no-store, private` and the nonce CSP; `/workbench/assets/workbench.css` 200 text/css; `/workbench/registration` 403 without Origin/CSRF.
- controls.json: 12/12 decisive on an isolated copy (engine.__file__ = /Users/stevenvitali/Enargeia-wt/codeorg12a-scratch/controls-copy/engine/__init__.py), each clean run exit 0, mutated non-zero.
- wheel-probe.json: support modes equal label by label; the workbench probes stay checkout-only (`CheckoutNotFoundError` outside the checkout).
- Import identity: from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset, `uv run --frozen python -c "import engine;print(engine.__file__)"` → /Users/stevenvitali/Enargeia/engine/__init__.py.
- Not run: PostgreSQL tests and `make test-pg-teardown` (F-045; hosted CI; no harness change), a fresh in-ticket independent reviewer (usage limits; the coordinator's review follows).

## Evidence report

See docs/build/pr/CODEORG12A.md (the PR body): AC table, verification, deviations (ADR-094).

## Repair round — 2026-11-27T08:21:41Z

Harness: claude-code/claude-opus-5-5/subagent. Base 527e18f1 (pushed head of PR #53, CI green);
work branch codeorg12a-fix in /Users/stevenvitali/Enargeia-wt/codeorg12a-fix. Tests and docs
only: no engine/ change (runtime byte-identical). Docker hung (F-045): offline suite only;
PostgreSQL legs from hosted CI.

Independent review and second security audit findings (both no major) and outcomes:

- MINOR (the public-framework-module exemption checked neither the imported names nor the
  importer): fixed (ADR-095, narrowing ADR-094 §12). Each `PUBLIC_FRAMEWORK_MODULES` entry is a
  `FrameworkModule(reason, importers)`: only `engine.workbench.settings` may import
  `engine.security.middleware` and only `engine.workbench.account_forms` may import
  `engine.security.passwords` from outside the package, and only names of the module's own
  literal `__all__` (by name, or as attributes of a module bound to a simple name that is used
  for nothing else; dotted, dynamic and star imports are not excused).
  `public_framework_module_problems` also checks a literal `__all__` and that each listed
  importer is a workbench-layer module that imports its entry. The five review probes pass at
  527e18f1 and are reported now; the six ADR-094 controls are kept.
- NIT (test_page_copy.py hard-coded 11 ticket prefixes): `TICKET_PREFIXES`/`TICKET_TOKEN` moved
  to `tests/support/ticket_ids.py` (rule 23), imported by the dependency-rules test (which keeps
  the manifest/design-contract proof) and by the copy test. The copy test scans the copy tables
  and real `routes.MODULES` labels, every served shell module page, the reauth and logout forms,
  the pages after each POST (signup 202, signin, reauth, logout), the failed signin and reauth
  and the lost-session 401.

New controls: `test_an_unexcused_public_framework_module_import_is_reported` (11 seeds: the five
probes — `hash_password, check`; `_django_csrf_ok, _headers, django_settings`;
`middleware._django_csrf_ok`; `import browser`; an `engine.database` importer — plus aliased
module, star, module object handed to `getattr`, dotted import, dynamic import, unlisted
workbench module), `test_the_framework_importer_lists_are_checked` (importer below the
workbench; stale importer), `test_a_computed_all_excuses_nothing`, positive control
`test_a_listed_importer_may_read_exported_names_through_the_module`; copy:
`test_no_copy_table_or_module_label_carries_a_ticket_identifier`,
`test_no_signed_in_page_or_state_carries_a_ticket_identifier`,
`test_no_public_page_after_a_post_carries_a_ticket_identifier`, and a `RUNTIME02` case (a
prefix the old pattern missed) in the existing pattern control. Collection +18 (0 renamed, 0
lost).

Removal receipts (docs/build/reports/CODEORG12A-proof/repair-controls.py →
repair-controls.json; isolated copy /Users/stevenvitali/Enargeia-wt/codeorg12a-fix-scratch/copy,
engine.__file__ = <copy>/engine/__init__.py, tests.support.ticket_ids from the copy; both test
modules run from inside the copy, 101 tests):

| mutant | result | failing controls |
|---|---|---|
| clean (this head) | 101 passed | — |
| exemption-unnarrowed (527e18f1's `continue`) | 12 failed | all 11 seeds, computed `__all__` |
| names-unchecked | 7 failed | the six name/attribute/star/re-export seeds, computed `__all__` |
| importer-unchecked | 2 failed | database importer, unlisted workbench module |
| bare-use-unchecked | 1 failed | module object handed on |
| bound-unchecked | 2 failed | dotted, dynamic |
| importer-layer-unchecked | 1 failed | importer below the workbench |
| stale-importer-unchecked | 1 failed | stale importer |
| literal-all-unchecked | 1 failed | computed `__all__` |
| copy-token-disabled | 1 failed | pattern control |
| copy-old-eleven-prefixes | 1 failed | pattern control (`RUNTIME02`) |
| copy-label-seeded (`DISC01` in a module label) | 3 failed | copy tables, signed-in states, shell |

Verification at the repair head: `make lint` 0 (`inventory`/`map`/`live` PASS); offline
`pytest -m "not pg"` 2823 passed / 533 deselected (was 2805); `check_review.py landed --ticket
CODEORG12A --rev HEAD` and build-memory history mode over
origin/stevenvitali/enargeia-v09-codeorg12a..HEAD: see the hand-back. ADR-095 written; ADR
index regenerated; architecture.md (public framework modules, `tests/support/ticket_ids.py`)
and conventions.md rule 10 updated.
