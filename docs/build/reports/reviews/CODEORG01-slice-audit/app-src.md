# CODEORG01 slice audit — `app-src`

Reviewed commit `ffbaf5a6`, detached worktree `/Users/stevenvitali/Enargeia-wt/codeorg-base` (read-only).
Slice: `engine/data/`, `engine/semantics/`, `engine/admin/`, `frontend/` except `frontend/tests/`, `tools/`,
`.github/`, root engineering files, `docs/README.md`, `docs/build/README.md`.
All line references are `path:line` at that commit. "Obs." = observation (verifiable fact); "Judg." = reviewer judgment.

## 1. Coverage table

Every tracked file in the slice. "Read" = read in full unless stated. Large data tables inside `.py` files were
read structurally and verified to be pure declarative data by filtering out every data-row pattern (no code lines
remained); they are classified "pinned resource (embedded)".

| Path | Classification | Read | Bytes |
|---|---|---|---|
| `.github/workflows/ci.yml` | config (CI) | yes | 3173 |
| `.gitignore` | config | yes | 3441 |
| `.node-version` | config | yes | 8 |
| `.python-version` | config | yes | 8 |
| `AGENTS.md` | documentation (agent/dev guide) | yes (byte-identical to the main checkout copy) | 31670 |
| `Makefile` | config (task runner) | yes | 1478 |
| `README.md` | documentation | yes | 350 |
| `pyproject.toml` | config (deps, ruff, mypy, pytest, hatch) | yes | 1430 |
| `uv.lock` | generated lock | classified only | 54880 |
| `docs/README.md` | documentation | yes | 5177 |
| `docs/build/README.md` | documentation (build-memory marker) | yes | 1626 |
| `tools/generate_workbench_wire.py` | tool (code generator) | yes | 4844 |
| `engine/admin/__init__.py` | handwritten production (empty) | yes | 0 |
| `engine/admin/admin01a1/__init__.py` | handwritten production (empty) | yes | 0 |
| `engine/admin/admin01a1/__main__.py` | handwritten production (server entry) | yes | 788 |
| `engine/admin/admin01a1/account_contract.py` | handwritten production + pins | yes | 3553 |
| `engine/admin/admin01a1/accounts.py` | handwritten production | yes | 11747 |
| `engine/admin/admin01a1/catalog.py` | handwritten production + pins | yes | 10042 |
| `engine/admin/admin01a1/reader.py` | handwritten production | yes | 13801 |
| `engine/admin/admin01a1/routes.py` | handwritten production | yes | 1972 |
| `engine/admin/admin01a1/runtime.py` | handwritten production | yes | 1164 |
| `engine/admin/admin01a1/settings.py` | config (Django settings) | yes | 1719 |
| `engine/admin/admin01a1/terms.py` | handwritten production (fixture constant) | yes | 325 |
| `engine/admin/admin01a1/urls.py` | handwritten production (routes + views) | yes | 9173 |
| `engine/admin/admin01a1/templates/account.html` | handwritten production (template) | yes | 4253 |
| `engine/admin/admin01a1/templates/password_entry_help.html` | handwritten production (template) | yes | 883 |
| `engine/admin/admin01a1/templates/password_input.html` | handwritten production (template) | yes | 749 |
| `engine/admin/admin01a1/templates/workbench.html` | handwritten production (template) | yes | 1152 |
| `engine/data/__init__.py` | handwritten production (docstring only) | yes | 95 |
| `engine/data/data00j0/__init__.py` | handwritten production | yes | 1951 |
| `engine/data/data00j0/pointer.py` | handwritten production | yes | 3540 |
| `engine/data/data00j0/registry.py` | handwritten production | yes | 22299 |
| `engine/data/data00j0/selections.py` | pinned resource (embedded 114-row table) | yes | 5068 |
| `engine/data/data00j0/shape.py` | handwritten production | yes | 9503 |
| `engine/data/data00j0/sources.py` | handwritten production + pins | yes | 8233 |
| `engine/data/data00f0/__init__.py` | handwritten production | yes | 3148 |
| `engine/data/data00f0/adapter.py` | test support (fixture-conformance harness) in production tree | yes | 28110 |
| `engine/data/data00f0/assignments.py` | code (L1-79) + pinned resource (embedded 83-case table, L81-901) | code yes; table verified data-only | 32151 |
| `engine/data/data00f0/member_order.py` | code (L1-65) + pinned resource (83 hashes) | code yes; table verified data-only | 10543 |
| `engine/data/data00f0/registry.py` | handwritten production | yes | 6348 |
| `engine/data/data00f0/selections.py` | pinned resource (embedded 176-row table) + 3 derived tuples | yes | 9527 |
| `engine/data/data00f0/sources.py` | handwritten production + pin | yes | 1381 |
| `engine/data/data00f0/validator.py` | handwritten production | yes | 39436 |
| `engine/data/data00f1/__init__.py` | test support (per docstring "static fixture conformance only") | yes | 2830 |
| `engine/data/data00f1/a3.py` | test support + pin | yes | 17851 |
| `engine/data/data00f1/corpus.py` | code (L1-146) + pinned resource (30-spec table) | code yes; table verified data-only | 14408 |
| `engine/data/data00f1/factory.py` | test support | yes | 24522 |
| `engine/data/data00f1/resolution.py` | test support | yes | 20395 |
| `engine/data/data00f1/sources.py` | test support + pins | yes | 9825 |
| `engine/semantics/__init__.py` | handwritten (docstring only) | yes | 94 |
| `engine/semantics/sem00f/__init__.py` | test support ("test-only", ADR-016) in production tree | yes | 4541 |
| `engine/semantics/sem00f/journey.py` | test support | yes | 39067 |
| `engine/semantics/sem00f/registry.py` | test support | yes | 10283 |
| `engine/semantics/sem00f/source.py` | test support + pin | yes | 8169 |
| `frontend/.prettierignore` | config | yes | 71 |
| `frontend/eslint.config.js` | config | yes | 206 |
| `frontend/package.json` | config | yes | 885 |
| `frontend/package-lock.json` | generated lock | classified only | 67974 |
| `frontend/playwright.config.ts` | config | yes | 410 |
| `frontend/tsconfig.json` | config | yes | 382 |
| `frontend/src/account.ts` | handwritten production (entry) | yes | 1995 |
| `frontend/src/client.ts` | handwritten production | yes | 47705 |
| `frontend/src/index.tsx` | handwritten production (entry) | yes | 9622 |
| `frontend/src/wire.generated.ts` | generated (by `tools/generate_workbench_wire.py`) | generator + `--check` hook checked; header and exports read | 11284 |
| `frontend/src/workbench.css` | handwritten production | yes | 3388 |

