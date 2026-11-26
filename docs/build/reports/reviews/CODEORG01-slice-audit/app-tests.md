# CODEORG01 slice audit: `app-tests`

Reviewed commit `ffbaf5a6` in `/Users/stevenvitali/Enargeia-wt/codeorg-base` (read-only; no tests run).
Slice: every tracked file under `tests/` except `tests/engine/foundation/**` and `tests/conftest.py`, plus the
frontend test/test-support files under `frontend/tests/` and `frontend/playwright.config.ts`.

**How it was read.** The slice is 63 files, 777 KB, 20,535 lines. That is too large for one context, so it was
split. I read the Playwright journey spec and all six browser helpers myself. Four fresh read-only helper agents
each read one sub-slice in full and reported back with `path:line` evidence:

- A: `tests/engine/data/data00f0`
- B: `tests/engine/data/data00f1` and `tests/engine/data/data00j0`
- C: `tests/engine/admin`, `tests/engine/semantics`, `tests/harness` and the two top-level tests
- D: `client.test.ts`, the two other unit tests and `response-body.spec.ts`

I spot-checked their load-bearing citations (`test_e1_repairs.py:575`, `test_repair01c_second_audit.py:260`,
`data00j0/test_e1_repairs.py:350-364`, `test_ownership.py:24-27`, `test_catalog.py:12-20`, `test_closure.py:81-88`,
the admin import lists, and the `client.test.ts` site count and dynamic import) and found them accurate. Production
code was read only at the interfaces the tests touch.

Notation: **[obs]** = observation (verifiable fact); **[judg]** = reviewer judgment.

---

## 1. Coverage table

The "read in full" column names who read the file: "me", or helper A–D (see the split above).
Paths under `tests/engine/` are abbreviated to the part after it.

| path | classification | read in full? | bytes | lines |
|---|---|---|---|---|
| `admin/admin01a1/browser_fixture.py` | test support (server process for Playwright) | yes (helper C) | 7741 | 204 |
| `admin/admin01a1/conftest.py` | test support | yes (helper C) | 1836 | 57 |
| `admin/admin01a1/test_account_disclosure.py` | handwritten test | yes (helper C) | 6209 | 140 |
| `admin/admin01a1/test_acknowledgement_representation.py` | handwritten test | yes (helper C) | 3526 | 78 |
| `admin/admin01a1/test_catalog.py` | handwritten test | yes (helper C) | 8817 | 228 |
| `admin/admin01a1/test_error_precedence.py` | handwritten test | yes (helper C) | 6999 | 170 |
| `admin/admin01a1/test_escaped_password.py` | handwritten test | yes (helper C) | 8108 | 226 |
| `admin/admin01a1/test_mount.py` | handwritten test | yes (helper C) | 24010 | 594 |
| `admin/admin01a1/test_owner_eligibility.py` | handwritten test | yes (helper C) | 23384 | 610 |
| `admin/admin01a1/test_password_entry.py` | handwritten test | yes (helper C) | 1558 | 34 |
| `admin/admin01a1/test_reader.py` | handwritten test | yes (helper C) | 40090 | 1095 |
| `admin/admin01a1/test_signin_return.py` | handwritten test | yes (helper C) | 2035 | 50 |
| `admin/admin01a1/test_snapshot_and_terms.py` | handwritten test | yes (helper C) | 7524 | 207 |
| `data/data00f0/child_output.py` | test support | yes (helper A) | 737 | 20 |
| `data/data00f0/conftest.py` | test support | yes (helper A) | 3105 | 88 |
| `data/data00f0/test_adapter.py` | handwritten test | yes (helper A) | 19569 | 445 |
| `data/data00f0/test_companion.py` | handwritten test | yes (helper A) | 9466 | 213 |
| `data/data00f0/test_consumers.py` | handwritten test | yes (helper A) | 1428 | 48 |
| `data/data00f0/test_e1_repairs.py` | handwritten test | yes (helper A) | 39871 | 918 |
| `data/data00f0/test_registry.py` | handwritten test | yes (helper A) | 11440 | 269 |
| `data/data00f0/test_repair01c_final_recheck.py` | handwritten test | yes (helper A) | 14325 | 349 |
| `data/data00f0/test_repair01c_recheck.py` | handwritten test | yes (helper A) | 29410 | 715 |
| `data/data00f0/test_repair01c_second_audit.py` | handwritten test | yes (helper A) | 29135 | 685 |
| `data/data00f0/test_validator.py` | handwritten test | yes (helper A) | 15674 | 368 |
| `data/data00f1/conftest.py` | test support | yes (helper B) | 3860 | 104 |
| `data/data00f1/test_a3.py` | handwritten test | yes (helper B) | 15444 | 341 |
| `data/data00f1/test_adverse.py` | handwritten test | yes (helper B) | 19202 | 458 |
| `data/data00f1/test_corpus.py` | handwritten test | yes (helper B) | 14390 | 308 |
| `data/data00f1/test_ownership.py` | handwritten test | yes (helper B) | 1685 | 50 |
| `data/data00f1/test_recheck.py` | handwritten test | yes (helper B) | 6756 | 169 |
| `data/data00f1/test_review.py` | handwritten test | yes (helper B) | 13765 | 327 |
| `data/data00f1/test_second_audit.py` | handwritten test | yes (helper B) | 22669 | 563 |
| `data/data00j0/conftest.py` | test support | yes (helper B) | 3246 | 80 |
| `data/data00j0/test_adverse.py` | handwritten test | yes (helper B) | 12450 | 327 |
| `data/data00j0/test_catalog_pg.py` | handwritten test | yes (helper B) | 1277 | 31 |
| `data/data00j0/test_companion.py` | handwritten test | yes (helper B) | 4552 | 102 |
| `data/data00j0/test_consumers.py` | handwritten test | yes (helper B) | 2824 | 71 |
| `data/data00j0/test_e1_repairs.py` | handwritten test | yes (helper B) | 16293 | 414 |
| `data/data00j0/test_registry.py` | handwritten test | yes (helper B) | 9008 | 209 |
| `data/data00j0/test_second_audit.py` | handwritten test | yes (helper B) | 7427 | 182 |
| `data/data00j0/test_shape.py` | handwritten test | yes (helper B) | 2905 | 73 |
| `data/data00j0/test_sources.py` | handwritten test | yes (helper B) | 4454 | 121 |
| `data/data00j0/test_strictness.py` | handwritten test | yes (helper B) | 8047 | 192 |
| `semantics/sem00f/conftest.py` | test support | yes (helper C) | 3819 | 102 |
| `semantics/sem00f/test_closure.py` | handwritten test | yes (helper C) | 4013 | 88 |
| `semantics/sem00f/test_journey.py` | handwritten test | yes (helper C) | 20377 | 573 |
| `semantics/sem00f/test_registry.py` | handwritten test | yes (helper C) | 7239 | 169 |
| `semantics/sem00f/test_source.py` | handwritten test | yes (helper C) | 5613 | 152 |
| `tests/harness/anonymous_volume.py` | tool (test-infra script) | yes (helper C) | 3662 | 93 |
| `tests/test_harness_config.py` | handwritten test | yes (helper C) | 1392 | 37 |
| `tests/test_pg_teardown.py` | handwritten test | yes (helper C) | 5436 | 135 |
| `frontend/tests/client.test.ts` | handwritten test | yes (helper D) | 129407 | 4301 |
| `frontend/tests/registration-presentation.ts` | test support | yes (me) | 4341 | 128 |
| `frontend/tests/registration-quiescence.ts` | test support | yes (me) | 2750 | 71 |
| `frontend/tests/registration-reload-race.ts` | test support | yes (me) | 4554 | 123 |
| `frontend/tests/reload-registration.ts` | test support | yes (me) | 3344 | 86 |
| `frontend/tests/response-body.spec.ts` | handwritten test | yes (helper D) | 13505 | 356 |
| `frontend/tests/response-body.ts` | test support | yes (me) | 13374 | 357 |
| `frontend/tests/response-lifetime.test.ts` | handwritten test | yes (helper D) | 2657 | 96 |
| `frontend/tests/shell.spec.ts` | handwritten test | yes (me) | 61468 | 1604 |
| `frontend/tests/signin-reflow.ts` | test support | yes (me) | 2042 | 61 |
| `frontend/tests/transport-refusal.test.ts` | handwritten test | yes (helper D) | 1757 | 53 |
| `frontend/playwright.config.ts` | config (test) | yes (me) | 410 | 17 |

These files are not in the slice (the app-src or tooling auditor covers them). I read them only for test
discovery and lint hooks: `frontend/package.json` (scripts `test:unit` = `node --test tests/*.test.ts`,
`test:browser`, `lint` = `tsc --noEmit && eslint src tests`), `frontend/tsconfig.json`
(`include: ["src","tests","playwright.config.ts"]`), `frontend/eslint.config.js`, `pyproject.toml` (pytest
`addopts`, mypy `files`), `Makefile` (`test`, `test-browser`, `test-pg-teardown`) and `.github/workflows/ci.yml`
(`make setup/lint/test`).

