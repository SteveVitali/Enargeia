# ADR-030: REPAIR01C final recheck corrections (amends ADR-029)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01C
- **Requirement ids:** none owned (DATA00F0 owns none either)
- **Spec:** ticket 113b deliverables 1, 4, 5(d) and 6; ADR-019 §2; ADR-029 §1–2

## Context

The final recheck of REPAIR01C at `36356646` returned **PASS-WITH-FIXES**: 0 blocker, 0 major,
1 low, 1 minor and 4 nits, plus one optional hardening and one records correction. The
reviewer's model and effort are unverified. The coordinator accepted the recommended fix for
the validator argument. The findings:

1. **(recommended)** `run_c202_adapter` took `validator or f0_validator()` and trusted the
   result. A `SchemaValidator` subclass that substituted the 66 artifact bodies made `passed`
   True with 0 problems. A falsy caller validator was silently replaced.
2. **(low)** `CaseOutcome.assignment` held the caller's object. A plain
   `FixtureSchemaAssignment` whose mapping showed the pinned values when read whole
   (`dict(...)`) but another `schema_def` when one field was read gave `passed` True, while its
   outcome displayed a schema that was not evaluated. `AdapterReport.outcome(case_id)` also
   found cases through caller values.
3. **(minor, M24)** No test killed removing the private copy of the metadata in `_resolved`.
4. **(nit, M5)** No test showed that the key-order sensitivity of `_metadata_key` decides the
   resolution.
5. **(nit, M15)** No test showed that `passed` on a short, hand-built report returns False
   without raising.
6. **(nit, M19/M20/M26)** No test killed re-reading a record's pointer, `fixture.registry` or a
   record's body.
7. **(optional)** Between `instance_problems(row)` and `copy.deepcopy(row)`, another thread
   could change the row. The copy was not checked again.
8. **(records)** ADR-029 Consequences says "A report holding a foreign object fails `passed`".
   This is imprecise (see Decision 6). The earlier run and PR records said the
   `check-build-memory` results were in the PR body instead of stating them.

## Decision

1. **The validator is recorded and decides `passed`.**
   - `run_c202_adapter` defaults with `if validator is None`, never `or`. A caller's validator,
     falsy or not, is used.
   - `_evaluate` records `validator is f0_validator()` (identity) as the new
     `CaseOutcome.f0_validated` field, which defaults to `False`. `CaseOutcome.passed` requires
     it to be `True`, and `AdapterReport.passed` requires every outcome to pass, so a report
     passes only when every case was validated by `f0_validator()`.
   - `AdapterReport.f0_validated` holds when there are outcomes and every one is an exact
     `CaseOutcome` with `f0_validated` set.
   - Problems are unchanged: a caller's validator adds no problem, so the diagnostic
     `test_adapter.py::test_a_schema_missing_from_the_registry_is_reported` (J0-only
     validator, problems only) is unchanged.
   - The flag is recorded per outcome, not as a report field. That way a report built
     directly from a run's outcomes
     (`test_adapter.py::test_a_report_built_from_other_assignments_does_not_pass`, last line)
     keeps passing without changing that assertion.
2. **An outcome names the resolved assignment.**
   - `done()` stores the resolved assignment that was evaluated: the pinned original or the
     private copy. It stores the caller's object only when `_resolved` could not resolve it.
     Every such path returns at least one `resolve_problems` entry, so that outcome never
     passes.
   - `AdapterReport.outcome(case_id)` maps a pinned case id to its pinned case selector. It
     returns the first outcome whose assignment is exactly a `FixtureSchemaAssignment` whose
     selector, read through the base slot as an exact `str`, is that selector. Otherwise it
     raises `KeyError`. It never reads a caller value; an unpinned id raises `KeyError`.
3. **The metadata copy (M24) is proven private.** There are two tests, one per form of the
   mutant:
   - Under a read-varying mapping, the first whole read is reordered and later reads are in
     pinned order. The case is evaluated as first read, and the order difference is reported
     (`evaluate_case` level).
   - A nested metadata value that the caller changes after the case does not change the
     outcome's assignment.
4. **The row copy is checked again (optional hardening, applied).** `instance_problems` runs on
   the private copy right after `copy.deepcopy`. A refused copy is the `body` problem
   `row is not a plain JSON value: ...`, and nothing else is read. This closes the window
   between the check and the copy for the copy's contents. A concurrent change to a caller
   type during the copy itself would still run caller code. That is inherent, and the adapter
   is not specified for concurrent mutation of its inputs.
5. **Decisiveness tests added** for M5, M15, M19, M20 and M26 (see Consequences). M15
   needed no fix: `passed` short-circuits on the length check before `zip(strict=True)`.
6. **Correction of ADR-029 Consequences.** The line "A report holding a foreign object fails
   `passed`" is imprecise. As of ADR-029, `passed` failed for an outcome whose assignment did
   not resolve, by `_resolved` (exact type, base-slot fields, typed-value key), to the pinned
   original with no problem. An exact `FixtureSchemaAssignment` holding pinned values read
   whole did pass, whatever its fields showed when read one at a time (finding 2). As of this
   ADR, outcomes from a run name the resolved assignment. A hand-built report is still
   checked through `_resolved`, and it also needs `f0_validated` on each outcome.

## Consequences

- **Changed existing assertion (intent kept):**
  `test_adapter.py::test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass`
  selected "every other case" with `o.assignment is not recomputed`. An outcome now names the
  resolved private copy, never the caller's `recomputed` object, so the filter is now
  `o.assignment.case_selector != pinned.case_selector`. The assertion is the same: every
  other case passes.
- No other existing test, fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row
  digest or `C202_MEMBER_ORDER` changed.
- `jsonschema` is still called only in `validator.py`, and there is one validator.
- **New tests:** `tests/engine/data/data00f0/test_repair01c_final_recheck.py`, 17 tests.
- **Mutation outcomes.** All are killed, and the run record lists the killing tests. Some
  mutants are equivalent for `passed` alone. Each is killed by a test of the property it
  removes:
  - **M5:** the per-case metadata check also compares member order.
  - **M24 (no deep copy):** every pinned metadata value is an exact scalar, so a nested value
    already fails the metadata check.
  - **M19, M20, M26 (each with honest handles):** a handle that answers the same on every read
    gives the same result when it is read again. With varying handles, M20 and M26 also change
    `passed`; their effect tests show this.
- `CaseOutcome` gains a fourth, defaulted field. Positional construction with three fields is
  unchanged. A directly built `CaseOutcome` without `f0_validated=True` never passes.
- No consumer outside DATA00F0's tests exists or changed.

## Alternatives considered

- **A report-level `f0_validated` field.** Rejected: a report built directly from a run's
  outcomes would lose it, and an existing assertion would have to change. Recorded per
  outcome, the flag travels with the result it qualifies.
- **Reporting a caller validator as a problem.** Rejected: that would change the problems-only
  diagnostic for the J0-only validator, and a caller validator is not a fixture defect.
- **Comparing the validator by its registry (equal entries).** Rejected: a subclass can
  override any method over an equal registry. Identity with the process singleton is the only
  check that runs no caller code.

## Revisit trigger

- A consumer needs a validator other than `f0_validator()` to pass (for example a second
  composed registry). It would then need its own pinned identity.
- `f0_validator()` stops being a process singleton.
- The adapter is specified for concurrent mutation of its inputs.
