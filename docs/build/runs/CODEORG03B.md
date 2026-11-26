# CODEORG03B — codec tests by behaviour

Spec: docs/tickets/115g_CODEORG03B__codec-tests-by-behaviour.md (incl. the 2026-11-26T06:27:26Z coordinator admission note)
Base: 0b611959 (local tip of stevenvitali/enargeia-v09-codeorg03b at dispatch: CODEORG03A ready + CODEORG03B dispatch record)
Branch: codeorg03b-work in /Users/stevenvitali/Enargeia-wt/codeorg03b (coordinator pushes stevenvitali/enargeia-v09-codeorg03b)
Config: implement-spec full preset; committed build memory; offline-only (test regrouping, a test-support guard extension and documentation; no runtime surface). Phase 5.3 is the scratch-copy control run, the executed-assertion count and the full-suite runs.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T12:53:31Z
Closed: 2026-11-26T14:07:00Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read at start. D-CODEORG03A-3 (sole-owner guard residual gaps) lands here: the
constant-expression and run-time module/parser evasions now fail the guard; the run-time-input token grammar, the
cross-module hash/parse split and typed-comparison copies are recorded WONTFIX with reason and compensating control.
The row is verified and flips to DONE at the next boundary (check-history refuses a same-day flip, F-005); the
verification note is appended to its status cell. D-CODEORG02-1: the codec test-to-test import it did not list
(`test_recheck.py` → `test_review_corrections`) is gone (dated note, no status change). D-FUND02-1, D-FUND02-2,
D-REPAIR01B-3: locator note for the renamed codec test files. None opened.

## Requirements

Deliverable 1: dissolve `test_e1_repairs.py`, `test_recheck.py`, `test_review_corrections.py`, `test_second_audit.py`
into behaviour-named files, at least `test_canonical_json_bounds.py`, `test_adversarial_inputs.py`,
`test_fixture_identity_subject.py`, `test_digest_allowlist.py` (module-map `create` rows); each invariant in one place.
Deliverable 2: `EVADING_SHAPES` parametrized once with ids; the `test_recheck.py:135-142` tautology replaced by an
assertion that can fail; source-text greps → AST checks; the sem00f/data parts of `test_e1_repairs.py` to
`tests/engine/semantics/sem00f/` and `tests/engine/data/…`; the storage-seam test renamed by behaviour. Findings
FOUNDATION-SRC-34, FOUNDATION-TESTS-02/-08/-13/-16/-17/-21 (codec parts). D-CODEORG03A-3 per its row.

## Acceptance criteria

AC1 no codec test file named after a review round; the four behaviour files exist; `landed --ticket CODEORG03B` PASS
(FAIL before). AC2 every original assertion present (inventory map); the replaced tautology fails on a seeded defect.
AC3 full suites pass, no lost test. AC4 universal phase gate (verification green, removal-sensitive controls, B45 and
ACs stamped, deferrals, ADRs, architecture.md and AGENTS.md updated, records advanced, clock, CI, no living pins).

## Plan

Write the behaviour files from the four round files (bodies kept, names and docstrings stating the invariant, ADR/finding
IDs trailing, fail-before scaffolding removed); merge the three shape tables and the consumer lists into one
parametrized table each; parametrize the case loops (FOUNDATION-TESTS-17) in the round files, `test_cjson.py` and
`test_profiles.py`; move the decisive guards to `test_refs.py`/`test_producers.py`; move the SEM00F and document-depth
checks to their areas; replace the tautology and the greps; `git rm` the round files, `git mv` the storage seam and
the module-named files; extend `tests/support/codec_guard.py` for D-CODEORG03A-3 with seeded controls; then an id map,
a source-level assertion inventory, an executed-assertion count, scratch-copy controls, gates and closeout.

## Test matrix

AC1 → `check_review.py landed --ticket CODEORG03B --rev HEAD` (PASS after, FAIL at base), `ls tests/engine/codec`.
AC2 → `reports/CODEORG03B-proof/assertion-inventory.json` (`assertion_inventory.py`), `assertion-counts.json`
(`assertion_counts.py`, `count_asserts.py`), the tautology control in `controls.json` and its old-test counterpart.
AC3 → `make test` (pytest incl. PostgreSQL, review self-test, node, Chromium), `test-id-map.json` (`test_id_map.py`), each
new file run alone. AC4 → `make lint`, `make test-pg-teardown` not required (no harness/path change), controls,
records, history validator.

## Progress

