# CODEORG12B — Workbench tests by behaviour

PR-Identity: CODEORG12B · PR #54 → main (operator merged #53)

## Summary

The workbench tests are grouped by behaviour. `test_mount.py`, `test_reader.py` and the two
review-round files `test_snapshot_and_terms.py` and `test_error_precedence.py` are dissolved into
`test_account_forms.py`, `test_session_lifecycle.py`, `test_signup_terms_reference.py` and five
registration-read files (`test_registration_snapshot_loss`, `_read_disclosure`, `_read_refusals`,
`_operation_guards`, `_release_boundaries`). Shared values, form helpers and the fixture witness
and provider are `tests/engine/workbench/support.py`; the conftest declares fixtures only, with
qualified names. The general scan of D-CODEORG02-1 lands: no module under `tests/` imports a
conftest or a test module, in any import form (conventions rule 23, now checked). Test-only: no
`engine/` change. Requirement ids: B45; CODEORG12B AC1–AC3 (no canonical REQ id changes owner).

## What changed

- `tests/engine/workbench/support.py` (new): `ORIGIN`, `T0`, `MAILBOX`, `PASSWORD`, `NEW`,
  `Fields`, `post`, `form`, `active`, `ControlWitness` (was `Witness`), `ScopedProvider` (was
  `Scoped`), `TextSubclass`, `unavailable_snapshot`.
- `conftest.py`: fixtures only — `workbench_mount` (was `mount`), `workbench_client` (was
  `client`), `registration_reader` (was `reader`, from `test_reader.py`); grant built by keyword.
- Moved test bodies unchanged except the fixture/helper names; one test renamed
  (`…uses_fund03_kind_authority…` → `…uses_the_security_kind_authority…`); edited in place:
  `test_account_disclosure`, `test_escaped_password`, `test_owner_eligibility` (class-wide
  `__setattr__` patches scoped by `monkeypatch.context()`), `test_page_copy`, `test_password_entry`,
  `test_signin_return`, `test_registration_release` (keyword grant).
- `tests/support/workbench_server.py`: `GrantScope`/`Evidence` built by keyword (same values).
- `tests/architecture/test_support_imports.py`: `imports_of_test_modules` and
  `test_no_module_under_tests_imports_a_test_module_or_a_conftest`, 60 seeded and 8 negative controls.
- Docs: conventions.md rule 23 [checked]; architecture.md update note; AGENTS.md dated note;
  DEFERRALS (D-CODEORG02-1 DONE, locator note); ADR-096 and the index.

## Acceptance criteria

| AC | verdict | evidence |
|---|---|---|
| AC1 behaviour names, `support.py`, `test_mount`/`test_reader` gone, no test-module import (`absent`) | PASS | `check_review.py landed --ticket CODEORG12B --rev HEAD` PASS (FAIL 58 at base); general scan 0 violations |
| AC2 every assertion survives; no lost test | PASS | assertion-inventory.json: 460/460 old conditions verbatim, 0 unmapped, distinct 383 → 387; test-id-map.json: 3356 → 3425, 417 renamed, 69 new, 0 lost; each workbench file alone (files-alone.txt) and the full suites |
| AC3 verification, controls, records | PASS (CI pending at push) | lint 0; offline 2892 passed / 533 deselected; review self-test 356; frontend unit 108; Chromium 31; controls.json 36/44 decisive (the 8 reach-guards explained in ADR-096); ADR-096; DEFERRALS; guides; run ledger, BUILD_INDEX, LEDGER |
| B45 | PASS | layout preflight in the run-ledger gap table |

## Design decisions (ADR-096)

- The general scan reuses `tests.support.imports.imported_modules` (relative, dynamic, aliased,
  package-relative, `fromlist`) and adds `pytest_plugins` entries; it reports `tests.` names with a
  `conftest`/`test_*` component and bare top-level ones, never other distributions' names.
- The narrower moved-support rules keep their controls unchanged; the general scan subsumes them.
- `T0` stays one process-wide instant a minute in the past (the runtime clock and every identity
  call are pinned to it; Django's session expiry reads the real clock).
- Parameter ids are unchanged.

## Verification

- `make lint` 0 (`inventory`, `map`, `live` PASS).
- Offline suite 2823 → 2892 passed (533 deselected, unchanged: no pg-marked test moved or
  renamed); review self-test 356; frontend unit 108; Chromium 31 (server support touched).
- Removal receipts on an isolated copy (engine.__file__ inside the copy): checker emptied,
  predicate removed, dynamic importers dropped, plugin entries ignored, and seeded relative,
  absolute, conftest, dynamic, `fromlist`, `pytest_plugins` and outside-the-workbench imports in
  real files: 11/11 decisive; 25/33 patch redirects decisive.
- Import identity from the original checkout: `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Not run locally: PostgreSQL tests, `make test-pg-teardown` (Docker hung, F-045; hosted CI).

## Deferrals

- D-CODEORG02-1 → DONE 2026-11-27 (general scan + workbench part). None opened.

## Repair round (independent review, ADR-097)

- The general import scan also resolves `import_module(name=…)` (and `package=`/`fromlist=`/
  `level=` keywords), a relative `__import__(…, level)` and augmented or appended
  `pytest_plugins`; loading by file path and computed names are stated as not checked (rule 23
  now lists exactly what is checked).
- Conftests declare fixtures and hooks only, now checked for every conftest: the codec pins and
  pinned read moved to `tests/engine/codec/support.py`, the savepoint check to
  `tests/engine/database/core_contract/support.py` (values unchanged).
- `time_limit` works when `SIGINT` is ignored (a shell `&` job): the watchdog still raises
  `TimeoutError`, a real `SIGINT` stays ignored, `SIG_IGN` is restored; child sessions start with
  an explicit disposition.
- Evidence: lint 0; offline 2936 passed / 533 deselected; deadline + timing files under `& wait`
  22 failed → 67 passed; repair controls 6/6 fail before, 14/14 decisive
  (`docs/build/reports/CODEORG12B-proof/repair-controls.json`); `landed` PASS. DEFERRALS: dated
  correction note on D-CODEORG02-1 (stays DONE).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