**Classification notes**

- `browser_fixture.py` is not a pytest fixture. It is a standalone test server process for Playwright: a Django
  wsgiref server driven by a JSON-lines stdin/stdout protocol.
- `child_output.py` is a subprocess stdout reader.
- `anonymous_volume.py` is a script that launches a separate pytest session.
- There are no generated or pinned resources inside the slice. The tests do assert many pins held elsewhere (§6).

---

## 2. Responsibility map

Every Python test package works **from the checkout only**. Each one reads `docs/**` planning packets or design
JSON through a depth-counted `ROOT = Path(__file__).resolve().parents[N]`. There are no `__init__.py` files.
Relative and test-to-test imports work only because `pyproject.toml:32` sets `--import-mode=importlib`.
mypy checks only `engine/` (`pyproject.toml:47 files = ["engine"]`), so no Python test code is type-checked.

### `tests/engine/data/data00f0/`: composed schema registry, JSON Schema validator, C202 case adapter

163 tests.

- **Production imports:** the `engine.data.data00f0` public API (`f0_registry`, `f0_validator`,
  `run_c202_adapter`, `json_instance`, `ValidationIssue`, `C202_ASSIGNMENTS`, `C202_MEMBER_ORDER`, ...).
  Also `engine.data.data00j0` (`C202`, `j0_registry`, `pointer.resolve_pointer`/`value_problems`, the
  `registry._BUILD` private), `engine.foundation.fund02.cjson`, `engine.foundation.fund04.schemas`
  (`_date_time`, monkeypatched) and `engine.semantics.sem00f`.
- **Private production names touched (about 20):**
  - validator: `_META`, `_resources`, `_projections`, `_projected`, `_engines`, `_location`,
    `_unmemoized_result`, `_REF_MEMO`, `_Engine`, `_objects`, `_pending`, `_dialect_problems`
  - registry: `_reset_for_tests`, `_f0`, `_f0_validator`
  - other: `adapter.copy` (the module attribute), `replace(..., _body=)`
- **Imports between test modules:** a four-level chain.
  - `test_adapter` exports `FakeFixture`, `FakeRegistry`, `ARTIFACTS`, `EXACT_PROBLEM`.
  - `test_e1_repairs` imports those and exports `_fund04_corpus`, `_mutants`, `_with_records`, `time_limit`.
  - `test_repair01c_second_audit` imports those and exports `_row`, `_entry`, `_assignment`, `_chain`,
    `_forged_body`, `INVALID_LEAF`, `IR`.
  - `test_repair01c_recheck` and `test_repair01c_final_recheck` import from `test_repair01c_second_audit`.
  - `test_e1_repairs.py:575` also imports `T1`, `World`, `ref` from `tests/engine/foundation/fund04/conftest.py`.
- **Subprocess children:** `test_e1_repairs.py:236` (`CONCURRENT_FIRST_ACCESS`) and `:768` (`SHARED_VALUE`);
  `test_repair01c_second_audit.py:260`. The child imports
  `tests.engine.data.data00f0.test_adapter.FakeFixture` by absolute module string, with `cwd=ROOT`.
- **Files read:** `docs/build/planning/v09/packets/DATA00F0/{companion,closure}.json`,
  `docs/build/planning/v09/effective-index.json` and `docs/design/engine-phase2/C202-contracts.json`.
- **Local fixtures:** `companion`, `registry`, `validator`, `fixture`, `report` (all session-scoped).
  Nothing is used from `tests/conftest.py`.

### `tests/engine/data/data00f1/`: fixture corpus factory, reference resolution, A3 generation inputs

134 tests.

- **Production imports:** `engine.data.data00f1` (`build_corpus`, `FixtureCorpus`, `CORPUS`,
  `EXPECTED_UNRESOLVED`, `inventory_problems`, `a3.*`, plus the unexported `factory.*`, `sources.*`,
  `resolution.*` and `corpus.KEY_ORDER_RELAXED`). Also `engine.data.data00f0` (`SchemaValidator`, `f0_registry`),
  `fund02.producers` and `sem00f`.
- **Private names touched:**
  - `a3._own_resolver`, `a3._pinned_documents`
  - `factory._SEALED`, `factory._seal_content`
  - `resolver._c202_document`, `resolver._index`
  - `record._plain`, `inputs._wrapper`, `inputs._fields`, and `replace(..., _plain=)`
- **Module constants patched through the importing module's name:** `factory.SOURCE_DOCUMENTS`,
  `factory.F0_DOCUMENTS`, `factory.EXPECTED_UNRESOLVED`, `a3.A3_BINDING`, `a3.CONSUMED_FIELDS`,
  `FixtureCorpus.passed` (patched on the class).
- **Conftest exports imported as a module:** `ROOT`, `PACKET`, `Rebuild`, `decode`, `plain`.
- **Files read:** `docs/build/planning/v09/packets/DATA00F1/*`, the A3 binding (design copy and packet copy),
  `effective-index.json`, `D201-fixtures.json`, and three hard-coded "seam" file SHA-256s.

### `tests/engine/data/data00j0/`: pinned original schema registry (114 selections)

89 tests, one of them `pg`.

- **Production imports:** `engine.data.data00j0` (`j0_registry`, `SchemaRegistry`, `C202`, plus the unexported
  `pointer.*`, `shape.refs`, `sources.*`, `registry.*`).
- **Private names touched:** `_reset_for_tests`, `_j0` (reassigned by hand at `test_e1_repairs.py:363`),
  `_body`, `_by_uri`, `_entries`.
- **Upward dependency on the composing layer:** `test_e1_repairs.py:145`, `test_second_audit.py:177` and
  `test_strictness.py:128` build `f0_registry()` or perform the 66-entry DATA00F0 extension.
  `conftest.py:67` defines `f0_companion`.
- **Shared fixtures used:** `pg_cluster` and `storage_db` from `tests/conftest.py` (in `test_catalog_pg.py`).
- **Files read:** `packets/DATA00J0/{companion,closure}.json`, and the FUND01 SQL by path string
  (`test_sources.py:55-56`).

### `tests/engine/admin/admin01a1/`: workbench account forms, session, registration read, E201 catalog

109 tests.

- **Production imports:** `engine.admin.admin01a1.{catalog, reader, runtime, terms, account_contract, accounts,
  urls, settings, __main__.PrivateRequestHandler}` and `engine.foundation.fund03.{identity, browser,
  authorization, catalog, opaque}`.
- **Private names touched:** many `identity` privates, including `_prepare_advance`, `_generation_principal`,
  `_proof_row`, `_redeemable`, `_effect_key`, `_wire_challenge`, `_public_result_supported`, `_hash`,
  `_sole_membership`, `_consume`, `_challenges`, `_signups`, `_principals`, `_effects`, `_lock`, and
  `_Credential.__setattr__` (class-wide patch). Also `catalog._bindings`, `_document`, `_replace`, `_version`,
  `account_contract._source` and `accounts._operation`.
- **Imports between test modules:**
  - Nine modules import helpers (`MAILBOX`, `PASSWORD`, `NEW`, `Fields`, `form`, `post`, `active`) from
    `test_mount.py`.
  - The `reader` fixture is imported from `test_reader.py` with `noqa: F401` (`test_error_precedence.py:15`,
    `test_snapshot_and_terms.py:13`).
  - `unavailable_snapshot` is imported from `test_snapshot_and_terms.py`.
  - `test_escaped_password.py:14` imports `Control` and `Provider` from `browser_fixture.py`.
- **Test oracle loaded from docs:** `test_catalog.py:12-20` inserts `docs/build/planning/v09/admin01a-split`
  into `sys.path` and imports `registry_inputs`.
- **Environment:** `conftest.py:25` sets `DJANGO_SETTINGS_MODULE="engine.admin.admin01a1.settings"` with
  `os.environ.setdefault`.
- **Local fixtures:** `mount` (a fresh `Runtime` with `IdentityAuthority`, `urls.runtime` patched, 11 settings
  copied by name into `override_settings`) and `client`.
- **External consumer:** `browser_fixture.py` is started by `frontend/tests/shell.spec.ts:45-53` with
  `.venv/bin/python -u <hard-coded path>`.

### `tests/engine/semantics/sem00f/`: pinned C202 populated-fixture loader and journey recipe

44 tests.

- Uses the public API of `engine.semantics.sem00f` (`load_fixture`, `REALM`, `registry.resolve`, `source.*`,
  `journey.journey_problems`).
- `conftest.py` `exec`s the pinned recipe `function_source` as an oracle, and decodes two packed formats from
  `docs/build/planning/v09/packets/SEM00F/`.
