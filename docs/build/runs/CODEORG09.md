# CODEORG09 — engine.schemas: one registry, one validator, pinned documents

Spec: docs/tickets/115m_CODEORG09__engine-schemas-package.md (incl. the 2026-11-26T06:27:26Z admission note and the 2026-11-26T06:27:26Z data00f1 ownership-guard routing note)
Base: f98fcaa8 (local tip of stevenvitali/enargeia-v09-codeorg09 at dispatch: CODEORG08 ready, CODEORG09 dispatched)
Branch: codeorg09-work in /Users/stevenvitali/Enargeia-wt/codeorg09 (coordinator pushes stevenvitali/enargeia-v09-codeorg09; PR base stevenvitali/enargeia-v09-codeorg08 while #47 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only (package merge and move, test moves/merges, docs). Phase 5.3 is the base-vs-head differential, the mounted workbench in Chromium and the wheel probe; PostgreSQL legs come from hosted CI (Docker unavailable, F-045)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T01:32:19Z (git reflog: branch codeorg09-work created)
Closed: 2026-11-27T02:20:33Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. No OPEN row is unblocked by this ticket (D-CODEORG01-2,
the regex dialect, is out of scope; D-CODEORG02-1's schemas part is CODEORG11A's; D-DATA00F1-2
waits for DATA02C). Locator notes appended for D-DATA00J0-1/-2, D-REPAIR01B-1/-2, D-DATA00F1-2,
D-SEM00F-2, D-CODEORG01-2, D-CODEORG03A-1 and D-CODEORG02-1. No row opened, none closed.

## Requirements

1. `engine/schemas/`: `documents`, `selections` (one table, provenance field), `registry`
   (`schema_registry()`, `extend` refusing re-registration), `shape` (public vocabulary),
   `validator` (`schema_validator()`; `ValidationIssue`/`json_instance`/`InstanceError` unchanged;
   private API isolated; ContextVar renamed); root `__all__`, one import path.
2. One locked-singleton helper, one reset seam per singleton; `schema_validator().registry is
   schema_registry()`.
3. `engine/checkout.py` `repository_root()` by marker; documents use it; checkout-only.
4. One D201 digest owner `engine.codec.conformance.D201_CONTRACTS_SHA256`; SQL copy stays.
5. data00f0 keeps only the case harness; consumers import `engine.schemas`.
6. Tests moved/merged into `tests/engine/schemas/`; the 114/66 assertions as the two provenance
   slices of the one table; the data00f1 ownership guard narrowed (routing note).

## Acceptance criteria

- AC1 `engine/data/data00j0/` gone; schemas package in place; `landed --ticket CODEORG09` PASS.
- AC2 one registry accessor, one validator, one D201 constant; singleton identity; results
  byte-equal on the full case run (fixture-verified).
- AC3 no `parents[N]` in `engine/schemas`; full suites pass, no lost test.
- AC4 verification green; removal-sensitive controls; B45 + ACs stamped; deferral rows; ADRs;
  architecture.md and AGENTS note; records advanced; clock dates; CI at pushed head; harness.

## Plan

1. Baseline in a separate base worktree (collect 3196; lint subset, `map` PASS; offline 2663).
2. git mv data00j0 → schemas (sources → documents) and the validator; merge the data00f0
   registry/selections/sources; one table; provenance rename; singleton helper; inventory_diff.
3. Locator, D201 constant, consumers (data00f0 harness, data00f1, workbench, storage).
4. Tests: mechanical import rewrite (scratch tool), fixtures, merges, assertion fixes, support.
5. New checks + controls; differential; id map; wheel probe; docs; ADR-088; closeout.

## Test matrix

| AC | tests / evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG09 --rev HEAD`; `test_dependency_rules.py` (layer table `engine.schemas`/`engine.checkout`, ticket-name table) |
| AC2 | `tests/engine/schemas/test_registry.py` (merged), `test_companion.py` (merged), `test_validator.py` (+ vocabulary agreement), `test_e1_repairs.py` and data00f0 `test_e1_repairs.py` (single construction, reset seams), `test_sources.py` (one D201 literal), storage `test_artifacts.py`; differential.json |
| AC3 | `test_checkout.py` (no `.parents[`; marker; locator used); `make test` legs; test-id-map.json |
| AC4 | `make lint`; controls.json; wheel-probe.json; original-checkout probe; build-memory validators |

## Progress

- Baseline recorded (above). Implementation and proof f7c7d099; in-ticket review fixes 3cd5698e; closeout last.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 package, modules per module-map | engineered | engineered | met | `landed` PASS at f7c7d099 (FAIL, 295 problems, at base); `git diff -M` shows the moves |
| D1 one ordered table, provenance field | engineered | engineered | met | `selections.SELECTIONS` (`SelectionRow.provenance`); test_companion: slices equal both companions, `SELECTIONS == closure + shared` |
| D1 `extend` refuses re-registration | engineered | engineered | met | refusal code/messages unchanged (differential; test_registry `...registrar...` tests) |
| D1 shape vocabulary public and shared | engineered | engineered | met | `shape.SUBSCHEMA_*`; registry `_schema_position` and validator `_subschemas` use them; `test_the_validator_walks_exactly_the_shape_vocabulary`; control `validator-subschema-walk-misses-map` |
| D1 validator names unchanged, private API isolated, ContextVar | engineered | engineered | met | `validator.py` marked section; `schema_validation_ref_memo`; differential: every result/issue equal |
| D1 root `__all__`, one path | engineered | engineered | met | `engine/schemas/__init__.py` (no submodule re-export); `test_public_names_exist` |
| D2 one singleton helper, seams, identity | engineered | engineered | met | `singleton.BuiltOnce`; concurrency tests (3 scenarios + one); reset-seam tests; controls `singleton-inner-recheck-removed`, `singleton-reset-ignores-restore` |
| D3 checkout locator by marker | engineered | engineered | met | `engine/checkout.py`; test_checkout (wrong/missing marker, no ancestor search, locator used by registry and validator); controls `checkout-*`, `documents-count-parents`; wheel probe |
| D4 one D201 digest constant | engineered | engineered | met | documents/artifacts import the codec constant; `test_the_d201_contracts_digest_is_written_once_in_engine` (4 holders at base); control `d201-digest-literal-repeated`, `d201-path-redefined-in-storage` |
| D5 data00f0 harness only, consumers repointed | engineered | engineered | met | data00f0 `__init__`; `landed` (no old module named); known edges unchanged |
| D6 tests moved/merged, 114/66 as slices | engineered | engineered | met | tests/engine/schemas; tests/support/schemas.py; test-id-map.json |
| Routing: ownership guard narrowed | engineered | engineered | met | test_ownership.py seeded/negative controls; controls `ownership-guard-not-narrowed`, `ownership-root-submodule-branch-off`, `ownership-forbids-the-root` |
| Results byte-equal, full case run | fixture-verified | fixture-verified | met | differential.json: 9 sections equal (180 entries, 696 refs, 2,340 generic, 90 adversarial, json_instance, 83 C202 cases, 30 corpus records, meta/ref agreement, memo 0); sensitivity shown |
| Patch targets intercept | engineered | engineered | met | `registry.register` (control `build-bypasses-register-patch-target`), `validator.SchemaValidator` (validator_builds == 1), `registry._BUILD`, `registry.shape_problems`, `validator._dialect_problems`, `documents.repository_root`, `factory.SCHEMA_DOCUMENTS` — each test's assertion requires interception |
| AC3 suites, no lost test | fixture-verified | fixture-verified (offline legs) | met-pending-CI | at 3cd5698e: offline 2681 passed (base 2663), frontend unit 108/108, Chromium 31/31; review self-test 356 (f7c7d099); collected 3196 → 3214, 0 lost (32 parametrized ids follow renamed data); PostgreSQL legs NOT run locally (F-045), hosted CI decides |
| Wheel probe | fixture-verified | fixture-verified | met | wheel-probe.json: support modes equal to base; registry/validator still refused as `source`/`source-path` outside the checkout |
| Out of scope respected | — | — | met | no validation result, refusal, digest or body changed; no regex alignment; harness, corpus, journey not moved; no regrouping; no dependency change |
| Operating rules | engineered | engineered | met | dates from `date -u`; protected records appended; CI read by the coordinator at push |
| B45 conventions/architecture | engineered | engineered | met | names by responsibility, `__all__`, immutable state, no I/O at import, checkout files via `engine.checkout`, tests mirror code; deviations in ADR-088 |

## Evidence log

- `make lint` at f7c7d099: PASS (ruff, format, mypy 112 files, wire, tsc/eslint, prettier, review
  checker inventory/map/live).
- Offline: base 2663 passed / 533 deselected; f7c7d099 2678 passed; 3cd5698e (after the review fixes) 2681 passed / 533 deselected. `make lint` PASS at both; after the full run at 3cd5698e the commit was amended only to restore the `SelectionProvenance` import in registry.py (an annotation; ruff, mypy, schemas tests and `landed` re-run: PASS).
- `pytest docs/engineering/review/test_check_review.py`: 356 passed. Frontend unit 108/108.
  `make test-browser`: 31/31 Chromium.
- `check_review.py landed --ticket CODEORG09 --rev HEAD`: PASS (base: FAIL, 295 problems).
- Controls (isolated copy, `engine.__file__` = the copy): 14/14 decisive (controls.json); review-fix controls 3/3 (repair-controls.json).
- Differential: equal on every section; seeded lone-surrogate mutation changes `adversarial` and
  `json_instance` (differential.json).
- Original checkout: `uv run --frozen python -c "import engine; print(engine.__file__)"` →
  `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Not run: PostgreSQL tests (incl. `tests/engine/schemas/test_catalog_pg.py`) and
  `make test-pg-teardown` (not owed: no PostgreSQL harness/path change).

## In-ticket independent review — fresh context, read-only

No major finding; approve with fixes. Fixed in 3cd5698e (ADR-088 §13): (1) a caller `inventory=` that repeats a row is now reported (it raised `ValueError` before); (2) `inventory_diff` gives no order index when either side repeats (docstring now true); (3) the former DATA00J0 properties (lookup identity, `require`, resolution, fresh copies, exact numbers) and the DATA00J0 companion oracle also run on the one registry; (4) `_SHARED_FIXTURES` written once; (5) tests import public names from `engine.schemas`; (6) the parent-walk guard also refuses `.parent.parent`; (7) the corrected test-id map (full ids) is committed. The reviewer's own base-vs-head check matched every entry, message and the C202 outcomes. Differential re-run after the fixes: equal on all sections.

## Evidence report

docs/build/pr/CODEORG09.md; proof files in docs/build/reports/CODEORG09-proof/. ci: pending
(coordinator records at push).
