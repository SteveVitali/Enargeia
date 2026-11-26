PR-Identity: CODEORG02

## Summary

CODEORG02 (115f, B45) adds one importable test-support package and checks that enforce the code-organization rules on the live tree. Every later CODEORG move is then checked mechanically. No production package moves; the only engine change is the `engine/__init__.py` docstring.

Spec: `docs/tickets/115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md`. Decisions: ADR-073 (implements ADR-069 §2–§4, ADR-070 §1/§5, ADR-071 §1) and ADR-074 (the repair round after independent review).

## What changed

- **`tests/support/`**:
  - `paths` holds `REPO_ROOT`, found the way pytest finds `rootpath`, and `packet(name)`.
  - `postgres` holds the typed harness: `PgCluster`, `J1Db`/`StorageDb`/`AmendedDb`, the builders, the `pg_dsn` body `session_server` and its seams, the PG image digest and the pg-marker rule.
  - `django` holds the one test Django configuration, applied in the root `pytest_configure`.
  - `codec_guard` holds the codec sole-owner scan with public names and one path-keyed `ALLOWLIST`.
  - `tests/conftest.py` now declares only fixtures and hooks. Area conftests still export helpers that tests import, and some test modules import others. The area tickets remove them (DEFERRALS D-CODEORG02-1).
- **`tests/architecture/`**:
  - **Dependency rules:**
    - One layer table plus the allowed layers.
    - Today's departures are listed, each with the ticket that removes it: 8 known edges, 53 internal-module imports and 12 ticket-named paths. An entry that no longer occurs fails.
    - The ticket-ID name scan covers every file under `engine/`.
    - The synthetic-import exception table is empty and fails closed. A row may name only `engine.synthetic.corpus` and the five pinned names. At most one importer is allowed. The row must cite ADR-070 and ADR-071 and name exactly what its importer takes. The table must equal the module-map `import_exceptions` rows that record a dotted importer.
  - **Codec sole-owner guard.**
  - **Library entry points:** one parametrized test that replaces the six repeated checks.
  - **Support-import scan:** no test imports the moved support from a conftest or a test module.
- **Harness:**
  - `tests/harness/test_harness_config.py` and `tests/harness/test_pg_teardown.py` moved into `tests/harness/`. Their patch targets are now `tests.support.postgres`.
  - The probe file is renamed to `test_pg_session_probe.py`, and the probe checks that it tests this checkout's harness.
  - Added `test_pg_marker.py` and `test_django_config.py`.
- **Tests:**
  - The `_offline` suffixes are dropped (pure renames).
  - Every `ROOT = Path(__file__).resolve().parents[N]` is replaced by `REPO_ROOT`, and the packet constants by `packet()`.
  - The fund02 tests import `tests.support.codec_guard`.
  - The fund03 and admin conftests keep only `override_settings` layers.
- **Gates:**
  - `make lint` adds Prettier `--check`; mypy on `tools/` and `tests/support/` (the wire generator is annotated); and the review checker. The checker part runs `check_review.py inventory` and `map`, plus Ruff, format check and `mypy --strict` on `docs/engineering/review/`.
  - `make test` adds `test_check_review.py`.
  - CI already fetches full history; only a comment changed.
- **Docs:**
  - The `engine/__init__.py` docstring is now the package overview, with today's paths marked as moving.
  - `docs/README.md` has a "Start here" section; the research index is marked as history.
  - Updated: the architecture.md current layout and checks, the conventions gate list and checked rules, a dated AGENTS.md note, and the README lint line.

## Repair round after independent review (ADR-074)

- **Live map check:** `make lint` runs `check_review.py live`. Every Python module under `engine/` in the working tree must be a map row, a planned file, or inside a target package. `map` reads only the reviewed commit, so the contract's "unmapped module fails" control could not fire through it. With the seed, `map` still passes and `live` and `make lint` fail.
- **Pinned names:** each known edge and known internal import pins the exact names its importer takes. For a module import, these are the attributes read through it. A new name behind a listed pair fails, and a stale name fails too. The reviewer's probes are now seeded controls: `fund03.isolation` taking `install` from `fund02_1`, and `admin01a1.urls` taking another `fund03.identity` name.
- **Synthetic re-exports:** taking the case-harness names from the schema package outside it, either the 12 names `engine.data.data00f0` re-exports from `adapter`/`assignments`/`member_order` or `*`, is a synthetic import. The probe is the workbench importing `run_c202_adapter`.
- **Other fixes:**
  - A seeded stale internal-import control.
  - `import_module` imported under an alias counts as a dynamic import.
  - `ALLOWED` must equal module-map `allowed`.
  - A run-time `pg` rule catches `request.getfixturevalue("pg_dsn")`, checked through the wired root conftest in a subprocess session.
  - The root test compares resolved paths under a symlinked checkout.