- `test_closure.py:81-88` scans `engine/**.py` for the literal strings `"semantics.sem00f"` and
  `"import sem00f"`.
- Of the Python test packages, this one is the most cleanly split by concern: source, registry, closure, journey.

### Top-level `tests/` and `tests/harness/`: tests of the test infrastructure

- `test_harness_config.py` checks that the CI image digest equals the one in `tests/conftest.py`, and checks
  action SHA pins and the exact `on:` block.
- `test_pg_teardown.py` unit-tests `tests/conftest.py`'s `pg_dsn` teardown through `__wrapped__` and a docker
  double, and `exec`s the `PROBE` string. Import styles are mixed: relative `.harness`, absolute `tests.harness`
  and `from tests import conftest`.
- `harness/anonymous_volume.py` is a script run only by `make test-pg-teardown` (`Makefile:43-44`), not by CI.
  It writes a temporary probe file named `test_mount.py`, with `PYTHONPATH=tests` and `-p conftest`, then
  checks with `docker inspect` that the container and volume are gone.

### `frontend/tests/`: workbench client unit tests, Playwright specs and browser helpers (one flat directory)

**Unit tests**, run with `node --test tests/*.test.ts` (a non-recursive shell glob):

- `client.test.ts` has 89 `test(` sites (about 105 tests at runtime) and no `describe`. It imports only public
  exports of `../src/client.ts` (`WorkbenchClient`, `ReadError`, `poll`, `PollRequest`, `Observation`).
- `response-lifetime.test.ts` (2 tests) and `transport-refusal.test.ts` (1 table test) cover the same module.
- There are no test-only exports. `fetch` is injected through the constructor, and timers use `t.mock.timers`.
- `client.test.ts:379-388` reads `docs/design/engine-phase2/E201-journeys.json` through `import.meta.url`.

**Playwright specs**, matched by `testMatch: "*.spec.ts"` (`playwright.config.ts:6`, `workers: 1`):

- **`shell.spec.ts`** (1604 lines; I read it all).
  - Declares one test-scoped `fixture`, which spawns `browser_fixture.py` (`:43-78`).
  - Helpers sit at the top and in the middle: `checkAccountTarget` `:80`, `enterPassword` `:104`,
    `followSignIn` `:116`, and `checkLineBreakRefusal` `:1312`.
  - It also declares test-only `window` globals (`:21-27`).
- **`response-body.spec.ts`** tests the harness helper `withResponseBody` against a local `node:http` server. It
  does not test product code.

**Browser helpers** (I read all six):

| file | export | what it actually is |
|---|---|---|
| `response-body.ts` | `withResponseBody(page, endpoint, kind, action)` | A CDP body-capture harness: about 320 lines in one function. Fetch bodies are streamed (`Network.streamResourceContent`); document and POST bodies are paused (`Fetch.getResponseBody`). It joins Playwright and CDP views by URL and status, and accepts a cancellation only when the JSON body is complete. |
| `registration-quiescence.ts` | `trackRegistrationReads(page, endpoint)` → `{started, nextRequest, quiesce, reveal}` | Counts registration GETs. It overrides `document.hidden` to stop the poll cadence, then restores it. |
| `reload-registration.ts` | `withReloadedRegistration(page, endpoint, reload)` | Selects the reloaded document's bootstrap registration GET, bound through Chromium loader IDs. |
| `registration-presentation.ts` | `checkRegistrationPresentation(page, endpoint, reads)` | Not a helper: a 7-case scenario with assertions (banner text per status and media type, `origin_rejected`, Problem bodies). |
| `registration-reload-race.ts` | `checkPreviousDocumentRefusal(page, endpoint, tracker)` | Not a helper: a whole race scenario (it holds a navigation, wakes the outgoing document, asserts via `test.info().attach`). It depends on `checkRegistrationPresentation`. |
| `signin-reflow.ts` | `checkSignInLayout(page, state, requestLabel?)` | Assertions on 320 px / 200 % reflow and request-ID containment. |

Import graph: `shell.spec.ts` imports all six helpers. `registration-presentation.ts` imports
`reload-registration.ts`, `response-body.ts` and the `registration-quiescence` type.
`registration-reload-race.ts` imports `registration-presentation.ts` and the `registration-quiescence` type.

---

## 3. Naming

### Directories

All candidate names are illustrative. The integrator owns the target tree.

| current | real responsibility | candidates | rationale |
|---|---|---|---|
| `tests/engine/data/data00f0/` | composed fixture-schema registry, JSON Schema validator, C202 case adapter | `tests/engine/schemas/validation/`, `tests/engine/schemas/fixture_cases/` | Should mirror whatever production name replaces `data00f0`. Today the tests mirror ticket packages, not production modules. |
| `tests/engine/data/data00f1/` | fixture corpus factory, reference resolution, A3 generation inputs | `tests/engine/fixtures/corpus/`, `fixture_factory/` | |
| `tests/engine/data/data00j0/` | pinned original schema registry | `tests/engine/schemas/registry/`, `contract_schemas/` | |
| `tests/engine/admin/admin01a1/` | workbench accounts, sessions, registration read, E201 catalog | `tests/engine/admin/workbench/{accounts,registration,catalog}/` | Should be split by feature. |
| `tests/engine/semantics/sem00f/` | populated C202 review-journey fixture | `tests/engine/semantics/c202_fixture/`, `review_journey_fixture/` | "C202" is a design-contract ID. It looks cryptic but is legitimate traceability vocabulary inside fixture data; it is not a package name. |
| `frontend/tests/` (flat) | unit tests, Playwright specs and browser helpers | `frontend/tests/unit/`, `frontend/tests/browser/`, `frontend/tests/browser/support/` | |

### Test files named after audit or repair rounds

They should be named by behaviour.

| current | what it actually tests | candidates |
|---|---|---|
| `data00f0/test_e1_repairs.py` (918 lines) | plain-JSON refusal (surrogates, cycles, depth, sharing, subclasses); build once under concurrency; member order; schema construction refusals; FUND04 differential; self-tests of `child_output` | `test_plain_json_instances.py`, `test_singleton_construction.py`, `test_member_order.py`, `test_construction_refusals.py`, `test_policy_validator_differential.py`, `test_child_output.py` |
| `data00f0/test_repair01c_second_audit.py` | adapter forgery; memoized `$ref` equals unmemoized; numeric limits; non-JSON differential | `test_adapter_forgery.py`, `test_ref_memo_equivalence.py`, `test_numeric_limits.py` |
| `data00f0/test_repair01c_recheck.py` | caller code mutating rows during evaluation; assignment identity; `ValidationIssue` value semantics; `$schema` refusal; memo key | `test_adapter_caller_isolation.py`, `test_assignment_identity.py`, `test_validation_issue.py`, `test_dialect_refusal.py` |
| `data00f0/test_repair01c_final_recheck.py` | validator and assignment provenance; read-once handles; report length | `test_report_provenance.py`, `test_read_once_inputs.py` |
| `data00f1/test_review.py`, `test_recheck.py`, `test_second_audit.py` | C202 registry trust; corpus seal; A3 inputs; handle immutability; inventory | `test_c202_resolution.py`, `test_corpus_seal.py`, `test_generation_inputs.py`, `test_handle_immutability.py`, `test_inventory.py` |
| `data00f1/test_adverse.py`; `data00j0/test_adverse.py` | build refusals; decisive seam checks (`test_1_…`–`test_6_…` mirror a companion row index) | `test_build_refusals.py`; `test_decisive_checks.py` (drop the numeric prefixes) |
| `data00j0/test_e1_repairs.py`, `test_second_audit.py` | nested roots; `$ref` targets; import guard; pointer parity; singleton; numeric bounds | `test_nested_roots.py`, `test_ref_targets.py`, `test_import_guard.py`, `test_pointer_parity.py`, `test_numeric_bounds.py` |
| `*/test_consumers.py`, `data00f1/test_ownership.py` | package import boundary and `__all__` | `test_import_boundaries.py`, `test_public_interface.py` |
| `*/test_companion.py` | pinned tables equal the planning packet and source bytes | `test_pins_match_sources.py` |
| `admin01a1/test_mount.py` | account-form transport, session rotation and revocation, plus shared helpers | `test_account_forms.py`, `test_session_lifecycle.py`; helpers go to a support module |
| `admin01a1/test_reader.py` (1095 lines) | registration read: mounted refusal order; `require_operation` predicate; per-chunk release re-check | `test_registration_read_refusals.py`, `test_operation_guard.py`, `test_registration_streaming_release.py` |
| `admin01a1/test_error_precedence.py`, `test_snapshot_and_terms.py` | loss of the current-authority snapshot; signup terms-reference validation (overlapping) | `test_current_authority_loss.py`, `test_signup_terms_reference.py` |
| `admin01a1/browser_fixture.py` | Playwright test-server process with a stdin control protocol | `workbench_test_server.py`; move it next to the browser tests or into a shared `testing/` support location |
| `frontend/tests/response-lifetime.test.ts`, `transport-refusal.test.ts` | `client.ts` body disposal; `ReadError.transportCode` mapping | `client.body-disposal.test.ts`, `client.transport-refusal.test.ts` (or files inside a split `client/` directory) |
| `frontend/tests/response-body.spec.ts` | self-test of the CDP capture harness | `browser/support/with-response-body.spec.ts` |
| `frontend/tests/shell.spec.ts` | the whole mounted workbench and account journey | split by feature (see APP-TESTS-09) |
| `registration-reload-race.ts` (exports `checkPreviousDocumentRefusal`), `reload-registration.ts` (exports `withReloadedRegistration`), `registration-quiescence.ts` (exports `trackRegistrationReads`) | file names do not match their exports and mix noun and verb styles | name each file after its export (`with-reloaded-registration.ts`, `registration-reads.ts`); move the two scenario modules into the spec that owns them |