Totals: 64 tracked files; 62 read in full (incl. embedded tables verified as data); 2 lockfiles classified only;
generated `wire.generated.ts` checked via generator. All 16 external pinned SHA-256 values used by the slice were
recomputed and match the committed bytes (C201/C202/D201/D202 contracts, F2 P01, E201 state/journeys, D201/D202
fixtures, A3 binding, v09 `effective-index.json` and `operation-owners.json`, four `platform_v0_5` files).

## 2. Responsibility map

Dependency graph (Obs., from imports): `admin01a1 → foundation.fund02, foundation.fund03, data.data00f0`;
`data00f1 → data00f0 → data00j0 → foundation.fund02`; `sem00f → foundation.fund02`. No cycles. `sem00f` and
`data00f1` have no production importers (tests only); the fixture is passed into `data00f0`/`data00f1` by tests
through Protocols (`PopulatedFixtureLike`, `C202FixtureLike`).

| Package / module | Actually owns (domain terms) | Public symbols imported elsewhere (importer) | Engine imports | Resources / dynamic | Wheel? |
|---|---|---|---|---|---|
| `engine/data/data00j0` | Pinned schema **document identities** (C201/C202/D201/F2 contracts), RFC 6901 pointer + exact/plain typed comparison, JSON Schema 2020-12 **body shape check**, immutable **schema registry** with offline `$ref` resolution, lazy singleton of the 114 "J0" selections | `SchemaDocument`, `C201/C202/D201/F2`, `SchemaRegistry`, `SchemaEntry`, `Selection`, `SchemaLookupError`, `j0_registry`, `REGISTRAR` (data00f0 sources/selections/registry/validator/adapter/assignments); `pointer.escape/resolve_pointer/value_problems/PointerError` (data00f0 adapter, validator, member_order); tests | `fund02.cjson`, `fund02.refs` | `REPO_ROOT = parents[3]` (`sources.py:36`); reads 4 `docs/design/**` files | checkout only |
| `engine/data/data00f0` | (a) **composed** schema registry = J0 + 66 more (adds D202 document); (b) the **standards validator** (jsonschema 2020-12 + ECMA `pattern` + `$ref` memo + issue model); (c) plain-JSON instance checking/conversion (`json_instance`, `instance_problems`); (d) the **C202 fixture-case conformance harness** (`run_c202_adapter`, 83-case table, member-order pins) | `f0_validator`, `F0_DOCUMENTS`, `InstanceError`, `SchemaValidator`, `ValidationResult`, `json_instance` (data00f1 factory/resolution); `InstanceError`, `json_instance` (admin01a1 `accounts.py:197`, function-local); tests | data00j0, `fund02.cjson`, `fund02.producers` | via data00j0 `REPO_ROOT`; `ContextVar("data00f0_ref_memo")` (`validator.py:137`) | checkout only |
| `engine/data/data00f1` | **Shared data fixture corpus**: materialize 30 pinned records, verify identity/schema/references; **reference resolver** over fixture registries; **A3 release-generation input preparation** (records/150, op `arch_c04_4`) | none in production (tests only) | data00f0, `fund02.cjson/producers/refs` | own `REPO_ROOT` (`sources.py:39`); 5 `docs/design/engine-phase2/*.json` files; C202 path via f0 registry (`resolution.py:170-175`) | checkout only |
| `engine/semantics/sem00f` | **Populated semantic (C202) journey fixture**: pinned loader with realm guard, 960-line journey integrity checker, fixture record registry by typed identity | none in production (tests; passed to data00f0/f1 by tests) | `fund02.cjson/producers/refs` | own `REPO_ROOT` (`source.py:36`); `C202-contracts.json` | checkout only |
| `engine/admin/admin01a1` | The **engineering workbench Django app**: loopback WSGI server, settings, route table, URL→view functions, account form adapters (signup/verify/signin/recover/reauth/logout), versioned **E201 capability catalog** (documentary overlays O207/O208), **registration read** (current-authority-filtered capability disclosure), process-local runtime singleton, fixture privacy-terms constant, templates | `catalog.catalog` (`tools/generate_workbench_wire.py:9`); module path strings (Makefile, tests, frontend/tests/shell.spec.ts:50); ~70 historical scripts under `docs/build/**` import it | `fund02`, `fund02.conformance.load_source`, `fund03.{browser,identity,opaque,catalog,context,authorization,passwords}`, `data00f0` (lazy) | `parents[3]` ×3: `docs/design/platform_v0_5` (`account_contract.py:16`), `docs/build/planning/v09` + `docs/design/engine-phase2` (`catalog.py:19-21`), `frontend/dist` (`urls.py:24`); `templates/` via `settings.py:31`; Django dotted strings (`__main__.py:16`, `settings.py:18-23`) | checkout only (docs + dist paths) |
| `frontend/src` | `index.tsx`: workbench shell React entry (module nav, operation search, command palette, status banner); `account.ts`: password-entry line-break refusal + reveal; `client.ts`: strict JSON reader, registration validator, retry schedule, read pooling/coalescing, session/epoch ownership state machine, visibility-driven poll scheduler; `wire.generated.ts`: E201 types/guards; `workbench.css`: tokens + layout | `client.ts` exports used by `frontend/tests/*.test.ts` | — | esbuild entries `workbench=src/index.tsx account=src/account.ts` → `frontend/dist` (`package.json:10`) | n/a |
| `tools/generate_workbench_wire.py` | Generates TS types/guards and `capabilityRead` const from the catalog's E201 bootstrap | — | `engine.admin.admin01a1.catalog` | `TARGET = parents[1]/frontend/src/wire.generated.ts` (`:11`); run by `make lint --check` | n/a |