- 12:53Z baseline: lint 0; make test 2707 pytest (PG), 356 self-test, 108 node, 31 Chromium; collected 2707 ids; map PASS; landed FAIL (9 problems).
- Behaviour files written, round files removed, consumer checks moved, loops parametrized, greps → AST, tautology replaced.
- Guard extended (constant folds, parser references); 28 seeded controls; scratch-copy controls 29/29.
- Independent fresh-context review of 99a40783: no major; minors fixed (exact `map(chr, ...)` join per binding and unknown for run-time lists; caps on method/concatenation text; per-node fold cache, linear time; `encode`/`decode` only with a plain codec, no `str` of bytes; inventory wording for the narrowed RecursionError check; ADR and notes committed); nits fixed (docstrings on parametrized tests, fresh `_good_vector()`, non-empty hashing selection, one `DigestScan` per scan). Controls 31/31 after the fixes.
- Module-named files renamed after their modules; docstrings state the invariant first.
- Records: ADR-077, architecture.md, AGENTS.md note, DEFERRALS notes, this ledger, PR body, BUILD_INDEX, LEDGER.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 round files dissolved, behaviour files exist | engineered | engineered | met | `tests/engine/codec/test_{fixture_identity_subject,canonical_json_bounds,adversarial_inputs,fixture_codec_bounds,codec_guard_shapes,digest_allowlist}.py`; the four round files `git rm`; each invariant in one file (merged duplicates: shape tables, consumer lists, allowlist entry checks) |
| D2 `EVADING_SHAPES` once with ids | engineered | engineered | met | `test_codec_guard_shapes.py` one `pytest.param` table: the 39 old shapes byte-equal with the old keys as ids (checked against 0b611959) + 3 fold shapes |
| D2 tautology replaced, can fail | engineered | engineered | met | `test_digest_allowlist.py::test_the_hashing_entries_are_the_entries_with_a_reviewed_hash_site`; seeded drift fails it (controls.json), the old test passes the same defect (evidence log) |
| D2 greps → AST | engineered | engineered | met | `test_canonical_json_bounds.py::test_the_codec_maps_no_recursion_error`; `test_library_entry_points.py::_file_access` (+ control); allowlist import precondition and `policy_digest` insertion in `test_digest_allowlist.py`; tombstone deleted |
| D2 sem00f/data parts moved | engineered | engineered | met | `tests/engine/semantics/sem00f/test_journey.py::test_the_adopted_journey_has_no_integrity_problems_under_the_c202_logical_subject`; `tests/engine/data/data00j0/test_document_nesting.py` |
| D2 storage seam renamed | engineered | engineered | met | `test_digests_at_storage_boundary_pg.py` (git rename, 100%) |
| FOUNDATION-TESTS-17 loops | engineered | engineered | met | round files, `test_canonical_json.py`, `test_digests.py` parametrized with ids |
| D-CODEORG03A-3 | engineered | engineered | met (flip owed next boundary) | guard folds + parser resolution, 28 seeded controls + bound test, 25 guard removals fail (controls.json); WONTFIX remainder with reason in the row; same-day flip refused (F-005) |
| AC1 landed | engineered | engineered | met | `check_review.py landed --ticket CODEORG03B --rev HEAD` PASS at 99a40783 and bd152602; FAIL (9 problems) at 0b611959 |
| AC2 every assertion, tautology fails | engineered | engineered | met | `assertion-inventory.json`: 426 old conditions (143 in the round files) all mapped, 398 verbatim, 28 with reason (one fail-before scaffolding assert not carried, ADR-077 §6); `assertion-counts.json`: per mapped group new ≥ old executions minus 12 identical repeats (old 1712/1629, new 1714/1629 assert/raises) |
| AC3 suites, no lost test | fixture-verified | fixture-verified | met | `make test` exit 0 (2829 pytest incl. PG, 356, 108, 31); `test-id-map.json` 2707 → 2829, 0 lost, 279 mapped, 33 new; each new file alone passes |
| AC4 phase gate | engineered | engineered | met (CI pending) | lint 0; controls; ADR-077; architecture.md/AGENTS.md; records; history validator; CI read by coordinator at push |
| Layout/conventions (B45 preflight) | engineered | engineered | met | tests mirror modules (rule 21), invariant-first docstrings (22), params with ids (22), no test-to-test import (23), removal-sensitive controls (25); no production code |
| Patch targets intercept | engineered | engineered | met | no patch target moved (the `test_pinned.py` and `test_digests.py` monkeypatch targets are unchanged objects and their tests pass) |
| Moved resources byte-identical | engineered | engineered | met | `test_digests_at_storage_boundary_pg.py` and `test_literals.py` are 100% renames; no packaged resource moved; `before-sha256.txt` |
| Editable import identity | engineered | engineered | met | evidence log |
| Out of scope respected | — | — | met | `git diff --stat 0b611959 99a40783 -- engine` empty; no expected value, pin or count changed |
| CI at pushed head | engineered | — | pending (coordinator) | coordinator pushes and reads `ci-boundary.sh --pr <n> --stack` |
| Clock, history, deferrals, harness | — | — | met | dates from `date -u`; protected records appended only; harness in header |

