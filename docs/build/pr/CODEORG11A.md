# CODEORG11A — Schema test readability

PR-Identity: CODEORG11A · PR #51 → main (operator merged #50)

## Summary

The schema tests are grouped by the invariant they check instead of the review round that
produced them. The three round-named files in `tests/engine/schemas/` are gone, and the validator
tests of the contract-case round files have moved next to them; the contract-case adapter tests
stay where they are for CODEORG11B. The schemas conftest declares fixtures only, with qualified
names, and its decoders and builders are `tests/engine/schemas/support.py`; the area is
fixtures-only in the support-import scan. The review-journey import guard now runs on the shared
import scan (it catches the parenthesized relative import it used to miss), and the scan's
`__name__` branch has a failing control. The SIGALRM time limit is replaced by a portable one in
`tests/support/deadlines.py`. Test-only: no `engine/` change, no expected value, pin or count
changed. Requirement ids: B45; CODEORG11A AC1–AC3 (no canonical REQ id changes owner).

## What changed

- New files in `tests/engine/schemas/`: `test_plain_json_instances`, `test_ref_memo_equivalence`,
  `test_numeric_limits`, `test_decisive_checks`, `test_nested_roots`, `test_ref_targets`,
  `test_review_journey_import_guard`, `test_pointer_parity`, `test_singleton_construction`,
  `test_public_immutability`, `test_validation_issue`, `test_construction_refusals`,
  `test_policy_validator_differential`; `support.py`. Deleted: `test_e1_repairs.py`,
  `test_second_audit.py`, `test_adverse.py`.
- Contract-case round files keep only their adapter tests; `child_output.py` is gone
  (`output_after_ready` is in `tests/support/deadlines.py`).
- Fixtures renamed: `companion` → `closure_companion`, `f0_companion` →
  `shared_fixtures_companion_by_closure_decoder`, `registry` → `composed_registry`, `validator` →
  `composed_validator`, `fixture` → `journey_fixture`, `originals` → `closure_originals`; new
  `lowered_int_digit_limit` (scoped integer-string limit).
- Ticket ids left test names; case tables have `pytest.param` ids; docstrings state the
  invariant with ids last.
- `tests/support/deadlines.py` (`time_limit`, `output_after_ready`) with
  `tests/harness/test_deadlines.py`; `tests/architecture/test_support_imports.py` adds the schemas
  area and its seeded controls.
- Docs: ADR-091, architecture.md update and current-layout rows, AGENTS.md dated note.
- Repair round (independent review): `time_limit` now sends `SIGINT` to the main thread with
  `signal.pthread_kill` and handles it in its own handler while armed; a signal arriving while
  the limit enters or exits is recorded and raised after the bookkeeping, so a limit firing as
  the body ends (inside a C call) raises `TimeoutError` instead of aborting the session, a
  blocking sleep is woken, and a real Ctrl-C propagates, also during the exit (ADR-092).

## Acceptance criteria

- [x] **AC1** — no round-named schema test file; no schema test module imports another;
  `check_review.py landed --ticket CODEORG11A` PASS (FAIL 10 at base).
- [x] **AC2** — every assertion survives: 622 old conditions, 618 verbatim + 4 mapped by hand,
  0 unmapped, distinct 501 → 511 (`assertion-inventory.json`); 3271 → 3283 collected, 129
  renamed, 12 new, 0 lost (`test-id-map.json`); every schemas file passes alone and in the suite
  (offline; the pg file via hosted CI).
- [x] **AC3** — lint 0; offline 2750 passed / 533 deselected; review self-test 356; frontend
  unit 108; Chromium 31; 14/14 removal controls; ADR-091; records advanced. PostgreSQL legs:
  hosted CI at the pushed head (Docker unavailable locally, F-045).

## Evidence

`docs/build/reports/CODEORG11A-proof/`: collect-before/after.txt, test_id_map.py →
test-id-map.json, assertion_inventory.py → assertion-inventory.json, controls.py → controls.json
(14/14 on an isolated copy, `engine.__file__` recorded), files-alone.txt. Run ledger:
`docs/build/runs/CODEORG11A.md`.

## Deviations and routing

ADR-091; ADR-092 (repair round: the time limit's delivery and exit path, correcting ADR-091 §5). Routed to CODEORG11B: the contract-case conftest's now-unused `companion`/`registry`
fixtures and decoder copy, and the adapter-side `_entry`/`_row`/`_assignment` helpers.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