### Fixtures, helpers and symbols

| current | real meaning | candidate |
|---|---|---|
| fixtures `companion` / `registry` | Mean different things in j0, f0 and f1. They stay distinct only because each conftest is per-directory, so merging directories would make them collide. | `j0_companion`, `fixture_corpus_companion`, `composed_registry` |
| `c202_fixture` (f1) vs `fixture` (f0) | the same SEM00F `PopulatedFixture`; f1 hard-codes `"synthetic-fixture"` and f0 uses `sem00f.REALM` | one shared `populated_c202_fixture` |
| admin fixture `mount` | yields a `Runtime` | `workbench_runtime` |
| admin fixture `reader` | yields `(provider, get)` | `registration_read` (named object) |
| production module `reader` aliased as `registration` and `production` in tests | three local names for one module | one name, after the production rename |
| `f0_*`, `j0_*`, `_fund04_corpus`, `FUND04_ONLY_ACCEPTS` | composed or pinned registry; policy-record corpus | follow production renames: `composed_registry`, `policy_record_corpus` |
| `active()`, `Fields`, `form`, `post` | sign in a verified owner; HTML form scraper; GET and POST helpers | `sign_in_owner`, `FormFields`, `fetch_form`, `post_form` |
| `Control`, `Provider`, `Witness`, `Scoped`, `_Fixture`, `_Without`, `_Swap`, `_Edit`, `_Answer` | fake release witness, discovery provider, C202 fixture and registries | `AlwaysAvailableWitness`, `FakeDiscoveryProvider`, `FakeC202Fixture`, ... in one support module |
| client.test helpers `settle` (two different meanings), `turn`, `barrier`, `summary`, `delayedResponse`, `pollPage`, `wire`, `json` | microtask flush, macrotask flush, deferred, terminal observation, Retry-After response, registration response, empty capability page, JSON response | `flushMicrotasks`, `flushMacrotasks`, `deferred`, `terminalObservation`, `responseWithRetryAfter`, `registrationResponse`, `emptyCapabilityPage`, `jsonResponse` |

Most **test function names already state invariants well**, for example
`test_a_subclassed_assignment_cannot_vouch_for_its_case`, `test_refusal_precedes_even_metadata_lookup` and
"password fields count complete characters without truncating input". Keep that convention.
The provenance noise is in file names, module docstrings and section comments (APP-TESTS-14).

---

## 4. Findings register

Severity: **major** materially harms navigation, maintainability or the correctness of a change, or blocks the
semantic layout. **minor** is local quality.

### APP-TESTS-01: major · naming/cohesion · tests are organized by review round, not behaviour

**Evidence [obs]**

About 65 % of data00f0 test lines sit in four round-named files: `test_e1_repairs.py`,
`test_repair01c_recheck.py`, `test_repair01c_second_audit.py` and `test_repair01c_final_recheck.py`.
Tests for one invariant are spread across them:

- Plain-JSON refusal appears in five files: `data00f0/test_validator.py:149-162,346-368`,
  `test_e1_repairs.py:92-231,734-892`, `test_repair01c_recheck.py:423-445` and
  `test_repair01c_second_audit.py:478-551,627-648`.
- Adapter forgery is spread over `test_adapter.py`, `test_e1_repairs.py:341-480`, the whole of
  `test_repair01c_recheck.py`, `second_audit:68-248` and the whole of `final_recheck`.

data00f1:

- Corpus-seal tests are in `test_a3.py:175`, `test_recheck.py:122`, `test_review.py:210` and
  `test_second_audit.py:99-180`.
- A3 tests are in five files.

data00j0:

- `$ref`-target tests are in `test_e1_repairs.py:85` and `test_second_audit.py:129-182`.

admin:

- Signup terms-reference validation is in `test_mount.py:125-175,358-372,558-594`,
  `test_account_disclosure.py:37-104`, `test_error_precedence.py:98-170` and `test_snapshot_and_terms.py:121-181`.
- Snapshot-loss matrices overlap: `test_error_precedence.py:19-95` vs `test_snapshot_and_terms.py:27-118`.

frontend:

- `response-lifetime.test.ts` and `transport-refusal.test.ts` are REPAIR01D increments to `client.ts` coverage
  that were put in separate files instead of with their behaviour.

**Consequence:** to find, or preserve, every test of one invariant, a reader needs to know the audit history. Each
new review round adds another file.

**Direction:** regroup by invariant or feature (§3 names) and mirror the production module boundaries once they are
renamed. Keep each original assertion, which matters for directive item 7.

**Consumers:** all test packages in this slice, and ADR-065 (it cites `client.test.ts` neighbours by position).

### APP-TESTS-02: major · dependency direction (tests) · test modules import other test modules

**Evidence [obs]**

- data00f0 has a four-level chain: `test_adapter` ← `test_e1_repairs.py:57` ← `test_repair01c_second_audit.py:45-46`
  ← `test_repair01c_recheck.py:43-52` and `test_repair01c_final_recheck.py:31-32`. Most of the imported names are
  private (`_row`, `_entry`, `_chain`, `_forged_body`, `_mutants`, `time_limit`).
- Nine admin modules import helpers from `test_mount.py`.
- The pytest fixture `reader` is imported from `test_reader.py` with `noqa: F401/F811` into two other modules
  (`test_error_precedence.py:15`, `test_snapshot_and_terms.py:13`). This re-registers the fixture in each importer.
- `test_escaped_password.py:14` imports from the server script `browser_fixture.py`.
- Conftest modules are imported as libraries (`from .conftest import ROOT, Rebuild, ...`).
- All of this depends on `--import-mode=importlib`, since there are no `__init__.py` files (`pyproject.toml:32`).

**Consequence:**

- Renaming or splitting one upstream test file breaks collection in up to nine others.
- Pytest-collected modules double as libraries.
- An "audit" file cannot be retired without unpicking the chain.

**Direction:**

- Put shared fakes, builders and constants in non-collected support modules (for example a `support.py` per test
  package, or a shared `tests/support/` package).
- Put fixtures in conftest.
- Do not import from a `test_*` module.

### APP-TESTS-03: major · dependency direction/placement · tests sit in the wrong area and reach across areas

**Evidence [obs]**

- `data00f0/test_e1_repairs.py:575` runs `from ...foundation.fund04.conftest import T1, World, ref`. That is
  another area's conftest.
- data00j0 tests exercise the higher DATA00F0 layer: `test_e1_repairs.py:145`, `test_second_audit.py:177`,
  `test_strictness.py:128` and `conftest.py:67 f0_companion`.
- The admin directory holds tests of the FUND03 identity authority that make no HTTP request:
  `test_acknowledgement_representation.py` (fund03 privates only), most of `test_owner_eligibility.py:327-610`,
  and `test_mount.py:418-512`.

**Consequence:**

- Someone changing `fund03.identity` will not find these tests.
- A refactor of a lower package breaks tests filed under a higher one.
- A target layout that mirrors production would misfile these tests.

**Direction:**

- Move tests that drive only the authority to the identity test area.
- Move tests that compose the J0 and F0 registries to the composing package or an integration suite.
- Move the `World` builder to shared support.

### APP-TESTS-04: major · API boundary · tests are coupled to private production internals

**Evidence [obs]**

About 60 private production names are touched across the slice (§2 lists them by package). Examples:

- `data00j0/test_e1_repairs.py:352-363` resets the process singleton, then restores it with
  `module._j0 = registry`.
- `data00f0/test_e1_repairs.py:326-338` writes `_f0` and `_f0_validator`.
- `test_repair01c_final_recheck.py:344` monkeypatches `adapter_module.copy`. That works only while the
  production module does `import copy` at module level.