### Django workbench wiring (as built)

- Entry: `make workbench` → `workbench-build` (`npm --prefix frontend run build`, esbuild into `frontend/dist`) →
  `uv run python -m engine.admin.admin01a1` (`Makefile:31-35`).
- `__main__.py:15-21`: sets `DJANGO_SETTINGS_MODULE="engine.admin.admin01a1.settings"`, builds
  `get_wsgi_application()`, serves with stdlib `wsgiref` on `localhost:$ENARGEIA_WORKBENCH_PORT` (default 8000),
  request logging suppressed. No `manage.py`, `wsgi.py`, `apps.py`/AppConfig, models or migrations.
- `settings.py`: `globals().update(DJANGO_SECURITY_SETTINGS)` from fund03 (`:9`); random `SECRET_KEY` per process;
  `ROOT_URLCONF="engine.admin.admin01a1.urls"`; middleware Session → CSRF →
  `engine.foundation.fund03.browser.BrowserSecurityMiddleware`; only `django.contrib.sessions`; locmem cache
  sessions; `DATABASES={}`; `ENARGEIA_ROUTE_TABLE = routes.TABLE` (`:37`) consumed by fund03 middleware
  (`foundation/fund03/browser.py:349`), which tags `request.enargeia_route` (`browser.py:407`).
- `routes.py` declares `(path, method) → Binding(Route, operations)`; `urls.py:226-228` mounts one closure per path;
  each closure re-verifies the middleware's route object by identity (`urls.py:162-169`) and dispatches to
  account forms, static assets, `/workbench/registration` JSON, or the shell template.
- `runtime.py:33-41`: lazily-built process-global `Runtime` (fresh `IdentityAuthority`, fixture terms,
  `provider=None` ⇒ registration read answers 503 until OPS01/FUND05).
- Browser tests start the app through `tests/engine/admin/admin01a1/browser_fixture.py` (Playwright,
  `frontend/tests/shell.spec.ts:50`).

## 3. Naming

Ticket-coded names (production), real responsibility, candidates (Judg.). Spec document IDs (C201, C202, D201,
D202, E201, F2, A3, O207/O208) are design-contract identities that appear inside URIs, digests and pins; they are
legitimate as **constants/data**, not as package/module names.

