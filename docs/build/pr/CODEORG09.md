# CODEORG09 — engine.schemas: one registry, one validator, pinned documents

PR-Identity: CODEORG09 · PR #pending · base stevenvitali/enargeia-v09-codeorg08 (while #47 is open) · draft

## Summary

The schema registry split by ticket (`engine/data/data00j0` + the registry/validator modules of
`engine/data/data00f0`) becomes `engine/schemas`, with one ordered selection table, one registry
accessor, one validator, one locked-singleton helper, the checkout locator `engine/checkout.py`
and one D201 contracts digest constant (the codec's). Behaviour is unchanged: a base-vs-head
differential over all 180 registered schemas, 696 `$ref`s, 2,340 generic and 90 adversarial
validations, `json_instance` conversions, the 83 C202 cases and the 30 DATA00F1 corpus records
shows no difference (and detects a seeded validator change). Requirement ids: B45; CODEORG09
AC1–AC4 (no canonical REQ id changes owner).

## What changed

- `engine/schemas/`: `documents` (C201, C202, D201, F2, D202; `SCHEMA_DOCUMENTS`), `selections`
  (`SELECTIONS`: 114 `DATA00J0` then 66 `DATA00F0` rows, `SelectionRow(document, selector,
  provenance)`; `SELECTION_INVENTORY`; `KEY_ORDER_RELAXED`), `registry` (`schema_registry()`,
  `register`, `SchemaRegistry` with `provenance`/`provenances`, `selection_problems`,
  `selection_inventory_problems`, `composition_problems`, `inventory_diff`), `shape` (public
  `SUBSCHEMA_*` vocabulary), `validator` (`schema_validator()`, `instance_problems` public, the
  jsonschema private API in one marked section, `ContextVar` `schema_validation_ref_memo`),
  `singleton` (`BuiltOnce`, `reset_for_tests(restore=None)`).
- `engine/checkout.py`: `repository_root()` by marker (`pyproject.toml` declaring
  `enargeia-engine` next to the `engine` package); `CheckoutNotFoundError(FileNotFoundError)`.
- `engine.database.storage.artifacts` imports `engine.codec.D201_CONTRACTS_SHA256`; the storage
  root no longer re-exports `D201_CONTRACTS_PATH`/`_SHA256`.
- `engine/data/data00f0` keeps only the C202 case harness; data00f1, the case harness and the
  workbench import `engine.schemas`.
- Tests: `tests/engine/data/data00j0/` → `tests/engine/schemas/`; data00f0 `test_validator.py`
  moved; its `test_registry.py`/`test_companion.py` merged into the files of the same name;
  `tests/support/schemas.py` (provenance slices, `closure_registry()`); new
  `tests/engine/schemas/test_checkout.py`; the data00f1 ownership guard forbids schemas
  submodules and allows the root; architecture tables updated.
- Docs: architecture.md current layout, AGENTS.md dated note, probe_support.py, ADR-088.

## Design decisions (ADR-088)

Provenance as a `Literal` field (refusal code `registrar` and messages kept); one accessor built
by the same `register` → `extend` sequence; DATA00J0-only registries are ordinary `register`
results; `composition_problems` requires the one registry's very entries; `inventory_diff` is the
shared comparison for CODEORG10B; the locator never searches above the package directory;
storage drops its D201 re-exports (one import path).

## Acceptance criteria → evidence

| AC | layer (required → achieved) | status | evidence |
|---|---|---|---|
| AC1 data00j0 gone; `engine/schemas`; `landed` PASS | engineered → engineered | met | `landed --ticket CODEORG09 --rev HEAD` PASS (295 problems at base) |
| AC2 one accessor, one validator, one D201 constant; identity; results equal | fixture-verified → fixture-verified | met | differential.json (9 sections equal, sensitivity shown); single-construction/reset tests; `test_the_d201_contracts_digest_is_written_once_in_engine` |
| AC3 no `parents[N]` in `engine/schemas`; suites; no lost test | engineered → engineered (offline legs) | met-pending-CI | `test_checkout.py`; offline 2681, frontend unit 108, Chromium 31; 3196 → 3214 collected, 0 lost (test-id-map.json); PostgreSQL legs from hosted CI |
| AC4 verification, controls, records | engineered → engineered | met | `make lint` PASS; 17/17 removal controls; ADR-088; architecture.md, AGENTS.md note; run ledger, BUILD_INDEX, LEDGER |

Stamped: B45; CODEORG09 AC1–AC4.

Details: docs/build/runs/CODEORG09.md#gap-table and `docs/build/reports/CODEORG09-proof/`.

## Verification

See docs/build/runs/CODEORG09.md#evidence-log. PostgreSQL legs: not run locally (Docker
unavailable, F-045); hosted CI at the pushed head is authoritative.

## In-ticket review

A fresh independent review found no major issue; its minor items (repeated pinned inventory,
`inventory_diff` repeats, one-registry property coverage) and nits are fixed in 3cd5698e with
removal controls (repair-controls.json); the differential still shows no difference.

## Deferrals

None opened or closed; locator notes for D-DATA00J0-1/-2, D-REPAIR01B-1/-2, D-DATA00F1-2,
D-SEM00F-2, D-CODEORG01-2, D-CODEORG03A-1 and D-CODEORG02-1.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
