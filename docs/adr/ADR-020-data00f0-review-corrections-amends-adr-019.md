# ADR-020: DATA00F0 review corrections (amends ADR-019)

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00F0
- **Requirement ids:** none owned
- **Spec:** ticket 113 ("reject changed body … changed expectations and incomplete assignment coverage"; "removing a decisive check must make a test fail"); ADR-019

## Context

The independent fresh-context review of 31b1098 (Claude Code subagent, Claude Opus 5.5,
PASS-WITH-FIXES: 1 major, 5 minor, 3 nit; 43 mutants, 6 non-equivalent survivors) found:

- **Major:** a fixture object whose exact and stdlib views of one body were both rewritten, with
  its declared source path/SHA-256 left unchanged, passed the adapter. ADR-019 §3's "refuses a
  source other than the registered C202 bytes" overstated the check: it compares the *declared*
  identity; byte integrity is SEM00F's loader's.
- `SchemaValidator.projected()` handed out the live node the cached shared validator validates
  against, so one consumer could weaken a schema for all.
- Untested decisive checks: the `$ref` identity comparison, `AdapterReport.passed`'s whole-fixture
  term, a non-list case group, a row without an instance, a case absent from the parse, the
  fractional-number refusal; and assignment order was not checked at run time.
- `referencing` was imported directly but only a transitive dependency.
- ADR-019 said every dependency was "at least ten weeks old"; rpds-py 2026.9.1 was published
  2026-10-04 (about six weeks), still older than the two-week floor.

ADR-019 is committed and immutable, so this ADR records the corrections.

## Decision

1. **Pinned per-case digests.** Each of the 83 assignments carries `row_sha256`: the SHA-256 of
   the whole original case row (instance and metadata) under the declared C202 fixture codec
   (FUND02 `fixture_python_json_ascii_sha256`, the codec SEM00F's recipe uses), generated from the
   committed bytes and independently recomputed by a test. `evaluate_case` reports `body` when a
   loaded row's digest differs, so a consistently forged fixture object fails. The declared-source
   check stays as is and is described accurately: path and SHA-256 identity, with byte integrity
   resting on SEM00F's loader. (The codec sorts keys, so a pure member reordering is caught only by
   the row-versus-exact-parse comparison, as before.)
2. **No live projections.** `projected` is private (`_projected`); nothing returns a projection node.
3. **Order:** `run_c202_adapter` reports `coverage` when the assignments are not in original order.
4. **Tests** for every survivor above (identity comparison via an equal copy, whole-fixture
   problems fail the report, non-list group, missing instance, absent-from-parse, fractional
   number refused not truncated, reordered assignments); each new check was neutered once and a
   test failed.
5. `referencing==0.37.0` is a declared dependency. Dependency ages: jsonschema 4.26.0 (2026-01-07),
   referencing 0.37.0 (2025-10-13), jsonschema-specifications 2025.9.1 (2025-09-08), regress
   2026.9.1 (2026-09-05), attrs 26.1.0 (2026-03-19), rpds-py 2026.9.1 (2026-10-04); all older than
   two weeks at adoption.
6. Smaller corrections: `validate(..., fragment=)` (was `selector`, which read as a file pointer);
   `ValidationIssue.schema_path` is documented as starting at the validation root (`/$ref`); the
   validator documents that a projection entered by its URN resolves relative file references
   against a URN (no hierarchy). Today only D201 → F2 enters by URN and F2 bodies hold only local
   references, so every reference agrees, and the URN-registered projection is a synthesized
   document of registered `$defs` only.

## Consequences

A changed body or expectation is detected against pinned originals, independent of the fixture
object. The shared validator cannot be weakened through its public API (it is still an in-process
library; private attributes remain reachable, as for DATA00J0's registry).

## Alternatives considered

- **Re-reading and hashing `C202-contracts.json` in the adapter**: rejected; that would be a
  second loader of SEM00F's fixture.
- **Deep-copying projections on request**: rejected in favour of not exposing them at all.

## Revisit trigger

A canonical amendment changes any C202 case row (the pinned digests must be regenerated with
it), or a body enters a projection by URN and uses a relative file reference.