| Current name | Real responsibility | Candidates | Rationale |
|---|---|---|---|
| `engine/data/` | Not "data": schema registry + validator + fixtures | dissolve; `engine/schemas/` + a test-support fixtures package | "data" names nothing specific; only schema/fixture code lives here |
| `engine/data/data00j0/` | Pinned schema documents + registry + shape check + pointer | `engine/schemas/` (`documents.py`, `registry.py`, `shape.py`); pointer → shared `json_pointer.py` | Domain is "contract schema registry" |
| `data00j0.j0_registry()` / `J0_SELECTIONS` / `REGISTRAR="DATA00J0"` | First half of the one registry | `core_schema_selections`, `registered_schemas()` | "J0" is a ticket suffix |
| `engine/data/data00f0/` | Composed registry + validator + plain-JSON instance checks + C202 case harness | validator → `engine/schemas/validation.py`; instance checks → `engine/schemas/instances.py` (or fund02 codec layer); harness → fixtures package `semantic_contract_cases/` | Four responsibilities under a ticket name |
| `f0_registry()`, `f0_validator()`, `F0_INVENTORY`, `F0_SELECTIONS`, `F0_DOCUMENTS`, `f0_validated` (field) | The composed registry/validator singletons | `schema_registry()`, `schema_validator()`, `REGISTERED_SELECTIONS`, `validated_by_default_validator` | "f0" meaningless outside ticket chain |
| `data00f0.run_c202_adapter`, `C202_ASSIGNMENTS`, `C202_MEMBER_ORDER`, `adapter.py` | Validate the 83 C202 example cases against their schemas | `check_semantic_contract_cases`, `SEMANTIC_CASE_SCHEMAS`, `case_conformance.py` | "adapter" does not describe a conformance run |
| `engine/data/data00f1/` | Shared data-fixture corpus factory + reference resolver | fixtures package `data_corpus/` (`corpus.py`, `references.py`, `sources.py`) | — |
| `data00f1/a3.py`, `prepare_a3_inputs`, `A3GenerationInputs`, `A3PreparationError`, `A3HistoricalUnavailable` | Prepare release-generation inputs from fixture record `/records/150` for op `arch_c04_4` | `generation_inputs.py`, `prepare_generation_inputs`, `GenerationInputs` (keep "A3" in docstring/constant) | "A3" is an amendment ID |
| `data00f1.corpus.SchemaAssignment` vs `sem00f.registry.SchemaAssignment` vs `data00f0.FixtureSchemaAssignment` | Three different shapes | `RecordSchema`, `JourneyArtifactSchema`, `CaseSchema` | Same name, three meanings |
| `engine/semantics/` | Holds only a test-only fixture | dissolve until real semantic code lands | — |
| `engine/semantics/sem00f/` | Populated semantic journey fixture loader + integrity checker | fixtures package `semantic_journey/` (`loader.py`, `integrity.py`, `records.py`) | ADR-016 already calls it test-only |
| `sem00f/journey.py` | Recipe + typed integrity checks of the fixture journey | `journey_integrity.py` | — |
| `sem00f/registry.py` (`FixtureRegistry`) | Index of fixture bodies by typed identity | `journey_records.py`, `JourneyRecords` | Third distinct "registry" in the slice |
| `engine/admin/admin01a1/` | Django workbench app | `engine/workbench/` | "admin" collides with Django admin; "01a1" is a ticket |
| `admin01a1/urls.py` (views inside) | URL table + all view functions | `urls.py` (table only) + `views/accounts.py`, `views/shell.py`, `views/assets.py` | Django convention |
| `admin01a1/reader.py` (`read_registration`) | Current-authority-filtered capability registration read | `registration.py` | "reader" is generic |
| `admin01a1/catalog.py` | E201 capability catalog with documentary overlay stages | `capability_catalog.py` | — |
| `admin01a1/account_contract.py` | Pinned account wire-operation definitions | `account_operations.py` | — |
| `catalog.STAGES=("original","O207","O208")` | Overlay stage identities exposed in catalog version | keep values (they reach the client via `data-catalog-stage`); name the constant `OVERLAY_STAGES` | Wire-visible |
| `Wire_arch_c01_4` / `isWire_arch_c01_4` (generated TS) | Capability-list response type | keep generated name (it is the `$defs` key in the E201 contract); add a readable alias `CapabilityPage` in hand code | Wire identity |
| `client.ts` `ReadOperation = "registration" \| "arch_c01_4"` | Observation keys | `"registration" \| "capabilities"` | Internal key, not wire |
| `tools/generate_workbench_wire.py` | E201 TS type generator | acceptable; or `generate_wire_types.py` | — |
| Tests (other slice; cross-reference) | `tests/engine/data/data00f0/test_repair01c_*.py`, `test_e1_repairs.py`, `test_second_audit.py` are named by repair round, not by behaviour | name by invariant | Navigation (see §5) |

Legitimate terms that only look cryptic: operation IDs (`arch_c01_4`, `sem_c07_6`, `e201_ops_2`, `arch_c04_4`),
capability IDs (`C201-UI01`, `ARCH-C01`), URNs (`urn:enargeia:phase2:...`), `fixture-python-json-ascii/1`,
RFC 6901/3986, "realm" `synthetic-fixture`. These are wire/contract identities and must be preserved.

## 4. Findings register

Severity: M = major, m = minor. Prefix `APP-`.

