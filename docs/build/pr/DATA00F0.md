# DATA00F0 — complete schemas for shared immutable data fixtures, and the C202 fixture-schema adapter

Implements `docs/tickets/113_DATA00F0__complete-schemas-for-shared-immutable-data-fixtures.md` (row 113), including its two binding "Amended 2026-11-17" notes. Stacked on #13 (`stevenvitali/enargeia-v09-data00j0`).

**Requirement ids:** none owned. The packet's `requirements-owner.json` has no roots and `schema.sql` is empty. This is a fixture/schema producer contribution; it discharges the DATA00F0 leg of D-SEM00F-2.

**Layer:** fixture-verified. It covers static structural conformance only: no runtime eligibility, mutation-guard enforcement, source truth, human truth or current authorization.

## Summary

New library `engine/data/data00f0/` (no database object, grant, route or operation):

- **Composed registry.** `f0_registry()` extends DATA00J0's single in-process registry exactly once (`j0_registry().extend("DATA00F0", …)`) with the 66 own selections: D202 37, D201 23, C202 5, C201 1.
  - Each selection is registered under its source file's unchanged original `$id` URI, version and committed-bytes SHA-256. D202 is `urn:enargeia:engine-phase2:D202:contracts:1`, version 1, `7e60c48c…`.
  - The result is 180 entries with a closed `$ref` union. The J0 entries are the very same objects.
  - The 110 shared selections are consumed and never registered again.
  - `inventory_problems` is the ordered oracle across both registrars over the companion's 176 selections. Comparison is strict except for the four F-023 bodies, which are compared by JSON object equality.
- **Composed validator.** `f0_validator()` is a standards JSON Schema 2020-12 engine built on pinned `jsonschema` 4.26.0 and `referencing` 0.37.0.
  - It works offline, over in-memory projections of registered bodies only. An unregistered or substituted body is unreachable.
  - `pattern` follows ECMA-262 via `regress` 2026.9.1. `format` is an annotation only. Instances must be plain JSON.
  - `validate(instance, uri[, fragment], version=, digest=)` pins the schema identity.
  - Two evidence methods are provided: `meta_schema_problems()` and `ref_agreement_problems()`.
- **C202 adapter.** `run_c202_adapter(fixture)` runs the 83 original cases through the validator: 66 journey artifacts, 7 `/x_review_correction_instances` and 10 `/schema_instance_checks`.
  - Bodies come from SEM00F's loaded fixture. The package never imports SEM00F and has no second loader.
  - Each case is compared against its own pinned metadata and its pinned original row digest.
  - Refused outright: a wrong realm, a claim of runtime authority, or a foreign source.
  - Reported as problems: missing, unassigned or reordered cases; changed bodies or records; changed expectations; schema substitution; missing schemas; outcome mismatches.

## Interface for DATA00F1 and SEM02A

Use `engine.data.data00f0` (`f0_registry`, `f0_validator`, `SchemaValidator`, `ValidationResult`, `run_c202_adapter`, `C202_ASSIGNMENTS`). See ADR-019/020 and the AGENTS.md consumer note. Do not add a second validator or registry, and do not extend under `DATA00F0` again.

## Acceptance criteria → evidence

| AC (as corrected by root note 3) | required | achieved | status | evidence |
|---|---|---|---|---|
| 1 exact schema/body/ref/hash production; order/types/nulls; hashes + deep equality | fixture | fixture-verified | met | test_companion.py (every dictionary entry decoded; 176 in order; 110/66 split; `inventory_problems` == []; exactly the 4 F-023 bodies relaxed; D202/C202/C201 identities vs planning records), test_registry.py (180, original URI/version/digest, `require` pins) |
| 2 schema shape; no fabrication; unavailable inputs block | fixture | fixture-verified | met | test_validator.py (2020-12 meta-schema on all 180; `$ref` agreement incl. decisive identity check; only registered bodies reachable), test_registry.py (own 66 alone do not close; a dropped referenced body registers nothing) |
| 3 reject changed body/digest, wrong schema/version/ref, missing record, reordered oracle, substituted scope | fixture | fixture-verified | met | test_registry.py, test_validator.py, test_adapter.py (each rejection and problem code has its own test; decisive-check removal verified by mutation runs) |
| 4 fixture-scope:1 / A2-B2 separate; A/E boundary (root note 1, A3) | fixture | fixture-verified | met | nothing registered for record150 / E201 / D201-fixtures; no `fixture-content` body (test_companion.py) |
| 5 C202 adapter, 83 cases, exact outcomes and rejections | fixture | fixture-verified | met (static layer); SEM04E/SEM05 legs of D-SEM00F-2 stay OPEN | test_adapter.py: 76 valid + 7 invalid as expected, each negative at its documented location |
| 6 tests, reread, self-review/gaps, CI/PR/evidence, build memory | engineered | engineered | met at closeout | runs/DATA00F0.md, this body, ADR-019/020, DEFERRALS notes |

## Verification

- `make lint` clean (ruff, format, mypy strict, 62 files).
- `make test`: 1278 passed on the code head (PostgreSQL 18.6). The DB tests do not skip.
- Author mutation runs over the decisive checks: every non-equivalent mutant is killed.
- Independent fresh-context review (Claude Code subagent, Claude Opus 5.5; reasoning effort low as configured, though high was requested):
  - Round 1: PASS-WITH-FIXES with 1 major, 5 minor and 3 nit findings.
  - Recheck: PASS, with 1 new nit, fixed in 1ca3c72.
- Deferrals: no row opened.
  - D-SEM00F-2: the DATA00F0 leg is discharged. The row stays OPEN for SEM04E/SEM05.
  - D-DATA00J0-2: verified and ready to flip at the first boundary dated after 2026-11-17 (F-005 same-day rule).

## Deviations

- New pinned runtime dependencies: jsonschema, referencing, regress, plus the transitive jsonschema-specifications, rpds-py and attrs (ADR-019/020).
- The root note's "68 `$ref`s into J0 documents" has no stated counting rule. The test asserts the invariant instead (own bodies close only over the union); see ADR-019.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
