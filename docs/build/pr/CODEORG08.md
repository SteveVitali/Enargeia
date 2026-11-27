PR-Identity: CODEORG08

## Summary

CODEORG08 (115l, B45) moves the source-use policy authority from `engine/foundation/fund04` to
`engine/use_policy`, with modules by responsibility, and deletes the empty `engine/foundation`
package. The gate module owns the sealed outcomes and the one `_SEALED` seal; the registry's value
types move to `registry_records`, which removes the registry/entitlement import cycle;
`VersionRef` becomes `RecordVersion`; module tables are frozen; the packaged record schemas are
pinned by a new SHA-256 code pin (`cccb4fbb…5c47`, bytes unchanged) and read once on first use, so
importing the package reads no file; `$ref` fragments resolve through `engine.codec.resolve_pointer`.
No evaluation result, decision, record shape, schema-validation result, digest, identity, refusal
or error message changes (a base-vs-head differential shows 0 differences in 52,814 outcomes), and
the package still loads no Django. No alias is left. Decisions: ADR-086.

Requirement ids: **B45**; CODEORG08 **AC1–AC4**. No canonical REQ id changes owner.

## What changed

- **`engine/use_policy/`**: `evaluation.py` (`UseRequest`, `ContributingInput`, `evaluate_use`,
  `field_disposition`, identity adapters), `gate.py` (`Evaluation`, `Binding`, `GateFailure`,
  `Projection`, the `_SEALED` seal, `gate_failure`, `gate`, `release_policy`, `PolicySource`,
  `UNAVAILABLE_POLICY`), `registry.py` + `registry_records.py`, `records.py` (`RecordVersion`),
  `vocabulary.py` (was `catalog.py`; `MappingProxyType` tables; schema-derived enums resolved on
  first use), `scope_rules.py` (was `rules.py`), `entitlement.py`, `record_schemas.py` (was
  `schemas.py`; the closed policy-record validator, its boundary stated in the docstring; pinned
  lazy loader, `SCHEMAS` resolved on first use) + `record_schemas.json` (100% rename). The root
  `__all__` lists every public name (99); the schema-derived ones resolve lazily; it binds the
  function `gate` (the module is `engine.use_policy.gate`).
- **Removed**: `engine/foundation/` (its last subpackage left), `HISTORICAL_TORONTO_USE_DECISIONS`
  from production (now test data).
- **Tests**: `tests/engine/use_policy/` (fixture `policy_world`; `test_evaluation.py`,
  `test_gate.py`, `test_registry.py`, `test_record_schemas.py`, `test_sealing_limits.py`,
  `test_evaluation_row_identity_pg.py`, new `test_record_schema_loading.py` and
  `test_module_structure.py`); the conftest declares one fixture; `tests/support/use_policy.py`
  holds `World`, `Available` and the builders (the data00f0 corpus imports it);
  `tests/support/single_objects.py` holds the engine-module seal scan. Four assertions that could
  not fail now can (FOUNDATION-TESTS-16).
- **Guards**: `test_support_imports.py` adds the moved names and a fixtures-only rule for
  `tests/engine/use_policy/`; `test_dependency_rules.py` maps `engine.use_policy`, drops the
  `engine/foundation/fund04` ticket-name entry, and its internal-subpackage advice now names the
  public `engine.security` seam; `test_django_free_imports.py` imports `engine.use_policy`.
- **CODEORG07 review minors**: `snapshot` is out of the identity store's `__all__`; the seeded
  seal-leak control unbinds `engine.seeded_seal_leak`; ADR-085 §2's ADMIN02 wording is corrected
  in ADR-086 §10.
- **Docs**: ADR-086, ADR-087 (repair round) (+ index), architecture.md current layout, AGENTS.md dated note,
  `engine/__init__.py`, `probe_support.py` dated note, DEFERRALS notes.

## Design decisions (ADR-086)

1. The gate module holds `Evaluation`/`Binding`/`GateFailure` with the seal: the seal must be one
   object in `gate.py`, and an `Evaluation` in `evaluation.py` would need a two-way import.
2. PEP 562 names keep `ACTS`, `DIMENSIONS`, … and `SCHEMAS` spelled as before while making the load
   lazy; package modules read them at call time.
3. The pinned loader is the codec's `load_pinned_views` (no second loader); the validator keeps
   reading the stdlib view it always read.
4. `$ref` through the codec pointer: identical targets for every registered reference; differences
   only on malformed fragments no reference uses.