- `test_owner_eligibility.py:42` patches `identity._Credential.__setattr__` for the whole class.
- `browser_fixture.py:18` imports `fund03.identity._public_result_supported`.
- Constants are patched through the importing module's name (`factory.SOURCE_DOCUMENTS`, which factory imports
  from `.sources`; `a3.A3_BINDING`).

**Consequence:** a behaviour-preserving module split, which is exactly what CODEORG's corrective tickets will do,
breaks or silently weakens these tests. A patch on the old name may no longer intercept anything.

**Direction [judg]:**

- Treat the current patch targets as part of the move inventory (§6).
- Over time, add explicit seams (constructor or keyword injection, a documented `testing` helper) for the
  decisiveness probes. Several of these are intentional "prove the check is decisive" mutants, so the intent is
  legitimate; only the seam is ad hoc.

### APP-TESTS-05: major · sole-owner reuse/duplication · test support is copied across sibling packages

**Evidence [obs]**

- **Companion decoders:** three independent ones (`data00f0/conftest.py:32`, `data00f1/conftest.py:29`,
  `data00j0/conftest.py:29`). data00f0's says its independence is deliberate (`conftest.py:6-8`). The other two are
  near copies.
- **Repository root:** `ROOT = parents[4]` appears in at least six files.
- **Fake C202 fixtures:** `_Fixture` three times in data00f1; `FakeFixture` and the "forge both views" variants
  four times in data00f0.
- **Small helpers:** `_synthetic` three times and `_digest` twice in data00f0; the `(*xs[:i], x, *xs[i+1:])`
  splice at least 11 times.
- **The D202 `SchemaDocument` pin** twice (`data00j0/test_registry.py:160`, `test_strictness.py:135`).
- **Admin fakes:** `Control`/`Provider` in `browser_fixture.py:21-75` duplicate `Witness`/`Scoped` in
  `test_reader.py:21-52`. Both build `GrantScope` with 12 positional arguments and `Evidence` with 9.
- **Release-boundary scaffolding** (wrap `RegistrationRead.response` or set `LIMITS.release_chunk_bytes=64`) is
  rewritten about 11 times (`test_reader.py:442-1084`, `test_error_precedence.py:25-35`,
  `test_snapshot_and_terms.py:31-66`, `test_escaped_password.py:191`).
- **Frontend fakes:**
  - `client.test.ts` hand-builds the visibility fake 13 times despite `pollDocument()`.
  - It writes 8 inline Problem literals despite `dependencyProblem`, and 37 `stage: "O208"` binding literals
    despite `pollBinding`.
  - It hand-builds 11 stalled `ReadableStream` bodies, plus 3 in `response-lifetime.test.ts`.

**Consequence:**

- One contract change (for example a new `GrantScope` field) needs N edits.
- Positional 12-argument constructors break silently when fields are reordered.

**Direction:** one support module per test area, plus a cross-area `tests/support/` for genuinely shared builders.
Use keyword arguments for record construction. Use one `client-fakes.ts` for the frontend unit tests.

### APP-TESTS-06: major · tooling/invariants · guards that depend on renames pass vacuously after a move

**Evidence [obs]**

- `sem00f/test_closure.py:81-88` asserts that no engine file contains `"semantics.sem00f"` or `"import sem00f"`.
  After a rename, the check finds nothing and passes trivially.
- `data00f0/test_consumers.py:16-32` has the same literal-substring pattern.
- `data00j0/test_consumers.py:57-61` bans the substrings `"socket"` and `"requests"`.
- `data00f1/test_ownership.py:24-34` asserts the exact six file names. It and the data00j0 and data00f0 boundary
  tests use non-recursive `glob("*.py")`, so a package split into subpackages silently drops out of coverage.
- Subprocess child code embeds module paths as strings:
  - `data00f0/test_repair01c_second_audit.py:260` (`tests.engine.data.data00f0.test_adapter`)
  - `data00f0/test_e1_repairs.py:239-257`
  - `data00j0/test_e1_repairs.py:161-197,307-336` (`SEM00F_IMPORT_FORMS`, `engine.data.data00j0.registry`)
  - `data00j0/test_second_audit.py:82-103`
- On the frontend, `package.json` `node --test tests/*.test.ts` is a non-recursive shell glob.

**Consequence:**

- The rename this review exists to recommend would turn several ownership and boundary guards into no-ops without
  any test failing.
- String module paths are invisible to ruff, mypy and IDE refactors.

**Direction:**

- Derive forbidden names from module objects (`sem00f.__name__`).
- Walk with `rglob` and assert a non-empty file set.
- Prefer AST import scanning (as `test_ownership` already does) over substring bans.
- Build child-process code from `module.__name__`.
- Make each move ticket's acceptance test list every such string (§6).

### APP-TESTS-07: major · documentation/dependency direction · test oracles live in planning docs

**Evidence [obs]**

- `admin01a1/test_catalog.py:12-20` inserts `docs/build/planning/v09/admin01a-split` into `sys.path` and imports
  the 849-line `registry_inputs`. It is then cached in `sys.modules` under a generic name.
- The sem00f and data conftests decode `docs/build/planning/v09/packets/<TICKET>/*`.
- `data00j0/test_sources.py:55-56` reads byte-pinned FUND01 SQL by path string.

**Consequence:** archiving or renaming planning folders, or relocating byte-pinned SQL during the reorg, breaks
tests in ways unrelated to the code under test. Executable test logic sits in an unlinted, untyped docs folder.

**Direction [judg]:**

- Treat packet paths as pinned evidence: leave them where they are and centralize the lookups in one helper.
- Move the executable oracle into test support, or record it as a pinned dependency with a single loader.
- Read the SQL through the existing production loaders (`load_base()` etc.) instead of by path.

### APP-TESTS-08: major · frontend structure/cross-language coupling · the Playwright server is a misnamed Python test module reached by path

**Evidence [obs]**

- `shell.spec.ts:45-53` spawns `resolve("..")/.venv/bin/python -u tests/engine/admin/admin01a1/browser_fixture.py`.
  `resolve("..")` depends on the process cwd being `frontend/`.
- The protocol is stringly typed. There are 10 `op` strings (`browser_fixture.py:141-191`: `delivery`,
  `render_ack`, `enable`, `expire_registration`, `hide_capabilities`, `deny_registration`, `stall_refusal`,
  `release_refusal`, `peer_closed`, `disable`), and the reply type is a bag of optional fields (`FixtureReply`,
  `shell.spec.ts:29-37`).
- The server is also imported as a library by a pytest module (`test_escaped_password.py:14`).
- It sets `DJANGO_SETTINGS_MODULE` and `ENARGEIA_WORKBENCH_PORT` itself (`:128,131`).

**Consequence:**

- Renaming `tests/engine/admin/admin01a1/` breaks the browser suite with no Python-side signal.
- Nobody browsing the Python tests would guess the file is a server.
- Adding a command means editing two languages with no shared schema.

**Direction:**

- Rename the server to something like `workbench_test_server.py`.
- Put it in a support location that both suites reference through one constant, or a `make`/env variable.
- Give the protocol a typed TS union of commands and replies that mirrors a Python enum.
- Share the fakes with the pytest suite (APP-TESTS-05).

### APP-TESTS-09: major · test readability/isolation · `shell.spec.ts` packs about 30 behaviours into one parameterized test

**Evidence [obs]**

`shell.spec.ts:126-1031` is a single test body of about 905 lines, run for 4 "journeys". Two booleans control it:
`same` and `unicode` (`:132-133`). It has conditional blocks at `:165`, `:441`, `:527`, `:760`, `:802`,
`:804 (!unicode)`, `:873-888`, `:899` and `:934-1024`. In sequence it covers:

- Accounts and sessions:
  - signup with keyboard show/hide;
  - verification;
  - sign-in refused before a password is set;
  - recovery;
  - sign-in;
  - cookie flags.
- Registration read:
  - the CSRF direct API, 503 then 200;
  - registration reload;
  - CSP and cache headers.
- UI, accessibility and budget:
  - command palette;
  - reflow at 320 px;
  - axe;
  - a gzip bundle budget of 153600 bytes (`:360`);
  - 200 % zoom;
  - no-JS fallback navigation.
- Poll state:
  - visibility-refresh selection reset;
  - two epoch changes.
- Session-ending and refusal flows:
  - cross-context reset ends the session;
  - mounted body equality;
  - stalled refusal;
  - pagehide cleanup inside the refusal notification;
  - referrer refusal;
  - restricted access;
  - the 7-case presentation matrix;
  - previous-document race;
  - expiry 404;
  - connection loss;
  - disable;
  - step-up with a stale token.
- Sign-out:
  - sign-out of a sibling tab;
  - retry layout.

Other observations:

- The four titles name scenarios ("same browser account lifecycle"), not invariants.
- Helpers are defined at the top and mid-file (`checkLineBreakRefusal` at `:1312`).
- Timeouts are raised to 120 s (`:136`).
- By contrast, the later tests (`:1212-1604`) are focused and well named.