| ID | Sev | Dimension | Evidence | Consequence | Correction direction | Consumers affected |
|---|---|---|---|---|---|---|
| APP-01 | M | naming | All five production packages are ticket IDs: `engine/data/data00j0`, `data00f0`, `data00f1`, `engine/semantics/sem00f`, `engine/admin/admin01a1`; public symbols `j0_registry`, `f0_registry`, `f0_validator`, `prepare_a3_inputs`, `run_c202_adapter`, `F0_*`, `J0_*` (Obs.) | A reader must know the ticket chain to find schema validation, fixtures or the workbench; AGENTS.md documents packages by ticket ID | Rename to domain packages (see §3); keep IDs in docstrings, ADRs, constants | data00f0/f1, admin, tools generator, all tests under `tests/engine/{data,semantics,admin}`, Makefile, frontend/tests/shell.spec.ts, AGENTS.md |
| APP-02 | M | sole-owner reuse/duplication | RFC 6901 pointer implemented 3× verbatim: `data00j0/pointer.py:18-47`, `data00f1/sources.py:124-153`, `sem00f/source.py:165-195`; partial copies `catalog.py:56-65`, `journey.py:521-532`, inline unescape `validator.py:605,736`, `registry.py:144`. Exact/plain typed comparator 3×: `pointer.py:50-79` (`value_problems`), `data00f1/sources.py:156-194` (`typed_problems`), `sem00f/source.py:136-162` (`typed_value_problems`). Pinned-bytes "hash → dual parse" loader 4×: `data00j0/sources.py:129-158`, `data00f1/sources.py:87-121`, `sem00f/source.py:92-133`, plus admin `catalog.py:34-38` / `account_contract.py:48-52` via `fund02.conformance.load_source`. The duplication is caused by a ticket-ownership rule: `data00f1/sources.py:20-22` "The pointer resolver and typed comparison are local because DATA00F1 consumes engine.data.data00f0 and never engine.data.data00j0 directly (AGENTS.md)" (Obs.) | A fix to pointer/number semantics must be made 3-6 times; the copies already differ (e.g. `typed_problems` refuses floats and supports `unordered`; `value_problems` has `key_order`) | One JSON-pointer/typed-compare module and one pinned-document loader, owned once (codec layer); replace ticket-import bans with layer rules | data00j0/f0/f1, sem00f, admin catalog/account_contract, import-guard tests |
| APP-03 | M | domain vs test support / API boundary | Test-support code ships in `engine/` (wheel `packages=["engine"]`, `pyproject.toml:30-31`): `sem00f` is "test-only" (`semantics/sem00f/__init__.py:1`, ADR-016 §1); `data00f1` is "static fixture conformance only" with no production importer; `data00f0/adapter.py`, `assignments.py` (821-line case table), `member_order.py` are a C202 case harness "call it from tests" (AGENTS.md). Production modules also carry test hooks: `_reset_for_tests` (`data00j0/registry.py:519`, `data00f0/registry.py:64`, `validator.py:853`), `_eager_issue`/`_unmemoized_result` "tests only" (`validator.py:546-561, 675-692`) (Obs.) | Production tree mixes runtime code with ~220 KB of fixture loaders and oracles (sem00f 62 KB, data00f1 90 KB, data00f0 harness 71 KB); the "no production import of sem00f" rule needs a bespoke AST test instead of being structural | Move fixture loaders/harnesses into an explicitly test-support package outside the production import graph (or excluded from the wheel); keep test hooks in tests | tests of data00f0/f1/j0/sem00f, fund02 `test_e1_repairs.py` |
| APP-04 | M | cohesion | One schema registry is split by ticket: 114 entries in `data00j0` (`registry.py:503-516`), 66 more in `data00f0` (`registry.py:48-61`) with registrar strings `"DATA00J0"`/`"DATA00F0"` (`selections.py:25-27`) and two inventory oracles; consumers must choose a layer by ticket rule ("Consumers use this package, not data00j0 directly", `data00f0/__init__.py:17`) (Obs.) | Adding a schema requires knowing which ticket "owns" a selection; registrar identity encodes delivery history, not meaning | One registry module building the full registered set; selection tables as data; registrar → source-contract label or drop | data00f0/f1, tests (registrar asserts), ADR-017..021 dated notes |
| APP-05 | M | dependency direction / domain vs storage | Workbench runtime reads build-planning records and an older design packet from the repo: `catalog.py:20` `docs/build/planning/v09` (`effective-index.json`, `operation-owners.json`, `:48,175`); `account_contract.py:16` `docs/design/platform_v0_5`; assets `urls.py:24` `frontend/dist`; data packages likewise `REPO_ROOT=parents[3]` (`data00j0/sources.py:36`, `data00f1/sources.py:39`, `sem00f/source.py:36`) (Obs.) | Runtime breaks if docs are reorganized or the package is installed as a wheel; `parents[3]` silently changes meaning if a module moves one level | One resource-location owner (package resources or a configured contract root); depth-independent lookup | admin, data, sem00f, tools generator |
| APP-06 | M | large mixed-responsibility file / Django structure | `admin01a1/urls.py` holds URL table (`:226-228`), user copy (`TITLES/MESSAGES/ERRORS`, `:25-62`), Problem JSON builder (`:65-80`), the whole account-form controller (`:83-157`), asset serving (`:179-186`) and shell rendering (`:206-221`) (Obs.) | "Where is the sign-in view?" → `urls.py`, contrary to Django convention; any view change edits the URL module | `urls.py` table only; `views/` per area; copy in templates or a messages module | admin tests, ADMIN01A2/ADMIN01B successors |
| APP-07 | M | frontend structure | `frontend/src/client.ts` (1459 lines) combines strict JSON parsing (`:253-300`), registration validation (`:302-389`), `RetrySchedule` (`:66-116`), `ReadPool` (`:120-159`), visibility bus (`:175-218`), `WorkbenchClient` session/epoch ownership (`:516-1130`) and `poll` (`:1152-1459`, one ~300-line closure with 12 mutable locals); `index.tsx` is one 220-line `Shell` component plus bootstrap (Obs.) | Change to polling or to transport requires reading the whole file; ADR-041..068 each amended this file | Split into `api/` (json, registration, transport client) and `polling/` (schedule, visibility, poll) modules; `shell/` components; keep exported API stable | frontend/tests (import `../src/client.ts`), ADMIN01A2 |
| APP-08 | M | documentation | `README.md:3` "implementation **NOT_STARTED**"; no setup/run/layout guide. `docs/README.md` is the research-phase index (Florida/Chicago, `python3 docs/planning/tools/plan.py check`). `docs/build/README.md:20-24` still requires a read boundary the operator lifted. The only engineering guide is AGENTS.md "Engineering commands" (≈60% of a 31 KB file of dated phase history), keyed by ticket IDs (Obs.) | New engineers cannot find layout, commands or ownership from READMEs; stale claims mislead | Current README with quickstart + architecture/navigation guide; AGENTS.md points to it | all |
| APP-09 | m | naming / collisions | Same names, different meanings: `Problem` (`data00f0/adapter.py:230`, `data00f1/factory.py:238`, `sem00f/journey.py:85`), `inventory_problems` (`data00f0/registry.py:71`, `data00f1/factory.py:535`), `SchemaAssignment` (`data00f1/corpus.py:55`, `sem00f/registry.py:91`), `LoadedDocument` (`data00j0/sources.py:121`, `data00f1/sources.py:79`), `FixtureSourceError` (`data00f1/sources.py:42`, `sem00f/source.py:71`), `PointerError` ×3, `QUALIFICATION` ×5, `registry` ×3 (Obs.) | Ambiguous imports; grep for a concept returns unrelated classes | Distinct names per concept after APP-02/APP-04 consolidation | tests |
| APP-10 | m | duplication | `require_fixture` near-identical in `data00f0/adapter.py:317-329` and `data00f1/factory.py:348-360`; realm literal `"synthetic-fixture"` in `adapter.py:74`, `factory.py:83`, `sem00f/source.py:31`, `admin/runtime.py:23`; C202 pin duplicated `data00j0/sources.py:79-84` and `sem00f/source.py:53-56`; D202 URI literal `data00f0/sources.py:25` and `data00f1/corpus.py:45`; D201 URI `data00f1/corpus.py:44` vs `fund02.refs.D201_SCHEMA_ID` (Obs.) | Pin or realm change must be repeated | One owner per pin/URI/realm constant | data, sem00f, admin |
| APP-11 | m | duplication | Lazy locked singleton + `_reset_for_tests` copied 3× (`data00j0/registry.py:499-523`, `data00f0/registry.py:44-68`, `validator.py:835-857`); inventory diff/order logic 3× (`data00j0/registry.py:455-482`, `data00f0/registry.py:71-118`, `data00f1/factory.py:535-572`) (Obs.) | Boilerplate drift | `functools.cache`-style single helper or one module-level builder; one inventory comparator | data, tests |
| APP-12 | m | duplication / API boundary | JSON Schema keyword vocabulary defined twice: `data00j0/shape.py:24-31` and `data00f0/validator.py:763-783`; `data00j0/registry.py:45` imports private `_SCHEMA, _SCHEMA_LIST, _SCHEMA_MAP` from `shape` (Obs.) | Vocabulary change in one place leaves the walker in the other stale | Single public vocabulary in the schemas package | data00j0/f0 |
| APP-13 | m | correctness of change / tooling | Pattern well-formedness checked with Python `re` at registration (`shape.py:181-188`) but evaluated with ECMA-262 `regress` at validation (`validator.py:118-128, 812-821`) (Obs.); two regex dialects for one keyword (Judg.) | A pattern valid in one dialect only is accepted/refused inconsistently between layers | One dialect owner (ECMA) used by both | data00j0/f0 |
| APP-14 | m | dependency direction | Workbench account form imports the fixture-schema validator package for a JSON conversion: `accounts.py:197` `from engine.data.data00f0 import InstanceError, json_instance` (function-local); also function-local imports `accounts.py:56,198-199`, `reader.py:232`; `CodecError` imported from two paths (`accounts.py:56` vs `:199`) (Obs.) | Hidden, inverted dependency (UI → test-fixture validator); not visible at module top | Plain-JSON conversion belongs to the codec layer; top-level imports | admin, data00f0 |
| APP-15 | m | domain vs transport | `reader.py` mixes authorization policy with transport: per-operation special cases hard-coded by ID (`:103-148`: `sem_c07_6`, `e201_ops_2`, `e201_authoring_*`), and a Django response builder inside the domain object (`RegistrationRead.response`, `:231-246`, lazy Django import); `assert provider is not None` as control flow (`:258`) (Obs.) | Authorization rules for future operations accrete in a read adapter; asserts vanish under `-O` | Separate operation-precondition policy (fund03 or capability layer) from the HTTP response; explicit check instead of assert | admin, ADMIN01A2/B |
| APP-16 | m | API boundary / magic values | `account_contract.py:72-73` selects rows by positional slices `["operations"][:7]` and `["operations"][18:25]` of pinned documents (Obs.) | Meaning only recoverable by reading the JSON; fragile to any document amendment | Select by `operation_id` set | admin |
| APP-17 | m | duplication / efficiency | `catalog._document` and `account_contract._source` call `load_source` (cjson parse) only to verify, discard the result, then `json.loads` the same bytes (`catalog.py:34-38`, `account_contract.py:48-52`); catalog stores JSON as bytes and re-parses on every accessor (`catalog.py:41-43, 102-164`) — a third immutability idiom next to `freeze/thaw` (`data00f1/sources.py:207-224`) and `deepcopy` (`data00j0/registry.py:106-108`) (Obs.) | Double parsing; three idioms for "immutable JSON handle" | One immutable-JSON idiom; verify-and-parse once | admin, data |
| APP-18 | m | frontend structure / sole owner | Module list duplicated server/client: `routes.py:7-14` `MODULES` and `index.tsx:11-18` `modules`; nav rendered by both `workbench.html:5` and `index.tsx:191-199`. Registration payload validated by hand (`client.ts:302-389`, type named `Maturity`) while the server calls it `Evidence` (`reader.py:53-63`); only the E201 page type is generated (Obs.) | Two sources of truth for routes and the local wire shape; vocabulary drift | Generate or serve the module list and registration schema from one owner; one name | admin, frontend |
| APP-19 | m | naming (UI copy) | Ticket IDs shown to users: `index.tsx:35` "OPS01 owns the current-control witness", `:235-245` "ADMIN01A2", "FUND05", "OPS03", "ADMIN01B", "FUND06", "OPS02"; `workbench.html:5` "until OPS01" (Obs.) | Product UI exposes build-plan IDs | Describe the missing capability in domain words | frontend tests asserting copy (other slice) |
| APP-20 | m | naming (runtime data) | Ticket IDs as runtime values: `REGISTRAR="DATA00J0"` (`data00j0/registry.py:55`), `Registrar = Literal["DATA00J0","DATA00F0"]` (`data00f0/selections.py:25`), `FIXTURE_BODY_OWNER="SEM00F"` (`assignments.py:22`), `SCHEMA_VALIDATION_OWNER="DATA00F0"` and `SEMANTIC_BODY_OWNERS` → ticket IDs (`sem00f/registry.py:33-56`), corpus `semantic_owner`/`consumers` ticket IDs (`data00f1/corpus.py:141,148-ff`), ContextVar name `"data00f0_ref_memo"` (`validator.py:137`) (Obs.) | Data encodes plan history; renaming packages leaves these as stale cross-references | Keep traceability IDs only where they are documented provenance (fields named `ticket`/`plan_owner`), otherwise domain labels | tests asserting them |
| APP-21 | m | tooling consistency | `make format` writes Prettier (`Makefile:23`) but `make lint`/`npm run lint` never run `prettier --check` (`Makefile:14-19`, `package.json:11`); mypy `files=["engine"]` (`pyproject.toml:52`) leaves `tools/` untyped (`generate_workbench_wire.py:14,72` unannotated); `ENARGEIA_WORKBENCH_PORT` parsed twice (`settings.py:14-16`, `__main__.py:17`) (Obs.) | Frontend formatting drift undetected in CI; generator unchecked by type checker | Add format check to lint; type-check `tools/` | CI |
| APP-22 | m | tooling / dependency rules | Package boundaries are enforced by ad-hoc AST tests keyed on ticket module strings (`tests/engine/data/data00f1/test_ownership.py:12` `FORBIDDEN_IMPORTS=("engine.semantics","engine.data.data00j0",...)`; `tests/engine/data/data00j0/test_e1_repairs.py:161-195`; fund02 has its own) rather than one declared layer contract (Obs.) | Each rename must edit string lists in several tests; rules are invisible to new developers | One declared dependency-rule check (e.g. import-linter-style contract in config) | tests |
| APP-23 | m | types | Django `request` typed `Any` throughout (`urls.py:65,83,160`; `accounts.py:41,69,78,93,104,215,296`); `report: Any` callbacks (`data00f1/factory.py:456,492,516`) (Obs.) | Loses mypy-strict value on the transport layer | Typed `HttpRequest` alias / `Callable[[str,str],None]` | admin, data00f1 |
| APP-24 | m | coupling to library internals | Validator relies on jsonschema private API: `validator._validate_reference`, `validator._resolver`, `jsonschema.exceptions._WrappedReferencingError`, `resolver._base_uri` (`validator.py:159-170`) (Obs.) | Pinned upgrade of `jsonschema` may break silently | Document the pin dependency next to the code (ADR-028 exists) and keep a focused regression test; isolate in one module | data00f0 |
| APP-25 | m | test-support complexity | Defensive machinery against adversarial caller subclasses inside harness code: slot-descriptor reads and identity sealing (`adapter.py:87-140,143-166,439-443`; `factory.py:301-345`) (Judg.: proportionate for an oracle, costly for readers) | Hard to follow; ~25% of adapter is anti-forgery scaffolding | Revisit once moved to test support (APP-03); keep invariants, simplify mechanism | data00f0/f1 |
| APP-26 | m | template structure | `account.html` renders six pages from one template via ~20 `path == "/..."` conditionals on very long lines (`account.html:2-21`) (Obs.) | Each form change risks another page | One template per page sharing partials | admin |
| APP-27 | m | documentation (stale docstrings) | `engine/data/__init__.py:1` "data00j0 is the sole D203 schema registrar" — data00f0 also registers (`data00f0/registry.py:57`) (Obs.) | Misleading package doc | Rewrite with the move | — |
| APP-28 | m | API boundary (dead-on-server) | `WorkbenchClient.capabilities()` targets `/v1/engine/capabilities` (`client.ts:752-795`, generated path) which no server route mounts (`routes.py:57-58`); exercised only by `frontend/tests/client.test.ts` (Obs.) | Speculative transport surface in the production bundle (AGENTS.md routes it to FUND05) | Keep, but mark as pending in the module doc / guard behind the successor | frontend |

