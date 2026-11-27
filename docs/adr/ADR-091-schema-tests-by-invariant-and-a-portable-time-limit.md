# ADR-091 — Schema tests by invariant, a fixtures-only schemas area and a portable time limit

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG11A (115o), B45
- **Requirement ids:** B45; CODEORG11A AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115o_CODEORG11A__schema-test-readability.md (incl. its dated coordinator
  notes of 2026-11-26T06:27:26Z, 2026-11-27T04:27:18Z and 2026-11-27T05:20:26Z); ADR-069 §7, §8;
  ADR-070; ADR-071 §2; ADR-077 (the discipline followed); ADR-088, ADR-089, ADR-090 (the names
  the tests use); ADR-017, ADR-022, ADR-024, ADR-026–ADR-030 (the invariants, unchanged)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The schema tests were grouped by review round: `tests/engine/schemas/test_e1_repairs.py`,
`test_second_audit.py` and `test_adverse.py`, and the validator halves of the contract-case round
files (`tests/engine/synthetic/contract_cases/test_e1_repairs.py`, `test_repair01c_recheck.py`,
`test_repair01c_second_audit.py`). Helpers were imported from the conftest and from other test
modules, fixture names (`companion`, `registry`, `fixture`) collided across areas, a SIGALRM
`time_limit` changed process-wide signal state, and `set_int_max_str_digits` was changed by hand
(APP-TESTS-01/-02/-03/-04/-05/-14/-15/-19/-20). The §9 review-journey import guard missed a
parenthesized relative import (CODEORG10A review), and the shared scan's `__name__` branch had
no failing control (CODEORG10B review).

## Decision

1. **Files named by invariant.** The three round files are deleted. Their tests and the validator
   tests of the contract-case round files are in `tests/engine/schemas/`:
   `test_plain_json_instances.py`, `test_ref_memo_equivalence.py`, `test_numeric_limits.py`,
   `test_decisive_checks.py` (the four module-map `create` rows), `test_nested_roots.py`,
   `test_ref_targets.py`, `test_review_journey_import_guard.py`, `test_pointer_parity.py`,
   `test_singleton_construction.py`, `test_public_immutability.py`, `test_validation_issue.py`,
   `test_construction_refusals.py` and `test_policy_validator_differential.py`. A test is
   "validator" when it exercises the registry or validator without the contract-case adapter
   (`check_contract_cases`, `evaluate_case`, `CaseReport`, the fakes) or `member_order`; those
   adapter tests stay in place for CODEORG11B, which dissolves the remaining round files.
2. **Names.** Ticket ids leave test names: `test_1_…`–`test_6_…` drop the prefix,
   `…sem00f…` → `…review_journey…`, `…fund04…f0…` → `…policy_record_validator…`,
   `…the_fund04_corpus` → `…the_policy_records`, `test_the_audit_probe_ref_to_a_string…` →
   `test_a_ref_to_a_string_in_a_source_is_reported_by_the_closure`. Case tables get
   `pytest.param` ids (out-of-range counts, cycles, the walker leaves, the `$schema` bodies, the
   grain/clock and oracle lambdas, the import forms). Every rename is in
   `docs/build/reports/CODEORG11A-proof/test-id-map.json` (129 renamed, 12 new, 0 lost).
3. **Support, fixtures only.** The conftest declares fixtures only, with qualified names
   (`closure_companion`, `shared_fixtures_companion_by_closure_decoder`,
   `shared_fixtures_companion`, `composed_registry`, `closure_only_registry`,
   `composed_validator`, `journey_fixture`, `closure_originals`, `lowered_int_digit_limit`);
   the non-round schema test files take the renamed parameters. The decoders, `file_bytes` and
   the builders used by more than one file are `tests/engine/schemas/support.py`. The two
   decoders stay two: each reads one packet's own decode rule, and `test_companion.py` compares
   the 110 shared selections under both, so they are deliberately independent. The duplicated
   `_register_with_digest_prefix`/audit-probe construction and the two `_synthetic` builders are
   one helper each. `tests/engine/schemas/` joins `FIXTURES_ONLY_AREAS` in
   `tests/architecture/test_support_imports.py`, with seeded controls.
