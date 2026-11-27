# CODEORG11B — Synthetic test readability

Spec: docs/tickets/115o_CODEORG11B__synthetic-test-readability.md (incl. the 2026-11-26T06:27:26Z admission and the routing notes 2026-11-27T04:27:18Z, 05:08:32Z, 05:20:26Z, 05:52:44Z)
Base: 3e0630da (local tip of stevenvitali/enargeia-v09-codeorg11b at dispatch; code equal to CODEORG11A's 6ceb0821, CI run 45951521777 success; #51 ready, unmerged)
Branch: codeorg11b-work in /Users/stevenvitali/Enargeia-wt/codeorg11b (coordinator pushes stevenvitali/enargeia-v09-codeorg11b; PR base stevenvitali/enargeia-v09-codeorg11a while #51 is open, else main)
Config: implement-spec full preset; committed build memory; offline-only; tests plus the two routed engine renames. PostgreSQL legs come from hosted CI (Docker Desktop hung, F-045).
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-27T06:37:20Z (git reflog: branch codeorg11b-work created)
Closed: 2026-11-27T07:06:38Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

docs/tickets/DEFERRALS.md read first (the rules, every OPEN/PARTIAL row and the dated notes since
CODEORG02). No OPEN row is unblocked to DONE by this ticket. D-CODEORG02-1 stays OPEN (CODEORG12B
closes it with the general scan); its synthetic part is done here. D-CODEORG03A-2's review-journey
leg is "ready to flip at the first boundary dated after 2026-11-27"; the clock still reads
2026-11-27, so it is not flipped. Locator notes appended for D-DATA00F1-1, D-DATA00F1-4,
D-DATA00F1-5 and D-CODEORG02-1. No row opened or closed.

## Requirements

1. Files named by behaviour: at least `contract_cases/test_case_forgery.py`,
   `corpus/test_corpus_seal.py`, `corpus/test_generation_inputs.py`; the eight round files
   dissolved; each invariant in one place.
2. Shared fakes, forged bodies and mutants in `tests/engine/synthetic/support.py`; no test imports
   another test module.
3. `child_output` self-tests next to it (done by CODEORG11A: `tests/support/deadlines.py` +
   `tests/harness/test_deadlines.py`); monkeypatch-scoped global state; parametrize ids;
   qualified fixture names.
4. Provenance narration in docstrings replaced by invariants with ids last.
5. Routing notes: (1) the `REALM == REALM` tautology; (2) `f0_validated` → `schema_validated`
   with every consumer and pin; (3) the `not a sealed f0-validated build` text as a recorded
   output change; (4) the unused contract-case conftest `companion`/`registry` fixtures, its
   decoder copy and the duplicated `_entry`/`_row`/`_assignment` helpers.

## Acceptance criteria

- AC1 no round-named synthetic test file, no test module imports another; `landed` PASS.
- AC2 every assertion survives (inventory map); every file passes alone and in the full suite.
- AC3 verification green; removal-sensitive controls; B45 and ACs stamped; deferrals; ADRs;
  architecture.md and AGENTS.md notes; run ledger, PR body, BUILD_INDEX, LEDGER; clock, CI at the
  pushed head (coordinator), no living-record pins, protected records appended only, harness.

## Plan

A one-off regrouping script (scratch, not committed) parsed the base files, moved each test
function verbatim into its behaviour file, placed helpers used by one file in that file and helpers
used by several in `support.py` (leading underscore dropped, collisions renamed), applied the
fixture renames only inside functions taking the fixture, and replaced the narrated docstrings.
Then by hand: the conftests, the cross-area helpers in `tests/support`, the two engine renames
with new pins, the REALM pin, the parametrize ids, the architecture guard, docs.

## Test matrix

| AC | test / evidence |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG11B --rev HEAD` (FAIL 19 at base, PASS at ade2b4ac); `tests/architecture/test_support_imports.py::test_no_test_imports_moved_support_from_a_conftest_or_a_test_module` with `tests/engine/synthetic/` fixtures-only; `test_the_synthetic_tests_are_a_fixtures_only_area[*]` (20 seeds) |
| AC2 | `assertion-inventory.json` (0 unmapped, distinct 628 → 635); `test-id-map.json` (0 lost); `files-alone.txt` (24 files, 411 tests) and the offline suite |
| AC3 | `make lint`; offline suite; review self-test; `controls.json` 22/22; this ledger and the closeout |
| notes | `test_the_validator_record_is_named_schema_validated`, `test_an_unsealed_corpus_without_problems_is_named_not_schema_validated`, `test_the_qualification_withholds_runtime_claims` (REALM literal) |

## Progress

- 2026-11-27T06:46Z baseline recorded (lint 0, offline 2759 passed / 533 deselected, review self-test 356, 3292 collected, map PASS, landed FAIL 19).
- Regroup, conftests, support consolidation, renames, guard; checkpoint ade2b4ac; landed PASS.
- Proof artifacts and controls; docs; closeout.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 behaviour-named files; round files dissolved; `create` rows | engineered | engineered | met | `landed` PASS at ade2b4ac; 7 contract-case + 11 corpus files (ADR-093 §1) |
| D2 support module; no test-to-test imports | engineered | engineered | met | `tests/engine/synthetic/support.py`; fixtures-only area + seeds; controls `fixtures-only-synthetic-area-dropped`, `seeded-*-import-*` |
| D3 child_output self-tests next to it | engineered | engineered | met | already `tests/harness/test_deadlines.py` beside `tests/support/deadlines.py` (CODEORG11A); nothing left here |
| D3 monkeypatch-scoped state | engineered | engineered | met | every process change via `monkeypatch`; in-place rewrites on fresh corpora (ADR-093 §7) |
| D3 parametrize ids | engineered | engineered | met | `cut*`, `_as_subclass/_rekeyed`, `_cyclic_*`, `index 0-2` → named ids (test-id-map PARAMS) |
| D3 qualified fixture names | engineered | engineered | met | ADR-093 §3; one `journey_fixture` in `tests/engine/synthetic/conftest.py` |
| D4 docstrings: invariant first, ids last | engineered | engineered | met | module docstrings rewritten; narrated test docstrings replaced (ADR-093 §8) |
| Note 1 REALM tautology | engineered | engineered | met | `REALM == "synthetic-fixture"`; control `realm-literal-changed` |
| Note 2 `schema_validated` rename | engineered | engineered | met | `engine/synthetic/contract_cases/conformance.py`; 6 consumer asserts; new pin; control `field-rename-reverted` |
| Note 3 output text | engineered | engineered | met | `generation_inputs.py:208`; new pin; control `output-text-reverted` |
| Note 4 unused fixtures, decoder copy, duplicate helpers | engineered | engineered | met | contract-case conftest now 2 fixtures; `tests/support/contract_cases.py`, `tests/support/schemas.py::c202_entry` |
| Tests: before/after inventory, map, moved resources | fixture-verified | fixture-verified | met | collect 3292 → 3314, 174 renamed, 22 new, 0 lost; no resource file moved (tests only; no SHA to compare) |
| Tests: guards fail on a seeded violation; patch targets intercept | engineered | engineered | met | `controls.json` 22/22 on an isolated copy (engine.__file__ = the copy) |
| Tests: each file alone and full suite | fixture-verified | fixture-verified | met | `files-alone.txt`; offline 2781 passed / 533 deselected |
| `make test` with PostgreSQL | fixture-verified | not run locally | met-engineered (F-045) | Docker Desktop hung (F-045, coordinator instruction); hosted CI runs pg; no pg test touched |
| Import identity from the original checkout | engineered | engineered | met | `/Users/stevenvitali/Enargeia/engine/__init__.py` (evidence log) |
| CI at the pushed head (`ci-boundary.sh --stack`) | engineered | pending | coordinator | coordinator pushes and reads CI |
| Out of scope: production code change | — | two routed renames only | deviation (ADR-093 §5) | routing notes 2 and 3 authorize them; no other engine change |
| Out of scope: expected values/pins/counts | — | unchanged | met | only the routed output changes, pinned explicitly |
| Cross-cutting invariants, single owners, no alias | engineered | engineered | met | no codec/registry/validator/loader added; no alias for `f0_validated` |
| B45 layout preflight (conventions 21–27) | engineered | engineered | met | tests mirror code; support not collected; guards keep controls |
| Operating rules (clock, history, deferrals, harness) | engineered | engineered | met | dates from `date -u`; appended records only; harness lines |
| Frontend unit / Chromium | — | not run | n-a | nothing frontend-facing changed (worker brief) |

## Evidence log

- `make lint` (after): exit 0, `live: PASS (0 problems)` (scratch lint-after.txt).
- `uv run pytest -m "not pg"`: before 2759 passed / 533 deselected; after 2781 passed / 533 deselected (98.6 s).
- `uv run pytest docs/engineering/review/test_check_review.py`: 356 passed before and after.
- `check_review.py map`: PASS; `landed --ticket CODEORG11B --rev HEAD`: FAIL (19) at 3e0630da, PASS (0) at ade2b4ac.
- Collected ids: docs/build/reports/CODEORG11B-proof/collect-before.txt (3292), collect-after.txt (3314); `test_id_map.py` → test-id-map.json: 174 renamed, 22 new, 0 lost, 0 problems.
- `assertion_inventory.py 3e0630da .` → assertion-inventory.json: 758 old / 764 new conditions, 755 verbatim + 3 manual, 0 unmapped, 0 stale, distinct 628 → 635.
- files-alone.txt: each of the 24 synthetic test files passes alone (411 tests in total).
- controls.json: 22/22 decisive; engine.__file__ = /Users/stevenvitali/Enargeia-wt/codeorg11b-scratch/tree/engine/__init__.py. First pass found two patch controls not decisive by redirection (the read-ahead `Popen` wrapper and the never-called resolver spy, whose outcome does not depend on the patch); replaced by interception controls (the patched object fails when reached; the guarded violation seeded).
- Import identity: from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset, `uv run --frozen python -c "import engine;print(engine.__file__)"` → /Users/stevenvitali/Enargeia/engine/__init__.py.
- Not run: PostgreSQL tests (F-045; hosted CI), frontend unit and Chromium (no frontend change), `make test-pg-teardown` (no harness change), a fresh in-ticket independent reviewer (usage limits; the coordinator's review follows).

## Evidence report

See docs/build/pr/CODEORG11B.md (the PR body): AC table, verification, deviations (ADR-093).
ci: pending (coordinator records at push)