## Acceptance criteria → evidence

| AC | layer (required → achieved) | verdict | evidence |
|---|---|---|---|
| AC1 | engineered → engineered | met | `landed --ticket CODEORG08 --rev HEAD` PASS (264 problems at base); module-graph test + seeded cycles; `engine/foundation` gone |
| AC2 | engineered → engineered | met | code pin + changed-byte refusal; child-process lazy-load test; parse once under 8 threads; frozen-table and one-seal tests; 16/16 controls (`controls.json`) |
| AC3 | fixture-verified → fixture-verified (offline) | met; PostgreSQL legs pending hosted CI | offline 2628, frontend unit 108, Chromium 31; 3132 → 3161 collected, 0 lost; wheel probe; PostgreSQL legs: NOT run locally (Docker unavailable, F-045); verified by hosted CI at the pushed head (coordinator records the run id) |
| AC4 | engineered → engineered | met | `make lint` 0; `landed` PASS; 16/16 controls; differential 52,814 / 0 diffs; ADR-086; architecture.md, AGENTS note, DEFERRALS notes; run ledger, BUILD_INDEX, LEDGER; dates from the clock; ci: pending (coordinator records at push) |

## Verification

- `make lint` exit 0; `check_review.py landed --ticket CODEORG08 --rev HEAD` PASS; build-memory tree 0 violations.
- pytest offline: 2628 passed (533 pg deselected); frontend unit 108/108; Chromium 31/31.
- PostgreSQL legs: NOT run locally (Docker unavailable, F-045); verified by hosted CI at the pushed head (coordinator records the run id). `make test-pg-teardown` not required (no PostgreSQL harness or path change).
- Differential base vs head: 52,814 outcomes over 8 seeds, 0 differences (sensitivity control: 120).
- Removal controls: 16/16 (`docs/build/reports/CODEORG08-proof/controls.json`).
- Wheel probe outside the checkout equals CODEORG07's except the renamed module; the packaged JSON loads from the wheel.
- ci: pending (coordinator records at push).

## Repair round (ADR-087)

After the independent review and the second audit (no major findings):

- **Frozen schema view, enums bound once.** `SCHEMAS` and `sources()` are now deep-frozen
  (mappingproxies and tuples; `thaw(...)` gives plain JSON), so a write to the shared view is
  refused and cannot widen `vocabulary.ACTS`. Each schema-derived enum is resolved once under a
  lock and then bound, so `ACTS is ACTS`. Import still reads no file. Three equality tests now
  compare `thaw(...)`; one of them is data00j0's `test_consumers`.
- **Schema positions only.** `validate`, `enum_values` and `$ref` refuse fragments that do not
  name a schema (`#/$defs`, `.../type`, `.../properties`, `.../required/0`, …). The fail-open the
  pre-CODEORG08 walker had on these, and its array-index variant, are removed.
- **Import graph.** The cycle scan now reads absolute imports, root re-exports (resolved to their
  home modules), `..use_policy` imports and `import_module` with a literal name.
- **`gate`.** The root function keeps its name, and the module keeps its map path. The shadowing
  rules are documented in ADR-087 §5, architecture.md and the root docstring. A guard scan
  refuses `import engine.use_policy.gate` and dotted patch targets under it.
- **Nits.** The "parsed once" wording is corrected. `_LAZY` is immutable, and the frozen-table
  test now covers the root and private names.
- **Evidence.** The differential of the pushed head 5352f58e against the repair shows 53,024
  outcomes and 0 differences. All 14 of 14 removal controls behaved as expected
  (`repair-controls.json`). Fail-before evidence is in `repair-fail-before.txt`. `make lint`
  exits 0. Offline tests: 2663 passed. Frontend unit: 108 of 108. Chromium: 31 of 31. 3196
  tests are collected and none is lost. The PostgreSQL legs were not run locally (Docker hung,
  F-045); hosted CI runs them at the pushed head.

## Deferrals

- D-CODEORG03A-2 → PARTIAL (use-policy leg done; sem00f leg CODEORG10A).
- D-CODEORG02-1 → use-policy part done; stays OPEN (CODEORG12B).
- Locator notes: D-FUND04-1/-2/-3/-4/-6, D-REPAIR01A-1/-2, D-REPAIR01B-3, D-SEM00F-1.
- None opened.

Spec: docs/tickets/115l_CODEORG08__engine-use-policy-package.md

🤖 Generated with [Claude Code](https://claude.com/claude-code)