- **AC1 corrected:** "conftest files declare fixtures only" is met for the moved cross-area support, not yet for area helpers (ADR-074 §7, D-CODEORG02-1 with each area's landing ticket).

## Design decisions (ADR-073)

- **Layer table:** packages map as a whole. A module maps on its own only where module-map gives it another layer and its package re-exports it.
- **`fund03.isolation`** stays with security until CODEORG04 moves it. Its imports of the installers therefore show up as the security → database edges that CODEORG04 must remove.
- **Known departures** each name the later of the importer's and the target's move tickets. A known edge can never cover a synthetic import, except the three pinned schema re-exports.
- **Django:** the base configuration is the one the full run already used, minus the four keys only the security tests need. Those four are now the security tests' per-test layer. When the workbench tests run alone they now use the same base as the full run.
- **Codec allowlist:** one table. `DUMPS_DIGEST_ALLOWLIST` and `DUMPS_DIGEST_SITES` are read-only views of it, so the existing adverse tests keep their assertions.

## Verification

- **Baseline at 667683d1:** lint 0; map PASS; 2556 pytest (incl. PG18) + 108 node + 31 Chromium; teardown 0.
- **After:** see the run ledger's Evidence log. Lint 0, including inventory, map, Prettier and mypy over 87 files. 2631 pytest collected, all passed. Review self-test 347 passed. 108 node and 31 Chromium passed. Teardown passed.
- **`check_review.py landed --ticket CODEORG02 --rev HEAD`:** PASS.
- **Run alone:** `pytest tests/engine/admin` 555 passed; `pytest tests/engine/foundation/fund03` 353 passed.
- **Collected test map** (`docs/build/reports/CODEORG02-proof/test-id-map.json`): 0 tests lost, 58 renamed or moved, new tests listed.
- **Scratch-copy controls** (`docs/build/reports/CODEORG02-proof/controls.json`): import identity is the copy.
  - All nine contract seeds fail: forbidden import, internal-module import, ticket-ID module, production import of `engine.synthetic`, a second importer in the table, a sixth name (`build_corpus`), a zero-file directory, a `hashlib` digest site, and an unmarked PG test (collection error).
  - 18 single-check removals each fail their control. The intact copy passes.
  - `check_review.py map` with an unmapped module fails.
- **Independent fresh-context review:** 1 major and 6 minor findings, all fixed with controls.
- **Repair round (ADR-074; run ledger "Repair round"):**
  - `make lint` exit 0, with `inventory`, `map` and `live` PASS.
  - `make test` exit 0: 2650 pytest passed, including PostgreSQL 18, with 0 skipped. The review self-test passed 356, node 108 and Chromium 31.
  - `make test-pg-teardown` exit 0.
  - Collected ids: 2631 → 2650, 0 lost.
  - At the repair commit, `check_review.py landed --ticket CODEORG02 --rev HEAD` PASS, and build-memory history mode over `origin/stevenvitali/enargeia-v09-codeorg02..HEAD` found no violations.
  - Run from the original checkout, `engine.__file__` is `/Users/stevenvitali/Enargeia/engine/__init__.py`.
  - Scratch-copy controls (`docs/build/reports/CODEORG02-proof/controls-repair.json`, script `controls_repair.py`):
    - Six seeds pass on the pushed head c949bd53 (the gaps) and fail after the repair.
    - The new wiring test fails on the old conftest.
    - Nine single-check removals each fail their control.
  - `make lint` with a seeded `engine/foundation/fund04/unmapped_new.py`: `map` PASS, `live` FAIL, exit 2.
- **CI:** read by the coordinator at the pushed head.

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 support package; no test/conftest import of moved support; conftests fixtures only | engineered | partly met: met for the moved support; area conftest helpers and test-to-test imports deferred (D-CODEORG02-1, ADR-074 §7) | `tests/support/`, `tests/conftest.py`, `test_support_imports.py` + controls |
| AC2 dependency (empty exception table), codec, entry-point tests pass and fail on seeds | engineered | met | `tests/architecture/*`, controls.json, controls-repair.json (pinned names, re-exports, stale internal entry) |
| AC3 Django configured once; subset and full runs pass | engineered | met | `tests/support/django.py`, `test_django_config.py`, subset and full runs |
| AC4 no `parents[N]` roots; pg hook; `landed` PASS | engineered | met | grep (only a package-dir `PACKAGE.parents[1]` remains), `test_pg_marker.py` (rule and wired hooks, incl. `getfixturevalue`), landed log |
| AC5 Prettier, mypy tools/support, review checker; suites and teardown; no lost test | engineered | met (CI pending coordinator) | Makefile (incl. `check_review.py live`), pyproject, logs, test-id map |
| AC6 universal phase gate | engineered | met | ADR-073, ADR-074, run ledger, BUILD_INDEX, LEDGER, removal controls, D-CODEORG02-1 |

Requirement ids: B45 and CODEORG02 AC1–AC6. No canonical REQ id changes owner.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
