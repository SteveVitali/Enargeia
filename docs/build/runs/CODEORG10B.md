# CODEORG10B — engine.synthetic: corpus and generation inputs

Spec: docs/tickets/115n_CODEORG10B__engine-synthetic-corpus-and-generation-inputs.md (incl. the 2026-11-26T06:27:26Z admission, CODEORG09 review 2026-11-27T02:37:57Z and CODEORG10A review 2026-11-27T04:27:18Z notes)
Base: f42b581c (local tip of stevenvitali/enargeia-v09-codeorg10b at dispatch; code equal to CODEORG10A's 0c67379e, CI run 45938229087 success; #49 ready, unmerged)
Branch: codeorg10b-work in /Users/stevenvitali/Enargeia-wt/codeorg10b (coordinator pushes stevenvitali/enargeia-v09-codeorg10b; PR base stevenvitali/enargeia-v09-codeorg10a while #49 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only (package move, renames, guard rewrite, docs). Phase 5.3 is the base-vs-head differential, the mounted workbench in Chromium and the wheel probe; PostgreSQL legs come from hosted CI (Docker unavailable, F-045; not called)
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T04:27:44Z (git reflog: branch codeorg10b-work created)
Closed: 2026-11-27T05:06:35Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. No OPEN row is unblocked by this ticket: D-DATA00F1-1..6
keep their owners (SEM02A, DATA02C, REC.2, DATA03B/DATA08/PROOF04, REC.2, REC.2). Locator notes
appended for D-DATA00F1-1..6 (new paths and names; the one reason-text change). No row opened or
closed.

## Requirements

1. `engine/synthetic/corpus/` (`build_corpus`; `specs`, `factory`, `references`, `sources`,
   `generation_inputs` with `prepare_generation_inputs`, `GenerationInputs`,
   `GenerationInputsError`, `resolve_historical_scope_vector`, `HistoricalScopeUnavailable`);
   `__all__` at the root, one import path per symbol (FOUNDATION-SRC-21).
2. `parents[3]` → `engine.checkout`; pins and URIs owned once; distinct error/problem names;
   `Callable` instead of `report: Any`; the corpus inventory diff uses `engine.schemas.inventory_diff`.
3. `engine/data/` removed (APP-27); production imports of `engine.synthetic` still forbidden, the
   exception table empty; touched guards derive names from module objects and walk recursively.
4. Anti-forgery scaffolding moved unchanged; `corpus/factory.py` docstring states its invariant.
5. Tests → `tests/engine/synthetic/corpus/`; `tests/engine/synthetic/test_checkout.py` gains the
   `build_corpus` and `prepare_generation_inputs` cases.
6. Coordinator notes: rename the `_UNREGISTERED` reason text (recorded output change, pinned
   expectation); adopt `repository_root()`; rename `f0_validated`/probe labels where owned (or
   route); ownership guard on `tests/support/imports.reaching` with seeded controls per form; fix
   the stale SEM00F `load_fixture` docstring of the resolver.

## Acceptance criteria

- AC1 `engine/data/` gone; `engine/synthetic/corpus` exists; `landed --ticket CODEORG10B` PASS.
- AC2 fixture conformance results and identity seals unchanged; guards rename-proof and
  removal-sensitive; the synthetic-import exception table empty.
- AC3 full suites pass with no lost test.
- AC4 verification green; removal-sensitive controls; B45 and ACs stamped; deferrals; ADRs;
  architecture.md and AGENTS.md; run ledger, PR body, BUILD_INDEX, LEDGER; clock, CI at the
  pushed head, no living-record pins, protected records only appended, harness in the header.

## Plan

1. Baseline: collection (3250), `landed` FAIL (207), `map` PASS, base differential.
2. `git mv` the modules and tests; rename symbols; checkout locator; `inventory_diff`; `Report`
   alias; provenance fields; docstrings.
3. Rewrite the ownership guard on the shared scan; retarget dependency-rules, codec and pointer
   consumers; checkout cases; pinned reason test.
4. Head differential, controls on an isolated copy, id map, wheel probe, docs, ADR-090, review,
   closeout.

## Test matrix

| AC | Tests / evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG10B` (FAIL 207 at base → PASS); `map`/`live` PASS |
| AC2 | differential (18 sections); `test_corpus.py`, `test_a3.py`, `test_adverse.py`, `test_review.py`, `test_recheck.py`, `test_second_audit.py`; ownership guard + seeded controls; `test_dependency_rules.py`; controls.json |
| AC3 | offline suite, review self-test, frontend unit, Chromium; collection before/after + id map; hosted CI for pg |
| AC4 | `make lint`; ADR-090; docs; build-memory validators; closeout records |

## Progress

Baseline → move → names → guards → consumers → differential/controls → wheel probe → docs → in-ticket review → closeout.

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 `engine/synthetic/corpus/` with the named modules and the five exception names at the root | engineered | engineered | met | engine/synthetic/corpus/__init__.py `__all__`; `landed` PASS (target symbols defined, entry point `build_corpus`) |
| D1 one import path per symbol (FOUNDATION-SRC-21) | engineered | engineered | met | root lists no module names; tests import submodules explicitly |
| D2 `parents[3]` → `engine.checkout` | engineered | fixture-verified | met | sources.py `read_bytes` (repository_root default); test_checkout.py 3 new cases; control `chk-corpus-counts-parents` |
| D2 pins/URIs owned once | engineered | engineered | met | REALM from `engine.synthetic`; C202/D201/D202 from `engine.schemas`; differential CORPUS URIs equal |
| D2 distinct names per concept (APP-09) | engineered | engineered | met | ADR-090 §2 (CorpusSourceError, CorpusPointerError, LoadedSource, CorpusProblem, CorpusSchemaAssignment, *_QUALIFICATION, corpus_inventory_problems) |
| D2 `Callable` for `report: Any` (APP-23) | engineered | engineered | met | factory.py `Report`; mypy strict clean |
| D2 one inventory diff (APP-11) | engineered | fixture-verified | met | `corpus_inventory_problems` uses `inventory_diff`; differential inventory section equal (8 cases); control `inventory-diff-order-off` |
| D3 `engine/data/` removed (APP-27) | engineered | engineered | met | `landed` delete rows; tree has no engine/data |
| D3 production never imports `engine.synthetic`; exception table empty | engineered | engineered | met | test_dependency_rules.py green; controls `dep-seeded-production-import-of-*` |
| D3 touched guards module-derived, recursive | engineered | engineered | met | test_ownership.py (`reaching`, rglob, non-empty set, vacuous-target test); controls `own-*` (12), `imports-dunder-package-unresolved` |
| D4 scaffolding unchanged; factory docstring states the invariant (APP-25) | engineered | engineered | met | `_SEALED`/`_seal_content`/`_same`/`_exact_records` unchanged in diff; factory.py docstring first paragraph |
| D5 tests moved; child-process strings from `__name__` | engineered | engineered | met | tests/engine/synthetic/corpus/; no corpus test builds child-process code (ADR-090 §13) |
| D5 test_checkout gains build_corpus/prepare_generation_inputs cases | fixture-verified | fixture-verified | met | 3 new tests; controls `chk-*` |
| Note: `_UNREGISTERED` renamed as recorded output change with pinned expectation | fixture-verified | fixture-verified | met | ADR-090 §3; `test_an_unregistered_declared_schema_is_recorded_with_its_current_owner`; control `reason-text-reverted`; differential: only these 2 notes differ |
| Note: `f0_validated` / probe labels | engineered | engineered | met (FixtureCorpus) / routed | `schema_validated`; CaseReport/CaseOutcome field and baseline probe labels kept and routed (ADR-090 §14) |
| Note: ownership guard on `reaching` with seeded controls per form | engineered | engineered | met | 20 seeded parametrizations + nested walk test; controls `own-*` |
| Note: stale SEM00F `load_fixture` docstring in the resolver | engineered | engineered | met | references.py module docstring names `review_journey.load_journey` |
| AC1 | engineered | engineered | met | `landed --ticket CODEORG10B` PASS (snapshot commits and the implementation commit) |
| AC2 | fixture-verified | fixture-verified | met | differential-summary.json 18 sections, only the 2 intended notes differ (8,813 values); passed True, 28 unresolved, closure 71 (51/11/9), historical raises, 83 contract cases; controls 28/28 |
| AC3 | fixture-verified | fixture-verified (offline) | met-pending-CI | offline 2738 passed / 533 deselected; review self-test 356; frontend unit 108; Chromium 31; 3250 → 3271, 139 renamed, 21 added, 0 lost; pg legs hosted CI |
| AC4 | engineered | engineered | met | `make lint` 0; ADR-090; architecture.md, AGENTS.md note; probe_support.py; DEFERRALS notes; records |
| Layout preflight (B45): dependency rules, naming, test conventions | engineered | engineered | met | `tests/architecture/` green; names by responsibility; module-derived guards (rule 25) |
| Out of scope respected (journey/contract cases, scaffolding simplification, bytes/pins/oracle, regrouping) | — | — | met | contract_cases untouched; pins equal (resource-sha256.txt); test file/function names kept |
| Operating rules (clock, CI at pushed head, layers, history, deferrals, reporting, context) | — | — | met | dates from `date -u`; `ci: pending`; layers above; append-only edits |

## Evidence log

- Baseline at f42b581c: collection 3250 (138 in tests/engine/data/data00f1); `landed --ticket
  CODEORG10B` FAIL (207); `map` PASS. Base code equals CODEORG10A's 0c67379e (only build-memory
  records differ), whose hosted CI run 45938229087 passed incl. pg, and whose local run recorded
  lint 0, offline 2717, frontend unit 108, Chromium 31, review self-test 356.
- Implementation commit 94758e00 (`landed --ticket CODEORG10B --rev HEAD` PASS).
- Head: `make lint` 0 (`inventory`/`map`/`live` PASS); `landed --ticket CODEORG10B` PASS on
  snapshot commits of the work tree; offline 2738 passed / 533 deselected; review self-test 356
  passed; frontend unit 108/108; Chromium 31/31.
- Differential (docs/build/reports/CODEORG10B-proof/differential.py, compare.py,
  differential-summary.json): base snapshot (git archive f42b581c) vs work tree, `engine.__file__`
  asserted in each: 18 sections; only `CORPUS` differs, in exactly the two intended notes. It
  caught one regression during the move (two leftover `FixtureSourceError` raises in
  `load_sources`, a `NameError`), fixed before any test ran.
- Controls (controls.py/.json): 28/28 decisive on an isolated copy
  (`engine.__file__` = …/scratch-10b/controls/tree/engine/__init__.py): 13 ownership-guard and
  shared-scan, 2 checkout, 1 reason text, 1 inventory diff, 3 dependency rules, 8 patch-target
  interception.
- Collection: collect-before/after.txt, test-id-map.json (139 renamed, 21 added, 0 lost).
- Wheel probe (wheel-probe.json): support modes equal to base label by label; the corpus sources
  stay checkout-only (`CorpusSourceError` `source-path` outside the checkout, formerly
  `FixtureSourceError`); `prepare_generation_inputs` imports from the wheel.
- Resources: none moved; the seven read documents unchanged and equal to their pins
  (resource-sha256.txt).
- Original checkout: `uv run --frozen python -c "import engine; print(engine.__file__)"` →
  /Users/stevenvitali/Enargeia/engine/__init__.py.
- PostgreSQL: not run locally (F-045; Docker not called). No PG harness/path change, so
  `make test-pg-teardown` is not owed.
- Build-memory validators: tree mode 0 violations (19 warnings) with the closeout staged; history (`--staged`) 1 violation, only the expected BUILD_INDEX `#pending` PR cell (the coordinator fills the PR number at push, as for CODEORG10A); nothing else

## In-ticket independent review — fresh context, read-only

A fresh-context read-only reviewer (contract, diff and proof only) confirmed behaviour
preservation (seal and `passed`, `EXPECTED_UNRESOLVED`, every problem string, constants, read
paths, no import-time I/O, `inventory_diff` equivalence) and found no major code issue; its one
major item (ADR-090 missing) was a timing artefact: the ADR was written after its snapshot.
Fixed before commit: the shared scan resolves `import_module("..x", __package__/__name__)`
(seeded cases, control `imports-dunder-package-unresolved`); a test asserts the five exception
names are public names of the corpus (control `dep-exception-name-renamed-in-corpus`);
`test_checkout` uses `generation_inputs.A3_BINDING`; the corpus conftest uses `REALM`; the
ownership docstring points to the codec guard. Recorded in ADR-090, not changed: the
`not a sealed f0-validated build` detail (§4), the contract cases' `f0_validated` (§14, routed),
`CorpusSourceError` escaping the generation inputs (§7, pre-existing, routed to DATA03B), the two
journey Protocols.

## Evidence report

The PR body (docs/build/pr/CODEORG10B.md) is the evidence report; the gap table above backs it.