4. **The §9 guard uses the shared scan.** `review_journey_import_violations(text, module=…)` is
   `tests.support.imports.reaching` run with the scanned module's own dotted name (so relative
   imports and `__name__`/`__package__` package arguments resolve), plus the two text checks the
   old guard had that the scan does not model (the dotted name or `import <leaf>` in the text, a
   string constant naming the journey), so no form it caught is lost. New seeds: the
   parenthesized relative import (`from ..synthetic import (\n review_journey as rj,\n)`) and
   `importlib.import_module("...synthetic.review_journey", __name__)` (the coordinator's
   `"...review_journey"` resolved from `engine.schemas.registry` names `engine.review_journey`,
   so the seed climbs to the root and names the journey below it). Each has a direct control
   on the scan; the `__name__` control fails when only that branch of
   `tests/support/imports.py` is removed (`controls.json`, `imports-dunder-name-unresolved`).
5. **A portable time limit.** `tests/support/deadlines.py` owns `time_limit(seconds)`: a watchdog
   `threading.Timer` calls `_thread.interrupt_main()` at the limit and the context manager turns
   that interrupt into `TimeoutError`; it stops the watchdog when the body ends and absorbs an
   interrupt sent just as the body ended, and a real `KeyboardInterrupt` propagates. It changes
   no signal handler or interval timer, so the module-map `absent` row (no `signal.SIGALRM`
   under `tests/`) holds, and it is interrupted as the SIGALRM handler was (between bytecodes).
   It refuses to run off the main thread or without a Python SIGINT handler. The contract-case
   round files keep their adapter tests on it. `output_after_ready` moved with it from
   `tests/engine/synthetic/contract_cases/child_output.py` (body unchanged), and both are
   tested in `tests/harness/test_deadlines.py`, whose `time_limit` controls run in a child
   process so a broken watchdog fails by timeout instead of hanging or interrupting the session.
6. **Scoped global state.** The lowered integer-string limit is the `lowered_int_digit_limit`
   fixture (set, then restored at teardown) instead of an in-test `try`/`finally`. No class-wide
   patch was left in the moved tests; the remaining `monkeypatch` targets are the declared seams
   they always used.
7. **Docstrings.** Module docstrings state the invariants; the narrated provenance ("On
   `ce8082ba` …", "Pre-repair", "Finding N", "Survivor …") is replaced by the invariant with the
   ADR, finding or mutant id last. Exact production strings and expected values are unchanged.

## Assertions and patch targets

No assertion is removed or weakened. The source inventory
(`docs/build/reports/CODEORG11A-proof/assertion-inventory.json`) matches 618 of 622 old
conditions verbatim (after the renames above) and maps 4 by hand: the probe's anchor count now
asserted by the shared builder, and the three guard calls that now pass the module context and
take the form as the parameter. Distinct asserted conditions go from 501 to 511. One assertion is
added to the lowered-limit test (the limit is the fixture's). The moved tests' patch targets
(`engine.schemas.registry.shape_problems`, `engine.schemas.validator._dialect_problems`,
`engine.use_policy.record_schemas._date_time`) are unchanged and each still intercepts: binding
the name so the patch cannot reach it fails the test (`controls.json`).

## Consequences

- The contract-case conftest's `companion` and `registry` fixtures and its copy of the DATA00F0
  decoder are no longer used by its tests; CODEORG11B removes or reuses them when it moves the
  adapter tests. The adapter tests keep two-line `_entry`/`_row`/`_assignment` helpers that
  mirror the schema support's `c202_entry` and the memo file's `case_row`/`case_assignment`
  (separate areas; CODEORG11B's support module decides).
- `time_limit` cannot interrupt a body stuck inside one C call until that call returns, exactly
  as the SIGALRM version could not; tests that must bound such work run it in a child process
  (`output_after_ready`).
- The race between the limit and the body's end is exercised by a 200-iteration sanity test, not
  by a removal control: no deterministic way exists to make the interrupt pending at exit.

## Alternatives considered

- **One shared decoder.** Rejected: each decoder reads one packet's own rule, and the cross-check
  of the 110 shared selections needs two independent readings.
- **The guard as the shared scan alone.** Rejected: the old guard also flagged the journey's name
  in text and in any string constant; dropping those would lose forms it caught.
- **A thread that runs the body (no interrupt).** Rejected: a hung body would keep running (and
  allocating) after the test failed; the interrupt stops it as SIGALRM did.
- **pytest-timeout.** Rejected: a new dependency, out of scope (no dependency upgrades).

## Revisit trigger

CODEORG11B dissolves the contract-case round files (it may reuse `tests/engine/schemas/support.py`
names or `tests/support/deadlines.py`); CODEORG12B's general import scan subsumes the
fixtures-only area entry; any test that needs to bound work inside one C call moves to a child
process.