**Consequence:**

- The first failure hides every later check.
- A failure's title does not say which invariant broke.
- Reading or changing one behaviour (for example the bundle budget) means navigating a 900-line closure with
  shared mutable state (`chosen`, `holderReads`, `permitted`).
- The `same`/`unicode` matrix makes it unclear which journeys actually check which behaviour (for example the
  presentation matrix runs only for `same && !unicode`).

**Direction [judg]:**

- Split by feature: account lifecycle; registration status presentation; poll and refresh races; session end and
  step-up; layout, accessibility and budget; no-JS fallback.
- Use a shared signed-in-owner fixture (a Playwright `test.extend` fixture that runs signup, verify, set-password
  and sign-in) so each test starts from the state it needs.
- Keep the cross-browser holder journeys as small end-to-end tests.

**Invariants to preserve:** every assertion and its ordering preconditions. The ADR-065/067 quiescence rules matter
when a check depends on a document having no read in flight.

### APP-TESTS-10: major · frontend structure · browser-helper architecture

**Evidence [obs]**

1. **Two "helpers" are scenarios.** `registration-presentation.ts` (assertions on 7 status and media-type cases)
   and `registration-reload-race.ts` (a whole race with `test.info().attach`) hold test logic and expected UI
   strings, yet live outside any spec. `shell.spec.ts:806-807` calls them only for `same && !unicode`.
2. **File names do not match exports** (see §3). Naming is mixed: noun-first (`registration-quiescence`),
   verb-first (`reload-registration`) and topic (`signin-reflow`).
3. **Hidden coupling through `document.hidden`.**
   - `registration-quiescence.ts:46` and `registration-presentation.ts:16` both define the property.
   - `registration-quiescence.ts:63` and `registration-reload-race.ts:28` both delete it.
   - `registration-reload-race.ts:26-27` relies on the presentation check's init script having hidden the
     documents, and only a comment says so.
   - `quiesce`/`reveal` must be called in a correct order, but the type system does not enforce it.
4. **The registration-GET predicate is repeated about six times:** `url === endpoint && GET && fetch && mainFrame`
   at `registration-quiescence.ts:11-15`, `reload-registration.ts:26-30`, `registration-reload-race.ts:56-60`,
   `shell.spec.ts:603-608` and `:1049-1055`, and `response-body.ts:38-45`.
5. **The CDP plumbing is repeated in three helpers:** open a session, run `Page.getFrameTree` to get the frame id
   and to "drain events", and bind loader IDs. See `response-body.ts:31,106,273`, `reload-registration.ts:17,36,67`
   and `registration-reload-race.ts:34,82`.
6. **`withResponseBody` is one function of about 320 lines** (`response-body.ts:15-335`). It holds two capture
   strategies chosen by `kind` (fetch → streamed at request time; navigation/submission → paused at response time),
   about ten closures and five correlation collections. [judg] It works and its failure messages are good: they
   carry an ordering log (`:318`). But the two strategies and the provenance join are separable units.
7. **Rationale lives in ADR numbers, not in tests.** Comments cite ADR-063 to ADR-068 as the rationale for timing
   rules, so a reader needs six ADRs to understand why the helpers do what they do.

**Consequence:** this is the most fragile code in the slice, and it was produced through three repair tickets
(REPAIR01B–D). Without a single owner for "observe registration reads" and "CDP document binding", the next
race fix will add a seventh variant.

**Direction:**

- Make one `browser/support/registration.ts` the owner of the predicate, the read tracker, the hidden-document
  control (with an explicit state machine or `using`/disposable scope) and reload selection.
- Make one `cdp.ts` the owner of session/frame/drain/loader-ID binding.
- Keep `withResponseBody` as its own module, split into a streamed strategy and a paused strategy.
- Move the two scenario modules into the spec files that own them.
- State each timing invariant in the code comment; the ADR number can stay as a trailing reference.

### APP-TESTS-11: major · large mixed-responsibility file · `client.test.ts` (4,301 lines) has no grouping

**Evidence [obs]**

- 89 `test(` sites, no `describe`, in accretion order.
- Related tests are scattered:
  - strict JSON at `:57` and `:428`;
  - pure poll timing at `:109/:119/:303`, interleaved with registration tests;
  - Problem mapping at `:175`, `:351` and `:1007`.
- Helpers are defined mid-file at first use (`:865`, `:1580`, `:1866`, `:2054-2071`, `:3005`, `:3205-3218`), so
  earlier tests rebuild the same fakes by hand (APP-TESTS-05).
- `settle` has two meanings: a two-microtask flush at `:139-142` and a five-`setImmediate` flush at `:865`.
  `turn` (`:2062`) is a third flush variant.
- Helper D's behaviour map (start lines):

  | behaviour | test start lines |
  |---|---|
  | request and transport | 27 |
  | decoding and validation | 57, 228, 246, 336, 378, 428, 1207, 1232 |
  | binding, epoch and authority | 442, 497, 523, 546, 739, 757, 1048, 1086, 1374, 1456 |
  | refusal mapping | 175, 351, 1007, 1104, 1185 |
  | body disposal | 615, 1295, 1409, 1514, 1725, 3456 |
  | reset and retired reads | 85, 684, 708, 906–983 |
  | coalescing and immutability | 589, 1975, 2142, 2770, 4058 |
  | pure poll scheduling | 109, 119, 303, 2265 |
  | request ownership | 1609–2052, 2073–2533 |
  | Retry-After | 2574, 2958–3588 |
  | visible-refresh sharing | 2692, 2826, 2875, 3590–4301 |

**Consequence:** nobody can find all the coverage for one behaviour of `client.ts`. When `client.ts` itself is
split, which the app-src audit is likely to propose, the tests cannot follow its module boundaries. ADR-065 cites
neighbouring tests by position in this file.

**Direction:** split along the map above into files (or `describe` blocks) that mirror the future `client`
modules. Extract `client-fakes.ts` first. Name each flush helper by what it does before merging, so timing does not
change silently. Add a dated ADR note rather than editing ADR-065.

**Positive [obs]:**

- No test-only exports are imported.
- `fetch` is injected.
- Fake timers use `t.mock.timers`, which resets per test.
- The two `t.mock.method(globalThis,"setTimeout")` uses (`:3711`, `:3856`) are restored.

### APP-TESTS-12: major · tooling consistency/frontend structure · one flat `frontend/tests/` with discovery by filename suffix

**Evidence [obs]**

- The directory holds three unit-test files (node:test), two Playwright specs and six helper modules.
- Unit discovery is `node --test tests/*.test.ts` (`package.json:13`, a non-recursive shell glob).
- Playwright discovery is `testDir: "tests", testMatch: "*.spec.ts"` (`playwright.config.ts:5-6`).
- Helpers stay out of both runners only because they match neither suffix.
- `response-body.spec.ts` tests a harness helper but sits beside the product specs, and it repeats a local
  `node:http` server setup three times (`:17-36`, `:134-148`, `:278-304`).

**Consequence:**

- Renaming one file can silently move it between runners, or out of both.
- Moving unit tests into subdirectories drops them from `make test` without any failure.
- Nobody can tell from the tree which files are product tests, harness tests or helpers.

**Direction:**

- Use `tests/unit/`, `tests/browser/` and `tests/browser/support/`, with a recursive unit glob
  (`node --test 'tests/unit/**/*.test.ts'`) and Playwright `testDir: "tests/browser"`.
- Add a guard test or CI step that asserts the number of discovered tests is non-zero for each runner.

### APP-TESTS-13: minor · duplication/readability · account flows are re-scripted in `shell.spec.ts`

**Evidence [obs]**

The signup → verify → recover/set-password → sign-in sequence is written out four times:

- `:163-247`;
- `:532-558` (recovery);
- `:1076-1128`, with a local `setPassword` at `:1095-1119`;
- `:1496-1538`.

Other repetition in the same file:

- `fixture.origin + "/workbench/registration"` is built 14 times.
- The literal `"Current registration checked."` appears 17 times across the spec files.
- Dispatching `visibilitychange` is inlined 8 times.

**Direction:** add an `accountFlows` helper or Playwright fixture (`createOwner`, `setPassword`, `signIn`) and
route constants. [judg] Asserting user-visible strings literally is right for black-box browser tests. Gathering
them in a `messages` constant used by the specs only reduces duplication across specs; it should not be imported
from `src/`.

### APP-TESTS-14: minor · documentation · docstrings and comments narrate provenance instead of invariants

**Evidence [obs]**

- Section headers and docstrings such as "On 1145c35c … passed was True", "Survivor V9", "kills M24",
  "Finding 1", "N1–N5", "E1-02-001" (data00f0, data00f1).