Counts: 8 major (APP-01..08), 20 minor (APP-09..28).

## 5. Navigation exercises

| Question | Current answer | Knowledge needed today |
|---|---|---|
| Where is JSON Schema validation? | `engine/data/data00f0/validator.py` (`f0_validator`), registry in `engine/data/data00j0/registry.py` + `data00f0/registry.py`, shape check `data00j0/shape.py` | Must know DATA00J0 vs DATA00F0 split; `data` gives no hint |
| Where is the RFC 6901 pointer? | Three copies (APP-02); the "owner" is `data00j0/pointer.py` | grep; then pick the copy allowed by ticket import rules |
| Where is the fixture factory? | `engine/data/data00f1/factory.py` `build_corpus`; needs `engine.semantics.sem00f.load_fixture(realm="synthetic-fixture")` as input | Ticket IDs DATA00F1 + SEM00F; AGENTS.md long paragraph |
| Where is the C202 fixture loaded / checked? | `engine/semantics/sem00f/__init__.py` `load_fixture`; checks `sem00f/journey.py` | SEM00F ID; "semantics" suggests runtime semantics |
| Where is the workbench HTTP transport / views? | Route table `admin01a1/routes.py`; views in `admin01a1/urls.py`; security middleware `foundation/fund03/browser.py`; settings `admin01a1/settings.py` | Ticket ID; Django-unusual views-in-urls |
| Where is workbench sign-in/logout? | `admin01a1/accounts.py` `act()` (`:215-285`) → `fund03.identity.IdentityAuthority`; error copy in `urls.py:33-62` | three files, two packages |
| Where is the capability registration read? | `admin01a1/reader.py` `read_registration`, catalog `admin01a1/catalog.py`; client `frontend/src/client.ts` `registration()` | "reader" name; catalog depends on `docs/build/planning/v09` |
| How is the TS wire type produced? | `tools/generate_workbench_wire.py` (imports `admin01a1.catalog`) → `frontend/src/wire.generated.ts`; checked by `make lint` | Readable once found |
| Where is polling / retry timing? | `frontend/src/client.ts` `poll` (`:1152`), `RetrySchedule` (`:66`) | One 1459-line file |
| Find the test for `json_instance` surrogate refusal | `tests/engine/data/data00f0/` — candidates `test_validator.py`, `test_e1_repairs.py`, `test_repair01c_recheck.py`, `test_repair01c_second_audit.py`, `test_repair01c_final_recheck.py` | Test files named by review round; must grep ADR-026/027 |

