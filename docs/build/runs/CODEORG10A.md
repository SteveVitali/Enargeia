# CODEORG10A — engine.synthetic: review journey and contract cases

Spec: docs/tickets/115n_CODEORG10A__engine-synthetic-review-journey-and-contract-cases.md (incl. the 2026-11-26T06:27:26Z admission and data00f1-guard notes, D-CODEORG03A-2 2026-11-26T12:09:03Z, CODEORG04 2026-11-26T16:18:28Z and CODEORG09 review 2026-11-27T02:37:57Z notes)
Base: edb4141a (local tip of stevenvitali/enargeia-v09-codeorg10a at dispatch; CODEORG09 #48 ready, unmerged)
Branch: codeorg10a-work in /Users/stevenvitali/Enargeia-wt/codeorg10a (coordinator pushes stevenvitali/enargeia-v09-codeorg10a; PR base stevenvitali/enargeia-v09-codeorg09 while #48 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only (package move, renames, guard retargets, docs). Phase 5.3 is the base-vs-head differential, the mounted workbench in Chromium and the wheel probe; PostgreSQL legs come from hosted CI (Docker unavailable, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T02:38:22Z (git reflog: branch codeorg10a-work created)
Closed: 2026-11-27T04:06:26Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. D-CODEORG03A-2's review-journey leg is this ticket's:
verified (the isdigit walk is gone, ADR-089 §6) and noted "ready to flip to DONE at the first
boundary dated after 2026-11-27" (the row is PARTIAL dated today; check-history refuses a same-day
flip, F-005). Locator notes appended for D-SEM00F-1/-2, D-DATA00F1-1/-4/-5 and D-CODEORG02-1. No
row opened.

## Requirements

1. `engine/synthetic/__init__.py` (realm docstring, `REALM`, no eager subpackage import);
   `review_journey/` (`load_journey`, `source`, `records`, `integrity`); `contract_cases/`
   (`check_contract_cases`, `CASE_ASSIGNMENTS`, `CASE_MEMBER_ORDER`; `conformance`,
   `assignments`, `member_order`); `__all__`, one import path (FOUNDATION-SRC-21).
2. Codec pointer/loader reuse; `parents[3]` → `engine.checkout`; realm/pin/URI owned once;
   distinct `Problem`/`SchemaAssignment` names (APP-09/-10/-20).
3. `engine/semantics/`, `engine/data/data00f0/` removed; data00f1 uses the new paths; the
   dependency rules forbid production imports of `engine.synthetic`, exception table empty;
   touched substring guards replaced by module-derived recursive scans.
4. Anti-forgery scaffolding moved unchanged; `conformance.py` docstring states the invariant (APP-25).
5. Tests → `tests/engine/synthetic/{review_journey,contract_cases}/`; child processes from
   `__name__`; new `tests/engine/synthetic/test_checkout.py`.
6. Consumer guards retargeted at `engine.synthetic.review_journey`, not vacuous (ADR-072 §1).
7. Notes: D-CODEORG03A-2 (journey.py:887), CODEORG04 (pending removed-edges assertion), CODEORG09
   (verify only the data00f1 `engine.schemas` reconciliation), CODEORG09 review (adopt
   `repository_root()`, scope checkout.py "the one way").

## Acceptance criteria

- AC1 old packages gone, new packages with roots, `landed` PASS (engineered)
- AC2 results/seals unchanged; guards rename-proof, removal-sensitive, retargeted non-vacuously;
  exception table empty (fixture-verified)
- AC3 full suites pass, no lost test (fixture-verified)
- AC4 verification, controls, ADRs, docs, records (engineered)

## Plan

1. Baseline (lint, landed FAIL 191, collection 3214, offline 2681, SHA-256), base differential.
2. `git mv` packages/tests; new root; renames; pins from `engine.schemas.C202`; locator.
3. Retarget guards via a shared `tests/support/imports.py` scan; rewrite dependency-rules tables.
4. Head differential, controls on an isolated copy, id map, wheel probe, docs, ADR-089, closeout.

## Test matrix

| AC | tests |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG10A`; `test_dependency_rules.py` (layer table, ticket names) |
| AC2 | moved journey/case suites unchanged; differential (15 sections); retargeted guards + seeded/vacuous controls; `test_integrity.py::test_inline_binding_*`; `test_checkout.py`; `test_a_seeded_removed_edge_is_reported` |
| AC3 | full offline suite, frontend unit, Chromium; collection diff + id map; hosted CI for pg |
| AC4 | `make lint`; controls.json (31); ADR-089; records |

## Progress

Baseline → move → guards → dependency rules → differential/controls → docs → in-ticket review → closeout.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 `engine/synthetic` root (`REALM`, no eager import), `review_journey`, `contract_cases`, `__all__` | engineered | engineered | met | `engine/synthetic/__init__.py`; package roots; `landed` PASS |
| D2 codec reuse; locator; pins once; distinct names | engineered | engineered | met | `source.py` (`C202_SOURCE` from `engine.schemas.C202`, `repository_root()`); `REALM` once; `IntegrityProblem`/`CaseProblem`/`ArtifactSchemaAssignment`/`JourneyPointerError`; provenance fields (ADR-089 §2–§5) |
| D3 old packages removed; dependency rule; exception table empty; substring guards replaced | engineered | engineered | met | `landed` PASS; `test_dependency_rules.py` (`KNOWN_EDGES` empty, `SYNTHETIC_IMPORT_EXCEPTIONS = ()`); controls `dep-*` |
| D4 anti-forgery moved unchanged; invariant docstring, ADR ids last | engineered | engineered | met | `conformance.py` docstring; differential `cases_real`/`cases_forged` equal |
| D5 tests moved; child processes from `__name__`; `test_checkout.py` | engineered | engineered | met | `tests/engine/synthetic/`; `SHARED_ROW`/`SHARED_VALUE`/`CONCURRENT_FIRST_ACCESS` built from module objects; `test_checkout.py` (4) |
| D6 data00f1 `test_ownership` retarget (+ `from engine.synthetic import review_journey`), vacuous fails | fixture-verified | fixture-verified | met | `FORBIDDEN_IMPORTS` names `review_journey.__name__`; `SUBMODULES` incl. synthetic; controls `own-*` |
| D6 schemas `test_consumers` AST realm guard, recursive | fixture-verified | fixture-verified | met | `test_no_schemas_module_imports_the_synthetic_fixture_realm`; controls `scon-*` (nested module, vacuous) |
| D6 `test_e1_repairs` §9 every form, unrelated `engine.synthetic` allowed, no stale marker | fixture-verified | fixture-verified | met | `review_journey_import_violations`; 9 forms; `landed` absent row PASS; controls `se1-*` |
| D6 remaining consumers: imports and fixture types only | engineered | engineered | met | data00f1 conftest/test_review, schemas test_companion/test_validator/§10 |
| D6 data00f1 `engine.schemas` entry (CODEORG09 reconciled) verified, not redone | engineered | engineered | met | entry `f"{schemas.__name__}."` unchanged; its seeded tests pass |
| Note D-CODEORG03A-2 | engineered | engineered | met | ADR-089 §6; `test_inline_binding_pointers_escape_their_tokens`; control `inline-binding-pointer-unescaped`; 72 inline mutations equal |
| Note CODEORG04 pending removed edges | engineered | engineered | met | `removed_edge_recurrences` + `test_a_seeded_removed_edge_is_reported` (8); controls `dep-removed-edge-*` |
| Note CODEORG09 review: `repository_root()`; checkout docstring scoped | engineered | engineered | met | `source.read_source`; `engine/checkout.py` docstring names CODEORG10B/12A; control `journey-counts-parents` |
| Patch target `conformance_module.copy` still intercepts | fixture-verified | fixture-verified | met | control `patch-target-copy-bound-at-import` |
| AC1 | engineered | engineered | met | `landed --ticket CODEORG10A` PASS on the work head (FAIL 191 at base) |
| AC2 | fixture-verified | fixture-verified | met | differential-summary.json: 15/15 sections equal (8,574 journey mutations, 7,668 with problems; 645 resolutions; 633 reference occurrences; 83 outcomes; 13 refusals); controls 31/31 |
| AC3 | fixture-verified | fixture-verified (offline) | met-pending-CI | offline 2717 passed; frontend unit 108; Chromium 31; 3214 → 3250, 298 renamed, 3 dropped by design (ADR-089 §2), 0 lost otherwise; pg legs hosted CI |
| AC4 | engineered | engineered | met | `make lint` 0; ADR-089; architecture.md, AGENTS.md note; probe_support.py; records |
| Layout preflight (B45): dependency rules, naming, test conventions | engineered | engineered | met | `tests/architecture/` green; names by responsibility; module-derived guards (rule 25) |
| Out of scope respected (corpus, scaffolding simplification, bytes, regrouping) | — | — | met | data00f1 untouched except one docstring; pins equal; round-named tests keep names |
| Operating rules (clock, CI at pushed head, layers, history, deferrals, reporting, context) | — | — | met | dates from `date -u`; `ci: pending`; layers above; append-only edits |

## Evidence log

- Baseline at edb4141a: `make lint` 0; `landed --ticket CODEORG10A` FAIL (191); offline 2681
  passed / 533 deselected; collection 3214; `map` PASS.
- Head: `make lint` 0 (`inventory`/`map`/`live` PASS); `landed --ticket CODEORG10A` PASS on a
  temporary commit and at 5c41a6bd; offline 2717 passed / 533 deselected; frontend unit 108/108;
  Chromium 31/31; `test_check_review.py` 356 passed.
- Differential (docs/build/reports/CODEORG10A-proof/differential.py, -summary.json): base tree
  (git archive edb4141a) vs work tree, each with `engine.__file__` asserted: 15/15 sections equal.
- Controls (controls.py/.json): 31/31 decisive on an isolated copy
  (`engine.__file__` = …/codeorg10a-scratch/controls/tree/engine/__init__.py).
- Collection: collect-before/after.txt, test-id-map.json (298 renamed, 3 dropped by design, 39 added).
- Wheel probe (wheel-probe.json): support modes equal to base; review journey still a
  `FixtureSourceError` `source-path` outside the checkout; new contract-cases import probe ok.
- Original checkout: `uv run --frozen python -c "import engine; print(engine.__file__)"` →
  /Users/stevenvitali/Enargeia/engine/__init__.py.
- PostgreSQL: not run locally (F-045; Docker not called). No PG harness/path change, so
  `make test-pg-teardown` is not owed.
- Build-memory validators: tree mode 0 violations (19 warnings) with the closeout staged; history (`--staged`) 1 violation, only the expected BUILD_INDEX `#pending` PR cell (the coordinator fills the PR number at push, as for CODEORG09); nothing else

## In-ticket independent review — fresh context, read-only

A fresh-context read-only reviewer (spec, diff and ADR only) found one major and five minor
items; behaviour preservation confirmed (refusals, journey results, resolution, 83 outcomes,
pins). Fixed in the implementation commit: (major) the §9 guard had lost the relative-submodule
form (`from ..synthetic.review_journey import …`): marker `synthetic.review_journey` and the form
"from relative submodule" added, control `se1-relative-submodule-marker-dropped`; (minor)
`tests/support/imports.py` now treats `__import__` `fromlist` entries as submodules and any
string constant that is a dotted `engine` module name as importable (seeded cases `fromlist`,
`name-held-in-a-constant`, `relative-import-module`; controls `imports-*`); ADR-089 §2 and the
id map no longer name `contract_cases.adapter`; the three dependency-rules tests named after the
removed re-export machinery are renamed (id map). Noted, not changed: `removed_edge_recurrences`
only fires if a removed importer is re-created (sound, narrow; the synthetic rule protects the
layout); data00f1 `_imports_of` is absolute-only and its walk pinned to six files (pre-existing;
CODEORG10B moves it and may adopt `reaching`).

## Evidence report

See the gap table and evidence log; PR body docs/build/pr/CODEORG10A.md. ci: pending (coordinator records at push).