- "fails on the tree at c7d52700" (`data00j0/test_second_audit.py:6`).
- "REPAIR01D deliverable 5 row 8" (`test_reader.py:1014`).
- Assertions annotated "ADR-028 (changed assertion)" (`data00f0/test_adapter.py:365,407-410`).
- Problem strings that contain "(ADR-028)" (`second_audit:494,514`).
- Ticket IDs in two TS test titles: `transport-refusal.test.ts:5` ("FUND03") and `client.test.ts:378` ("E201").

Test function names are mostly good (see §3).

**Direction:** first sentence states the invariant; IDs come last as references (`See ADR-028.`); commit hashes
go to the commit message or ledger. Exact problem strings that contain ADR IDs are production behaviour, so do not
change them in a test-only ticket.

### APP-TESTS-15: minor · mutable state/side effects · process-global state changed in tests

**Evidence [obs]**

- A SIGALRM-based `time_limit` that only works on POSIX and on the main thread (`data00f0/test_e1_repairs.py:64-77`).
- `sys.set_int_max_str_digits` toggled (`second_audit:531-538`), and an assertion that the limit is `4300`, the
  interpreter default (`:486`).
- `subprocess.Popen` monkeypatched globally, and a test calling another test function directly
  (`second_audit:670-685`).
- Class-wide `__setattr__` patches (`test_owner_eligibility.py:42,78`) and `Path.write_text`
  (`test_pg_teardown.py:116`).
- `os.environ.setdefault` for Django settings (`admin01a1/conftest.py:25`), and `T0` taken from the wall clock at
  import time (`:19`).
- `FixtureCorpus.passed` patched on the class while the corpus is session-scoped.
- Mutable module-level fixtures in `client.test.ts` (`wire`, `pollBinding`, `dependencyProblem`).
- Inconsistent teardown: the first ~18 client tests never dispose, and `:119`, `:175`, `:303` call `stop()` outside
  any `finally`.

**Consequence:** order-sensitivity and blocks on parallel runs (`pytest-xdist`, Playwright `workers > 1`).

**Direction:** use monkeypatch or contextmanager scopes everywhere, freeze or factory-build fixtures, and use one
teardown idiom.

### APP-TESTS-16: minor · tooling · test code is outside the type and lint gates

**Evidence [obs]**

- mypy runs on `engine/` only (`pyproject.toml:47`), so about 15k lines of Python test code are untyped.
- ESLint uses only `recommended` plus `no-explicit-any` (`eslint.config.js`). There are no type-aware rules such
  as `no-floating-promises`, yet the browser helpers and `client.test.ts` are heavily async and contain deliberate
  `void` promises.
- `eslint src tests` does not lint `playwright.config.ts`.

**Direction [judg]:** add a non-strict mypy pass over `tests/` (or at least over the support modules), and add
type-aware floating-promise rules for `frontend/tests`.

### APP-TESTS-17: minor · layout · harness tests and the harness script are scattered

**Evidence [obs]**

- `tests/test_harness_config.py` and `tests/test_pg_teardown.py` test the infrastructure under `tests/harness/`
  but sit at the top level.
- `anonymous_volume.py` is a CLI script under `tests/` that writes a temporary file named `test_mount.py`, the
  same name as an admin test module.
- Import styles are mixed (`test_pg_teardown.py:62` relative; `:81-82` absolute and `from tests import conftest`).
- Root-finding varies: `parents[2]`, `parents[1]` and `request.config.rootpath`.
- `PROBE` is code held in a string and run with `exec`.

**Direction:** collect the harness tests in `tests/harness/`, rename the probe file, and use one root-finding idiom
(`request.config.rootpath`, which `test_pg_teardown.py:16` already uses).

### APP-TESTS-18: minor · test placement · self-tests of support code are inside domain test files

**Evidence [obs]**

- `data00f0/test_e1_repairs.py:794-806,895-918` test `child_output.output_after_ready`. These are unmarked and
  cost about 10 s of sleeps.
- `response-body.spec.ts` tests the CDP harness (APP-TESTS-12).

**Direction:** put each helper's self-test next to the helper (for example `support/test_child_output.py`).

### APP-TESTS-19: minor · readability · oversized case tables and hand-rolled loops

**Evidence [obs]**

- `data00f1/test_adverse.py:197-221` runs eight unrelated inventory mutations in one test.
- `data00f1/test_second_audit.py:135-173` loops over a dict instead of parametrizing.
- Lambda `__setitem__` parametrize tables (`test_a3.py:199-261`) and the data00j0 `DECISIVE` table
  (`test_adverse.py:266-309`) are hard to read.
- `_unplain_assignments` is zipped with a separate id list (`data00f0/test_repair01c_recheck.py:607-616`), which is
  fragile to reordering.
- `client.test.ts` case loops have no per-case message (`:1232` three nested loops, `:442`, `:1007`, `:1104`).
- `test_fund04_is_never_more_permissive_than_f0_validator` runs more than 1,000 checks in one test.

**Direction:** use `pytest.param(..., id=...)` and named case objects; use `t.test` subtests or loop-generated
titles in TS.

### APP-TESTS-20: minor · naming · fixture names collide in meaning, and a module has three local aliases

**Evidence [obs]**

- `companion` and `registry` mean different things in j0, f0 and f1 (§3).
- `c202_fixture` and `fixture` are the same object.
- `mount` yields a `Runtime`.
- `reader` is both a fixture and a production module, aliased as `registration` (`test_error_precedence.py:10`)
  and as `production` (`test_reader.py:284`).
- Single-letter locals (`a`, `p`, `c`, `d`).

**Consequence:** merging or renaming test directories (APP-TESTS-01) will cause fixture shadowing.

**Direction:** use qualified fixture names before the directories are moved.

### APP-TESTS-21: minor · contract coupling · wire identities are hard-coded instead of imported from the generated binding

**Evidence [obs]**

- `client.test.ts` uses `"arch_c01_4"` 14 times, `"/workbench/registration"` 18 times, the literal URL
  `/v1/engine/capabilities?…` (`:34`), and the cadence constants 2000/10000/30000/60000 duplicated from
  `client.ts:1142-1145`.
- `registration-presentation.ts:79-89` writes out a Problem literal instead of using `satisfies Problem` from
  `src/wire.generated.ts:29`.
- `shell.spec.ts:271-279` types registration items ad hoc.

**Direction:** import `capabilityRead` and the `Problem` type from `wire.generated.ts`. Consider exporting the
cadence constants and `ReadOperation` (`client.ts:514`).

### APP-TESTS-22: minor · observation for the app-src auditor · three pointer and typed-value implementations, each tested separately

**Evidence [obs]**

- The three implementations: `data00f1.sources.resolve_pointer`/`typed_problems`,
  `data00j0.pointer.resolve_pointer`/`value_problems`, and `sem00f.source.*`.
- Their tests overlap: leading zeros at `data00f1/test_second_audit.py:501` and `data00j0/test_strictness.py:107`;
  float strictness at `data00f1/test_adverse.py:414`.
- A differential at `data00j0/test_e1_repairs.py:222,261-302` comments "accepted duplication".

**Direction:** whichever disposition the integrator picks (one shared owner, or deliberate independent oracles),
the test layout should state it. Independent oracles keep a differential test; a shared owner gets one test suite.

---

## 5. Navigation exercises

| task | path today | what it takes today |
|---|---|---|
| Find every test that `f0_validator` refuses non-plain JSON (cycles, surrogates, subclasses) | `tests/engine/data/data00f0/` → `test_validator.py`, `test_e1_repairs.py`, `test_repair01c_recheck.py`, `test_repair01c_second_audit.py` | You must know that `data00f0` = validator (AGENTS.md), then grep five files, because the round names say nothing about the behaviour. About 10 minutes with history knowledge. |
| Find the matching test for `engine/data/data00f1/a3.py` | `tests/engine/data/data00f1/test_a3.py`, plus A3 cases in `test_recheck.py:152`, `test_review.py:250,311`, `test_second_audit.py:183-563` | The obvious file covers only part of it. |
| Find the tests for session revocation and owner eligibility | `tests/engine/admin/admin01a1/test_mount.py` and `test_owner_eligibility.py`, while the identity authority itself is in `engine/foundation/fund03/identity.py` (tests partly under `tests/engine/foundation/fund03`) | You need two cryptic directories, and the tests are split by ticket rather than by component. |
| Find the server the Playwright suite runs against | `frontend/tests/shell.spec.ts:50` → `tests/engine/admin/admin01a1/browser_fixture.py` | Not discoverable from the Python tree or from its name. You have to read the spec's fixture. |
| Find which tests cover `client.ts` Retry-After/backoff | `frontend/tests/client.test.ts:2574, 2958-3588` | No `describe` and no separate file; grep for "Retry-After". |
| Add a browser test for a new registration banner state | `registration-presentation.ts:90-113` (its case table), or a new block inside the `shell.spec.ts` journey | You need the quiescence and reload rules (ADR-064/065/067/068) and the hidden-document coupling across three helpers. |
| Find where `tests/conftest.py`'s image digest is guarded | `tests/test_harness_config.py` (top level, not `tests/harness/`) | Medium. |