## 6. Invariants a move must preserve

- **Byte pins and their verifiers** (all recomputed and matching): `data00j0/sources.py:73-97` (C201, C202, D201, F2) verified by `load_document`/`digest_problems` (`:138-158`); `data00f0/sources.py:23-28` (D202); `data00f1/sources.py:59-75` + `a3.py:79-82` verified by `sources.load` (`:94-115`, exact-`bytes` type check); `sem00f/source.py:53-68` verified by `check_bytes`/`parse_source`; `catalog.py:30-31` (`_INDEX`, `_OWNERS`) plus per-file `original_sha256` and O208 `effective_file_sha256` re-serialization check (`catalog.py:87-90`, `indent=2` + newline); `account_contract.py:17-24`; `terms.py:10` terms digest. Embedded pinned tables: `assignments.py` row digests, `member_order.py` hashes, `corpus.py` `node_sha256`, `factory.py` `EXPECTED_UNRESOLVED`.
- **Repository-relative resolution depth**: `Path(__file__).resolve().parents[3]` in `data00j0/sources.py:36`, `data00f1/sources.py:39`, `sem00f/source.py:36`, `catalog.py:19`, `account_contract.py:16`, `urls.py:24`; `parents[1]` in `tools/generate_workbench_wire.py:11`. Any change of module depth silently changes the root.
- **Identity-sensitive objects**: J0 entries reused by identity in the composed registry (`data00f0/registry.py:130-133`); `validator is f0_validator()` (`adapter.py:483`, `factory.py:415`); `_SEALED` WeakKeyDictionary seal + `_seal_content` (`factory.py:303-329`); `CORPUS` spec identity (`factory.py:338,402`, `a3.py:243-247`); `_is_pinned` identity with `C202_ASSIGNMENTS` (`adapter.py:135-140`); slot descriptors of `FixtureSchemaAssignment` (`adapter.py:88-90`, depends on field names); sentinels `_NO_BODY`, `_BUILD` (`data00j0/registry.py:156,182`), `_MISSING` (`reader.py:17`); validator issue location by `id()` of projection objects (`validator.py:606,732`) and `_REF_MEMO` ContextVar; route object identity `request.enargeia_route is actual.route` and `resolve(...).func is bound` (`urls.py:162-169`); `live_identity is not identity`/`live_provider is not provider` (`reader.py:327-329`); process singletons `runtime()` (`runtime.py:29-41`), `j0_registry`, `f0_registry`, `f0_validator`, `@cache` `catalog()` / `account_operations()`.
- **Observable strings**: registrar values `"DATA00J0"`, `"DATA00F0"` (asserted by `composition_problems`, `data00f0/registry.py:128`, and tests); catalog version `f"{stage}.{_INDEX}.{_OWNERS}"` (`catalog.py:124`) bound by the client (`client.ts:725-739`); session keys `workbench_credential/realm/preauth` (`accounts.py:29-31`); signing salt `"workbench/recovery-form"` and HMAC salt `"workbench-form-session"` (`accounts.py:94-99,117,121`); Problem URN and operation IDs (`urls.py:68,73`); all route paths (`routes.py`); E201 wire fields.
- **Dynamic import / module strings**: `"engine.admin.admin01a1.settings"` (`__main__.py:16`, `tests/engine/admin/admin01a1/browser_fixture.py:128`, `.../conftest.py:25`); `ROOT_URLCONF` (`settings.py:18`); middleware dotted path (`settings.py:22`); `python -m engine.admin.admin01a1` (`Makefile:35`); `frontend/tests/shell.spec.ts:50` path to `tests/engine/admin/admin01a1/browser_fixture.py`; import-guard string lists in `tests/engine/data/data00f1/test_ownership.py:12` and `tests/engine/data/data00j0/test_e1_repairs.py:161-195`.
- **Generator**: `tools/generate_workbench_wire.py` output must stay byte-equal under `--check` (`Makefile:18`); its first emitted line names the tool path (`:76`), so moving the tool changes `wire.generated.ts` bytes; it imports `engine.admin.admin01a1.catalog`.
- **Build/test discovery**: esbuild entry names `workbench`, `account` → `frontend/dist/{workbench.js,account.js,workbench.css}` must match `routes.py:52-54`; pytest `--import-mode=importlib` (`pyproject.toml:35`) is required because test basenames repeat across directories (`test_e1_repairs.py`, `test_companion.py`, `test_consumers.py`); `testpaths=["tests"]`; Playwright `testDir: "tests"`, `testMatch: "*.spec.ts"`; `node --test tests/*.test.ts`; tsconfig `include`; ruff `extend-exclude=["docs"]`; CI image digest equal to `tests/conftest.py`.
- **Historical records**: ~70 committed scripts under `docs/build/planning/**` and `docs/build/reports/**` import `engine.admin.admin01a1` or `engine.data.data00f0`. They are append-only history and will stop importing after a rename; they must not be rewritten (record a dated note instead).
- **ADR/AGENTS paths**: ADR-016..034, ADR-040..068 cite current paths; amend by dated notes only.

## 7. Not verified / not read

- `frontend/tests/**`, `tests/**` (other slices) — only grepped for import strings, path strings and guards.
- `uv.lock`, `frontend/package-lock.json` — classified only.
- ADR bodies other than ADR-016 §1; the DATA00J0/F0/F1 companion packets under `docs/build/planning/v09/packets/` (not opened).
- No tests, builds or linters were run; whether the hatch wheel includes `templates/` was not built or checked.
- Domain meanings given for C201/C202/D201/D202/E201/F2 are inferred from the `$defs` names in the slice and should be confirmed against the canonical spec before they become package names.
