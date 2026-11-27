# CODEORG08 — engine.use_policy: source-use policy authority

Spec: docs/tickets/115l_CODEORG08__engine-use-policy-package.md (incl. the 2026-11-26T06:27:26Z admission note, the 2026-11-26T12:09:03Z D-CODEORG03A-2 routing note and the 2026-11-26T23:40:14Z CODEORG07-review routing note)
Base: ee996e85 (local tip of stevenvitali/enargeia-v09-codeorg08 at dispatch: CODEORG07 review/audit recorded, CODEORG08 dispatched)
Branch: codeorg08-work in /Users/stevenvitali/Enargeia-wt/codeorg08 (coordinator pushes stevenvitali/enargeia-v09-codeorg08; PR base stevenvitali/enargeia-v09-codeorg07 while #46 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only (package move and split, test regrouping, docs). Phase 5.3 is the full PostgreSQL suite, the mounted workbench in Chromium, the base-vs-head differential corpus, the scratch-copy controls, the child-process lazy-load and Django probes, the patch-target probe and the wheel probe outside the checkout.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T23:41:10Z (git reflog: branch codeorg08-work created)
Closed: 2026-11-27T00:49:25Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. Unblocked here: the use-policy leg of D-CODEORG03A-2
(the `$ref` walker; row → PARTIAL, the sem00f leg stays CODEORG10A's) and the use-policy part of
D-CODEORG02-1 (row stays OPEN for CODEORG12B's general scan). Locator notes appended for
D-FUND04-1/-2/-3/-4/-6, D-REPAIR01A-1/-2, D-REPAIR01B-3 and D-SEM00F-1. No row opened, none
closed. Not touched: D-CODEORG03A-3's own "ready to flip after 2026-11-26" (CODEORG03B's record;
the coordinator's boundary decides).

## Requirements

1. `engine/use_policy/` per module-map: `evaluation`, `gate` (gate and `_SEALED`, one object),
   `registry` + `registry_records` (cycle removed), `vocabulary`, `records` (`VersionRef` →
   `RecordVersion`), `scope_rules`, `entitlement`, `record_schemas` + `record_schemas.json`;
   `__all__` in the root, one import path per symbol.
2. Frozen module tables; `record_schemas.json` loaded lazily once, verified against the new
   SHA-256 code pin before parsing; `HISTORICAL_TORONTO_USE_DECISIONS` to the tests.
3. `record_schemas` docstring states the policy-record validator boundary (vs `engine.schemas`,
   lone-surrogate divergence, REPAIR01A F-030).
4. `engine/foundation/__init__.py` deleted; no consumer names `engine.foundation`.
5. Tests → `tests/engine/use_policy/`; `World`/`Available` → `tests/support/use_policy.py` (data00f0
   imports it there); tautological/no-op assertions fixed; storage-seam test renamed by behaviour;
   fixture `world` → `policy_world`.
6. Routing notes: `$ref` walker → `engine.codec.resolve_pointer` with identical targets for every
   registered `$ref`; INTERNAL_SUBPACKAGES advice → `engine.security`; ADR-085 §2 mismatch in this
   ADR; optional: `snapshot` out of the store's `__all__`, seeded leak unbound.

## Acceptance criteria

- AC1 `engine/foundation/` gone; `engine/use_policy/` exists; `landed` PASS; registry/entitlement cycle gone.
- AC2 record-schema resource pinned and lazily loaded; tables frozen; seals single objects.
- AC3 full suites and the wheel probe pass with no lost test (fixture-verified).
- AC4 verification green; removal-sensitive controls; B45 + ACs stamped; deferrals; ADRs; architecture.md and AGENTS note; records advanced; dates from the clock; CI at pushed head; harness in header.

## Plan

1. Baseline: collected inventory (3132), resource SHA-256, `map` PASS, base lint/offline suite.
2. Move files (git mv; JSON 100% rename), split `evaluate` → `evaluation` + `gate`, value types →
   `registry_records`, rename `VersionRef`, freeze tables, lazy pinned loader, PEP 562 names, root.
3. Repoint consumers (data00f0/data00j0/sem00f/security tests, architecture tables), support
   module, fixtures-only conftest, assertion fixes, renames.
4. New checks: loading/pin/laziness/parse-once/`$ref` identity; frozen tables, module graph, one
   seal; fixtures-only rule; advice fix; seeded-leak cleanup.
5. Evidence: differential, controls, id map, patch targets, wheel probe. 6. Docs, ADR-086, notes.
7. Final verification, closeout.

## Test matrix

| AC | tests |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG08 --rev HEAD`; `test_module_structure.py::test_the_module_graph_has_no_cycle` (+ seeded cycles); `test_dependency_rules.py` (layer table `engine.use_policy`) |
| AC2 | `test_record_schema_loading.py` (code pin, changed-byte refusal, loader refusal, child-process lazy load, parse once under 8 threads, read-only view, `$ref` identity, escaped tokens); `test_module_structure.py` (frozen tables, one seal, owners' objects) |
| AC3 | `make test` (Python incl. PostgreSQL, frontend unit, Chromium); `test-id-map.json`; wheel probe |
| AC4 | `make lint`, `make test-pg-teardown`, `controls.json`, original-checkout probe, build-memory validators |

## Progress

- Baseline recorded (collect 3132; `map` PASS; resource `cccb4fbb…5c47`; base ruff/format/mypy/map/live green; base offline 2599 passed). Docker Desktop was unresponsive from the start of the run (CLI and socket hung), so the base PostgreSQL suite was not run before changes.
- Implementation e3eb19d4; docs/proof 055338b5; seal-scan fix 386163ab; closeout last.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 package layout per module-map | engineered | engineered | met | `landed` PASS (264 problems at base); files in engine/use_policy/; `git diff -M` shows the JSON as a 100% rename |
| D1 `gate.py` owns gate + `_SEALED` | engineered | engineered | met | `gate.py`; `test_the_seal_is_one_object_bound_only_by_the_gate` (holders == {gate}); control `second-seal-binding` |
| D1 cycle removed | engineered | engineered | met | `registry_records.py`; `test_the_module_graph_has_no_cycle` + 3 seeded cycles; control `registry-entitlement-cycle` |
| D1 `RecordVersion` | engineered | engineered | met | `records.RecordVersion` (module-map symbol row; landed PASS); F1 definition name `VersionRef` kept |
| D1 root `__all__`, one path | engineered | engineered | met | `engine/use_policy/__init__.py` (99 names, no submodule re-export); ADR-086 §7 (the root binds the function `gate`) |
| D2 frozen tables | engineered | engineered | met | `MappingProxyType` tables; `test_every_public_module_table_is_immutable` + seeded control; control `mutable-table` |
| D2 pinned, lazy, parsed once | engineered | engineered | met | `RECORD_SCHEMAS_SHA256`; `load_pinned_views` before parse; child-process test; 8-thread test; controls `eager-load-at-import`, `pin-not-checked`, `not-cached` |
| D2 Toronto table to tests | engineered | engineered | met | `tests/support/use_policy.py`; packet equality test unchanged in intent |
| D3 validator boundary docstring | engineered | engineered | met | `record_schemas.py` docstring; differential: validator results identical incl. lone surrogates; `test_fund04_accepts_only_non_json_mutants_f0_refuses` unchanged and passing |
| D4 `engine/foundation` gone, no consumer | engineered | engineered | met | `git grep engine.foundation` only in history records, the module map/findings, and the ADR-069 §5 literal-path tests |
| D5 tests, support, fixes, renames | engineered | engineered | met | `tests/engine/use_policy/`; fixtures-only rule (controls `fixtures-only-area-rule-off`, `world-not-a-moved-name`); four assertions strengthened (controls `lifecycle-walk-stops-early`, `fixture-resource-not-synthetic`, `unknown-owner-not-recorded`; the row read-back is PG) |
| Routing: `$ref` via codec pointer | engineered | engineered | met | `_resolve_in`; identity over every registered ref; escaped-token test; control `unescaped-ref-walker`; D-CODEORG03A-2 → PARTIAL |
| Routing: INTERNAL_SUBPACKAGES advice; ADR-085 §2 | engineered | engineered | met | `public_seam`; seeded case; control `internal-subpackage-advice-names-the-subpackage`; ADR-086 §10 |
| Routing (optional): `snapshot`, seeded leak | engineered | engineered | met | store `__all__`; `vars(engine).pop` + assertion; control `seeded-leak-left-bound` |
| No Django on import | engineered | engineered | met | `test_django_free_imports.py` names `engine.use_policy`; control `evaluator-loads-django` |
| Dependency rule `use_policy → control, codec` | engineered | engineered | met | layer table; control `evaluator-imports-security` |
| Preserve results/records/digests/errors | engineered | fixture-verified | met | differential.json: 52,814 entries, 0 differences, sensitivity 120 |
| AC3 suites, no lost test | fixture-verified | fixture-verified (offline legs) | met-pending-CI | offline 2628 passed (base 2599), frontend unit 108/108, Chromium 31/31; 3132 → 3161 collected, 0 lost (test-id-map.json); PostgreSQL legs: NOT run locally (Docker unavailable, F-045); verified by hosted CI at the pushed head (coordinator records the run id) |
| Wheel probe | fixture-verified | fixture-verified | met | wheel-probe.json: equal to CODEORG07's except the renamed module value; resource probe reads 4 documents from the wheel |
| Out of scope respected | — | — | met | no policy reading, reason code, gate semantics, validator consolidation, dependency or other ticket's package changed |
| Operating rules (clock, CI at pushed head, layers, history, deferrals, reporting) | engineered | engineered | met | dates from `date -u`; CI is the coordinator's at push; protected records appended only |
| Conventions/architecture (B45 preflight) | engineered | engineered | met | names by responsibility, `__all__`, frozen state, no I/O at import, pinned resource with loader, tests mirror code, support not collected; deviations in ADR-086 |

## Evidence log

- Baseline (ee996e85): collected 3132 (`collect-before.txt`); `map` PASS; `landed --ticket CODEORG08` FAIL 264; resource `cccb4fbb…5c47` (`resource-sha256.txt`); base ruff/format/mypy/map/live green; base offline suite 2599 passed, 533 pg deselected. Base PostgreSQL suite not run (Docker unavailable from the start, F-045).
- Head (386163ab + closeout): `make lint` exit 0 (ruff, format, mypy strict, wire check, ESLint, Prettier, review ruff/mypy, `inventory`/`map`/`live` PASS); `landed --ticket CODEORG08 --rev HEAD` PASS (0 problems); offline pytest 2628 passed, 533 pg deselected; `npm run test:unit` 108/108; `make test-browser` 31/31 Chromium; collected 3161, 0 lost (`test-id-map.json`: 165 renamed, 29 added).
- PostgreSQL legs: NOT run locally (Docker unavailable, F-045); verified by hosted CI at the pushed head (coordinator records the run id). `make test-pg-teardown` not required: CODEORG08 changes no PostgreSQL harness or path code (coordinator decision).
- Differential (`differential.json`, driver `differential.py`): 8 seeds, 52,814 traced outcomes base vs head, 0 differences; sensitivity control (one validator rule patched off) 120 differences.
- Controls (`controls.json`, `controls.py`): 16/16 as expected (intact passes; 15 mutations each fail their check), copy `engine.__file__` verified per control.
- New tests ×20 repeated: all green (parse-once under 8 threads, child-process lazy load).
- Patch targets (`patch-targets.txt`): `record_schemas._date_time`, `_resource_bytes`, `_parse_documents` intercept.
- Wheel (`wheel-probe.json`): `uv build --wheel --offline`, `--no-deps` venv outside the checkout, locked deps via .pth, `python -I`: equal to CODEORG07's except the renamed module value; `engine.use_policy.SCHEMAS` reads 4 documents from the installed wheel.
- Original checkout (UV_PROJECT_ENVIRONMENT unset): `engine.__file__` = /Users/stevenvitali/Enargeia/engine/__init__.py.
- Build-memory: tree mode 0 violations (18 warnings, none on files this ticket added); history mode on the staged closeout.
- Host note: `make setup`'s Playwright install removed old shared browser builds (chromium-1234, headless_shell-1234, ffmpeg-1011) from ~/Library/Caches/ms-playwright.
- ci: pending (coordinator records at push)

## Evidence report

See docs/build/pr/CODEORG08.md (the PR body).

## Repair round — 2026-11-27T01:17:06Z

Harness: claude-code/claude-opus-5-5/subagent (bounded repair worker). Base: origin/stevenvitali/enargeia-v09-codeorg08 at 5352f58e (draft PR #47); work branch `codeorg08-fix` in /Users/stevenvitali/Enargeia-wt/codeorg08-fix. Inputs: the independent review and the second audit (no major findings; their differentials 0 diffs). Decisions: ADR-087 (ADR-086 is pushed and unchanged). No PHASE LOG entry and no CURRENT STATE change; the coordinator records the round.

| # | Finding (source) | Outcome | Evidence |
|---|---|---|---|
| 1 | Enums re-resolved on every access; `SCHEMAS` only top-level read-only, so a nested write widened `vocabulary.ACTS` (review + audit) | fixed | `record_schemas._frozen`: `SCHEMAS`/`sources()` deep-frozen (mappingproxies/tuples, the `records.freeze` representation; ADR-087 §1 records the choice and its cost: no `isinstance(dict)`/`json.dumps`/`deepcopy`/`pickle`, use `thaw`); `vocabulary.__getattr__` resolves under a lock and binds each name once (§2). Tests: frozen-all-the-way-down, write-refused-and-ACTS-unchanged, 8-thread first use = 1 parse + 1 resolution, `ACTS is ACTS is policy.ACTS`. Import reads no file (child-process test unchanged). In-repo consumers checked: none uses `json.dumps`/`deepcopy`/`pickle`/`isinstance(dict)` on the view; three equality tests now compare `thaw(...)` (listed in ADR-087 §1, one is data00j0's, flagged) |
| 2 | `validate`/`enum_values` accept non-schema fragments (`.../required/0`, `#/$defs`, `.../type`, `.../properties`) (audit) | fixed | `_resolve_in` requires a schema position (document, `$defs`/`properties` member, `anyOf`/`oneOf` item, `items`) and a mapping, else `ValueError("… does not name a schema")`; 9 refused fragments, 5 positive positions, a `$ref` case. Fail-before on 5352f58e: all four named fragments accepted (`repair-fail-before.txt`) |
| 3 | `import_graph` misses absolute/indirect forms (review) | fixed | every import made absolute (any level), root re-exports resolved to home modules from the root's own imports, `import_module("<literal>"[, __package__])` read; seven seeded forms + `test_root_re_exports_resolve_to_their_home_modules`; the real graph still has no cycle |
| 4 | Root function `gate` shadows the `gate` module (review) | kept, documented, guarded | ADR-087 §5: module path fixed by the module map, function name by architecture.md and the DEFERRALS locator note, a second name would be two import paths. Pinned behaviour test; scan of engine/tests/tools/review refuses `import engine.use_policy.gate` and dotted string targets under it (0 in repo); seeded controls. Root docstring and architecture.md state the rules |
| nit | "parsed once" wording | fixed | docstring: read at most once per process; pin, strict parse, then stdlib `json` |
| nit | root `_LAZY` mutable | fixed | `MappingProxyType`; the frozen-table test now scans the root and private names (dunders aside) and asserts `_LAZY`/`_SCHEMA_ENUMS` refuse writes; seeded public/private/root controls |

- Differential pushed 5352f58e vs repair tree (`repair-differential.json`, driver `differential.py` in head mode for both, 8 seeds as before): 53,024 outcomes, 0 differences; the repair tree copy was verified identical to the worktree's `engine/`.
- Removal controls (`repair-controls.json`, driver `repair-controls.py`): 14/14 as expected (intact 250 passed; 13 mutations each fail their tests), each copy's `engine.__file__` realpath inside the copy.
- `make lint` exit 0 (ruff, format, mypy strict, wire check, ESLint, Prettier, review ruff/mypy, `inventory`/`map`/`live` PASS).
- Offline pytest (`-m "not pg"`): 2663 passed, 533 deselected. Frontend unit 108/108. `make test-browser` Chromium 31/31. Collected 3196 (was 3161): 36 added, and `test_a_seeded_mutable_table_is_reported` is now parametrized (`[public]`, `[private]`, `[package-root]`), so none is lost.
- PostgreSQL legs: NOT run locally (Docker Desktop hung, F-045; not called); hosted CI runs them at the pushed head (coordinator records the run id).
- `check_review.py landed --ticket CODEORG08 --rev HEAD` PASS (0 problems) and `live` PASS at the repair commit (before this ledger line was added); build-memory history mode over origin/stevenvitali/enargeia-v09-codeorg08..HEAD: no violations (0 warnings; 657 protected lines judged).
- Original checkout (UV_PROJECT_ENVIRONMENT unset): `engine.__file__` = /Users/stevenvitali/Enargeia/engine/__init__.py.
- ci: pending (coordinator records at push)