---

## 6. Invariants a move must preserve

**Discovery and runner hooks**

- `pyproject.toml`: `testpaths=["tests"]`, `--import-mode=importlib`, the `pg` marker. Every relative and
  test-to-test import, and every `from .conftest import …`, depends on importlib mode while there are no
  `__init__.py` files.
- `package.json` `test:unit` = `node --test tests/*.test.ts` (non-recursive). `playwright.config.ts`: `testDir`,
  `testMatch: "*.spec.ts"`, `workers: 1`. Helpers must match neither suffix.
- `tsconfig.json` `include`, `eslint src tests`, and Prettier `src tests` (`Makefile:22`) must still cover any new
  directories.
- `Makefile`: `test`, `test-offline`, `test-browser`, and `test-pg-teardown` (runs `tests/harness/anonymous_volume.py`).
  CI runs `make setup/lint/test`.
- AGENTS.md command text names `make test-pg-teardown`.

**Cross-suite and cross-language paths**

- `frontend/tests/shell.spec.ts:45-53`: `resolve("..")` with cwd = `frontend/`, `.venv/bin/python`,
  `tests/engine/admin/admin01a1/browser_fixture.py`.
- `browser_fixture.py` stdout handshake: the first line is `{"origin": ...}`, then one JSON reply per command. The
  10 `op` names must stay in sync with the TS callers.
- `client.test.ts:380-388`: `new URL("../../docs/design/engine-phase2/E201-journeys.json", import.meta.url)`
  depends on directory depth.
- Relative imports with `.ts` extensions (`allowImportingTsExtensions`). `response-body.ts` is imported by
  `shell.spec.ts`, `registration-presentation.ts` and `response-body.spec.ts`.

**Module-path strings (invisible to refactoring tools)**

- `"engine.admin.admin01a1.settings"` (`admin01a1/conftest.py:25`, `browser_fixture.py:128`, production
  `__main__.py:16`); `python -m engine.admin.admin01a1` (Makefile `workbench`).
- `tests.engine.data.data00f0.test_adapter` (`data00f0/test_repair01c_second_audit.py:260`); child code in
  `data00f0/test_e1_repairs.py:239-257` and `data00j0/test_e1_repairs.py:307-336`; `data00j0/test_second_audit.py:82-103`
  (`_HANG_PROBE` embeds `engine.data.data00j0.sources.REPO_ROOT`).
- `SEM00F_MODULE` and `SEM00F_IMPORT_FORMS` (`data00j0/test_e1_repairs.py:161-197`); `FORBIDDEN_IMPORTS`
  (`data00f1/test_ownership.py:12`); the exact file-name set (`data00f1/test_ownership.py:27-34`);
  `sem00f/test_closure.py:45-50,66-88` (including `"source.py"` exemption at `:49`); `data00f0/test_consumers.py:16-32`;
  `data00j0/test_consumers.py:57-61`. **These must be updated and made rename-proof, not merely kept green
  (APP-TESTS-06).**

**Monkeypatch and private targets that must still intercept after a split**

- data00f0:
  - `data00f0.registry.{j0_registry, f0_registry, _f0, _reset_for_tests}`
  - `data00f0.validator.{SchemaValidator, f0_validator, _f0_validator, _META, internal_uri, _dialect_problems, _REF_MEMO, _Engine}`
  - `SchemaValidator._projected`
  - `data00f0.adapter.copy`
- data00j0:
  - `data00j0.registry.{shape_problems, value_problems, _j0, _BUILD, _reset_for_tests}`
  - `data00j0.sources.{digest_problems, identity_problems}`
  - `SchemaRegistry.closure_problems`
- data00f1:
  - `data00f1.factory.{SOURCE_DOCUMENTS, F0_DOCUMENTS, EXPECTED_UNRESOLVED, _SEALED, _seal_content}`
  - `data00f1.a3.{A3_BINDING, CONSUMED_FIELDS, _own_resolver, _pinned_documents}`
  - `data00f1.resolution.verify_fixture_identity`
  - `FixtureCorpus.passed`
- foundation:
  - `fund04.schemas._date_time`
  - `fund03.identity.{_Credential, _hash, _sole_membership, _consume, _public_result_supported, ...}`
- admin:
  - `admin01a1.urls.runtime`
  - `accounts._operation`
  - `RegistrationRead.response`
  - `LIMITS.release_chunk_bytes`

**Identity-sensitive assertions (`is`)**

- `f0_registry() is f0_registry()`; `f0_validator().registry is f0_registry()`; J0 entries are the same objects
  inside the composed registry; `j0_registry() is registry` (session fixture, plus the manual `_j0` restore);
  `require(...) is entry`.
- `outcome.assignment is PINNED`; `corpus.passed` only for the sealed object (the `_SEALED` WeakKeyDictionary);
  `CORPUS` spec objects are the pinned instances; `copy`/`deepcopy` of the registry return it unchanged;
  `type(x) is dict` checks.
- A move must keep exactly one instance of each singleton module. With importlib mode and absolute/relative double
  imports, a renamed module imported under two names would split the singleton.

**Pins and counts asserted (business content, not to be restyled)**

- data00f0: 180/114/66/110/83 counts, `FUND04_ONLY_ACCEPTS` 117/117, the `C202_MEMBER_ORDER` digest, the D202
  SHA-256 equal to the effective-index and closure rows.
- data00f1: 30 records, 193 references, 28 unresolved, the A3 closure 71 (51/11/9), `_SEAM_FILES` SHA-256s
  (`test_corpus.py:247-257`), `KEY_ORDER_RELAXED`.
- data00j0: D202 SHA `7e60c48c…` (twice), split 68/27/13/6, the C202 hash prefixes `6ae3e371`/`b6b6855f`.
- sem00f: `C202_SOURCE` path, SHA and selectors; `realm="synthetic-fixture"`; `interface_audit["ticket"] == "SEM00F"`.
- frontend: the gzip bundle budget 153600 (`shell.spec.ts:360`); exact UI strings; exact error regexes in
  `response-body.spec.ts`; transport codes `fetch_metadata_required` and `csrf_rejected`.

**Repository-relative data paths**

- Depth-counted roots: `parents[4]` in the admin, data and sem00f conftests and tests; `parents[2]`/`parents[1]` in
  the harness; production `sem00f.source.REPO_ROOT = parents[3]`. Any directory depth change must update all of
  them, or better, replace them with one root helper.
- `docs/build/planning/v09/packets/{DATA00F0,DATA00F1,DATA00J0,SEM00F}/*`, `effective-index.json`,
  `operation-owners.json`, `admin01a-split/registry_inputs.py`, `docs/design/engine-phase2/*.json`,
  `docs/design/platform_v0_5/*`, and the FUND01 SQL paths. Planning-packet directory names are historical
  evidence IDs and should not be renamed as part of a code reorganization.

**Fixture names relied on across modules**

- admin: `mount`, `client`, and `reader` (imported into two modules).
- data00f0: `companion`, `registry`, `validator`, `fixture`, `report`.
- data00f1: `companion`, `c202_fixture`, `corpus`, `source_bytes`, `rebuild`.
- data00j0: `companion`, `f0_companion`, `registry`, `originals`.
- sem00f: `raw`, `document`, `loaded`, `journey`, `recipe`, `packet_root`, `interface_audit`.
- shared: `pg_cluster`, `storage_db`.
- Data-area names collide if the directories are merged (APP-TESTS-20).

**ADRs that cite test locations**

ADR-037, ADR-040 and ADR-065 cite `frontend/tests/client.test.ts` tests by description or position. Amend them by
dated note; never rewrite them.

---

## 7. What I could not verify or did not read

- **Helper-agent coverage.** Four helper agents read 49 of the 63 slice files (§1). I verified a sample of their
  citations, not every line reference. Their per-file test counts and line numbers come from their reads.
- **Not run.** No tests were run, so pass/fail, runtimes (for example the ~10 s `child_output` self-tests and the
  60 s/120 s subprocess tests) and the `importlib`-mode behaviour are inferred from configuration and code, not
  observed. I also did not verify whether Playwright's string `testMatch` matches recursively.
- **Outside the slice.** `tests/conftest.py` and `tests/engine/foundation/**` belong to another auditor; I only
  listed their fixture names and the cross-imports into this slice. `frontend/src/**` (except the
  `wire.generated.ts` exports and the `index.tsx` status strings) and production modules beyond the interfaces the
  tests touch were not reviewed.
- **Oracle module.** `docs/build/planning/v09/admin01a-split/registry_inputs.py` was not read beyond its function
  list.
