# CODEORG12A — engine.workbench: the Django workbench, views and templates

PR-Identity: CODEORG12A · PR #53 → main (operator merged #52)

## Summary

The workbench moves from `engine/admin/admin01a1` to `engine/workbench`, and `engine/admin/` is
gone. `urls.py` is the URL table only; the views are in `views/` by area (the per-route callable
and its transport checks, the account pages, the shell pages and registration read, the bundle
files, the problem response); the copy is in `messages.py`. Each account page has its own template
extending one `account.html` layout, rendering byte-identically. The registration read releases
bytes (`RegistrationRead.release`) and the view builds the HTTP response; an explicit check
replaces its `assert`. Account rows are selected by `operation_id`; pinned documents are parsed
once (`load_pinned_json`); every checkout read goes through `engine.checkout`. The shell copy no
longer names a ticket. The browser server is `tests/support/workbench_server.py`, named by one
constant in the spec. The two internal-import departures become a recorded rule: the security
package's Django-loading modules (`middleware`, `passwords`) are public framework modules, checked
with seeded controls. Requirement ids: B45; CODEORG12A AC1–AC4 (no canonical REQ id changes owner).

## What changed

- `engine/workbench/`: `__init__` (Django-free `__all__`: `catalog`, `Catalog`,
  `read_registration`, `RegistrationRead`, `ReadFailure`, `DiscoveryProvider`, `GrantScope`,
  `Subject`, `Evidence`), `__main__` (`SETTINGS_MODULE`; serves on the settings' port),
  `settings` (`ENARGEIA_WORKBENCH_PORT` parsed once; `ROOT_URLCONF = "engine.workbench.urls"`),
  `urls`, `views/{dispatch,accounts,shell,assets,problems}`, `messages`, `account_forms` (was
  `accounts`), `account_operations` (was `account_contract`), `capability_catalog` (was
  `catalog`), `registration` (was `reader`), `documents` (new), `routes`, `runtime`, `terms`;
  `templates/account.html` (layout) and `templates/account/{signup,signin,verify,recover,reauth,logout}.html`.
- Copy: "Current control is unavailable until OPS01." → "Current control is unavailable: the
  current-control service is not connected."
- Tests: `tests/engine/admin/admin01a1/` → `tests/engine/workbench/` (imports, aliases, patch
  targets only; regrouping is CODEORG12B); new `test_page_copy.py`, `test_registration_release.py`,
  `test_workbench_server.py` and two selection tests in `test_catalog.py`; `registry_inputs`
  loaded with `spec_from_file_location`.
- `tests/support/workbench_server.py` (typed; run as `python -m`), `frontend/tests/shell.spec.ts`
  (`WORKBENCH_SERVER_MODULE`), Makefile `make workbench`, `tools/generate_workbench_wire.py`
  (imports `engine.workbench.catalog`; `wire.generated.ts` byte-equal).
- Guards: `tests/architecture/test_dependency_rules.py` (`engine.workbench` layer;
  `PUBLIC_FRAMEWORK_MODULES` and `public_framework_module_problems`; `KNOWN_INTERNAL_IMPORTS` and
  `KNOWN_TICKET_NAMES` empty; controls retargeted, six added), `test_django_free_imports.py`
  (workbench root, catalog and registration; two seeded controls), `test_codec_sole_owner.py`
  (former-owner control path).
- Docs: architecture.md (update note, target, responsibilities, dependency rules, current layout
  incl. `tests/support/schemas.py`), conventions.md rule 10, `engine/__init__.py` and
  `engine/checkout.py` docstrings, probe_support.py, AGENTS.md dated note, DEFERRALS locator
  notes, ADR-094.

## Design decisions (ADR-094)

- Public framework modules instead of a lazy root re-export (ADR-084 rejected that): a module of a
  package with `__all__` that imports Django and that its root never imports is public by its own
  path; the test checks each listed entry has exactly those properties.
- `release()` returns bytes (buffered) or the rechecking chunk iterator (streamed); the release
  points and their order are unchanged, so the tests patch `release` where they patched `response`.
- Page templates keep the blank lines the old conditionals rendered, so pages stay byte-equal.
- `documents.pinned_document` = `json_instance(load_pinned_json(...))`; equal to the old stdlib view
  for these documents (no non-integral numbers).

## Repair round (review of #53)

- The public-framework-module exemption is narrowed (ADR-095): only the listed workbench
  importers (`settings` → `middleware`, `account_forms` → `passwords`) and only names of the
  module's own literal `__all__` (by name or as attributes of a simply bound module used for
  nothing else). The table check also requires a literal `__all__` and workbench-layer
  importers that import their entry. 11 seeded unexcused imports (the five review probes among
  them), 2 importer-list controls, a computed-`__all__` control and a positive control; each
  fails with the narrowing reverted on an isolated copy (`repair-controls.json`: 12 mutants, all
  decisive).
- One ticket-ID token: `tests/support/ticket_ids.py`, shared by the dependency rules and the
  copy check, which now covers the copy tables, the real module labels, every shell module page,
  reauth/logout and the after-POST, failed and lost-session states.
- Tests and docs only; runtime byte-identical. Offline 2823 passed (+18); `make lint` 0.

## Verification

- `make lint` 0 (`inventory`, `map`, `live` PASS; wire `--check`; Prettier).
- Offline suite 2781 → 2805 passed (533 deselected); review self-test 356; frontend unit 108;
  Chromium 31 (the moved server, by module).
- `check_review.py landed --ticket CODEORG12A --rev HEAD`: FAIL 166 at base, PASS at head; `map` PASS.
- Collected 3314 → 3338: 523 renamed by the move, 24 new, 0 lost (`test-id-map.json`).
- Differential through Django test clients (seeded randomness, fixed clocks), 315 exchanges:
  identical except the 7 signed-in shell pages, which differ only by the listed copy; rendered
  acknowledgement, every catalog view and the account operations equal
  (`differential-summary.json`).
- Controls on an isolated copy: 12/12 decisive (`controls.json`), including five patch-target
  interception controls.
- `make workbench` served `/signin` (no-store, nonce CSP), redirected `/workbench`, served the CSS.
- Wheel probe: support modes equal to base label by label (`wheel-probe.json`).
- Not run locally: PostgreSQL tests and `make test-pg-teardown` (Docker Desktop hung, F-045; no
  harness or PostgreSQL path code changed; hosted CI runs pg); a fresh in-ticket reviewer (usage
  limits; the coordinator's review follows).

## Acceptance criteria

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 `engine/admin/` gone; modules, views, templates; `landed` PASS | engineered | met | `landed` PASS; dependency-rule tables empty |
| AC2 HTML byte-equal except the copy; wire byte-equal; `make workbench`, `make test-browser` | fixture-verified | met | differential; wire `--check` and SHA; curl; Chromium 31 |
| AC3 full suites and `make test-pg-teardown`, no lost test | fixture-verified | met locally except PG (F-045) | offline, review, unit, Chromium; id map 0 lost; PG and teardown on hosted CI |
| AC4 verification, controls, stamps, deferrals, ADRs, docs, closeout | engineered | met locally; CI pending | lint, suites, 12/12 controls (+12 repair mutants), ADR-094, ADR-095, notes; CI at the pushed head with the coordinator |

Spec: docs/tickets/115p_CODEORG12A__engine-workbench-package.md. Run ledger:
docs/build/runs/CODEORG12A.md.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