## Evidence log

- Baseline at 0b611959 (this worktree before any change): `make lint` exit 0 (inventory/map/live PASS); `make test` exit 0: 2707 pytest incl. PostgreSQL 18 (Docker, no skips), review self-test 356, node 108 pass / 0 fail, Chromium 31 passed; collected 2707 ids (`collect-before.txt`); `check_review.py map` PASS; `landed --ticket CODEORG03B` FAIL (9 problems).
- After (bd152602 = 99a40783 + review fixes; closeout docs uncommitted): `make lint` exit 0 (ruff, format, mypy 88 files, wire check, tsc+eslint, Prettier, review ruff/format/mypy --strict, inventory/map/live PASS); `make test` exit 0: 2828 pytest passed incl. PostgreSQL 18 (no skips), review self-test 356, node 108 pass / 0 fail, Chromium 31 passed. `make test-pg-teardown` not run: no harness or path change.
- `check_review.py landed --ticket CODEORG03B --rev HEAD` → PASS (0 problems); at 0b611959 → FAIL (9 problems); `live` PASS.
- Collected ids (`reports/CODEORG03B-proof/test-id-map.json`, `test_id_map.py`): 2707 → 2829, lost 0, 279 old ids mapped (189 keep their name in a new or renamed file), 33 new (28 seeded guard controls, 1 bound test, 1 file-access control, 3 fold shapes).
- Assertion inventory (`assertion_inventory.py` over 0b611959 and the tree): 426 old conditions, 143 in the four round files; 398 verbatim, 28 mapped with a reason; 0 unmapped. Executed counts (`count_asserts.py` plugin with `enable_assertion_pass_hook`, `assertion_counts.py`): 414 groups, assert 1712 → 1714 and `pytest.raises` 1629 → 1629; no group below its old count minus its declared identical repeats (12: the frame-independent bracket asserts, the second-audit allowlist asserts repeated by the e1 loop). The old run imported `/private/tmp/codeorg03b/base/{engine,tests/support/codec_guard.py}`, the new one this worktree's.
- Tables: the 39 old evading shapes, 14 consumers and 5 now-reviewed sources equal the old ones (ids = old keys; sources byte-equal), checked by evaluating the old modules' tables.
- Scratch-copy controls (`controls.py`, `controls.json`; copy `/tmp/codeorg03b/copy`, `engine.__file__` = `/private/tmp/codeorg03b/copy/engine/__init__.py`, codec_guard from the copy): 31/31 as expected — 25 guard branch removals each fail their seeded control (removing the fold cache makes the bound test time out at 120 s); the tautology replacement fails on a drifting selection; the second-site test fails without its insertion; the RecursionError and file-access AST checks fail on seeded code and pass on a comment/string. Fail-before of the old tautology: at 0b611959 with the same drifting selection, `test_recheck.py::test_hashing_entries_are_selected_by_the_guards_ast_reading` passed (1 passed).
- Each new test file passes alone (19, 45, 27, 8, 61, 44, 2 PG, 1).
- Original checkout, `UV_PROJECT_ENVIRONMENT` unset: `uv run --frozen python -c "import engine; print(engine.__file__)"` → `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Disk: ≥ 6 GB free on /System/Volumes/Data throughout; scratch copies under /tmp/codeorg03b removed at close.
- Build-memory validator: tree mode no violations (18 pre-existing warnings); history mode on the staged closeout reports one violation the coordinator resolves: the BUILD_INDEX PR cell is `#pending` (BM-INDEX-01 wants the real PR number, which the coordinator creates and fills). The split pair shares sequence 115g, which the history check refuses to repeat in BUILD_INDEX, so this row's seq cell reads `115g.B` (CODEORG03A keeps `115g`).
- ci: pending (coordinator records at push).

## Evidence report

See docs/build/pr/CODEORG03B.md (the PR body is this report).
