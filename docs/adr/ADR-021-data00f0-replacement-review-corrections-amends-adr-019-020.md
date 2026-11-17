# ADR-021: DATA00F0 replacement-review corrections (amends ADR-019/020)

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00F0
- **Requirement ids:** none owned
- **Spec:** ticket 113 ("reject changed body … changed expectations and incomplete assignment coverage"; "removing a decisive check must make a test fail"); ADR-019; ADR-020

## Context

The in-ticket independent review ran at low effort, although high was requested (ADR-020, run
ledger). The coordinator therefore ran a replacement review of PR #14 at head 07dea78 (Claude
Code subagent, Claude Opus 5.5, high requested). It found 2 minor issues and 3 nits:

1. **Minor.** `AdapterReport.passed` checked that there were 83 outcomes, not that they came
   from the pinned `C202_ASSIGNMENTS`. The ADR-020 §1 row digests are carried by the
   assignments, so a caller-supplied table could vouch for its own rows:
   - A fixture whose two SEM00F views of `/schema_instance_checks/5` were both rewritten, run
     with an assignment carrying the recomputed `row_sha256`, gave `passed=True`.
   - Dropping one row together with its assignment gave `passed=False` with `problems == ()`,
     so nothing said why the report failed.
2. **Minor.** The `ValidationIssue.schema_path` docstring said the path starts with `/$ref`
   (ADR-020 §6). jsonschema omits `$ref` steps, so the path mixes the keywords of the
   referring body and of the target, and is ambiguous across nested references.
3. **Nit.** `composition_problems`' five-documents term and its `closure_problems()` term
   survived mutation, because `extend` refuses those registries before they exist.
4. **Nit.** The subschema walker skipped `contentSchema`, so a `pattern` or
   `patternProperties` under it escaped the ECMA-262 and Python-regex refusals.
5. **Nit.** There was no public converter from FUND02 values (`JsonNumber`) to the plain JSON
   instances `validate` takes. The only converter was the schema-side `plain`, which raises
   `SchemaValidatorError`.

ADR-019 and ADR-020 are immutable, so this ADR records the corrections.

## Decision

1. **Coverage is checked against the pinned table.**
   - `AdapterReport.passed` requires `tuple(o.assignment for o in outcomes) == C202_ASSIGNMENTS`:
     every assignment equal in case, digest and metadata, and in order.
   - `run_c202_adapter` reports `coverage` for each pinned case that was not evaluated
     ("pinned case is not evaluated").
   - It also reports `coverage` for each supplied assignment that is not a pinned original
     ("assignment is not a pinned original").
   - Comparison uses equality, not hashing, because the metadata is a read-only mapping.
   - A caller may still pass another table, for example in tests, but such a report never
     passes. The ADR-020 §1 digests now vouch for a row only through the pinned table.
2. **Issues are located in the registered entry.**
   - Each `ValidationIssue` gains `entry_uri`: the original URI of the registered entry whose
     body holds the failing keyword.
   - It also gains `keyword_location`: `<entry_uri><pointer in that body>/<keyword>`, the 2020-12
     "absoluteKeywordLocation" in the original document.
   - Both are found by object identity. The validator indexes every object of every projection
     when it is built. The projections are fresh, private and live as long as the validator, so
     the ids stay stable. Nested alternatives are located the same way.
   - `schema_path` keeps the engine's path, now described correctly: it omits `$ref` steps and is
     ambiguous across references.
   - Limitation: an error raised by a boolean `false` subschema has no location (`None`).
     jsonschema 4.26 gives such an error no keyword and drops its path steps, and a boolean has
     no identity to look up. No registered body holds a `false` subschema where the engine
     descends: all 174 boolean subschemas are `additionalProperties: false`, whose errors carry
     the containing object. A synthetic test pins this behaviour.
3. **Defence in depth, tested.** `composition_problems` keeps both terms. Tests build a registry
   directly, bypassing `extend` through DATA00J0's private constructor token:
   - one registry with a sixth document, and one with a document missing;
   - one whose single own entry gains a dangling `$ref`.

   Removing either term fails a test.
4. **`contentSchema` is walked.** The walker descends into `contentSchema`. A `pattern` or
   `patternProperties` under it is refused at construction, and its patterns appear in
   `pattern_inventory`. It remains an annotation for validation: the 2020-12 default, which
   jsonschema does not apply.
5. **`json_instance(value)`** is the public converter and is exported from `engine.data.data00f0`:
   - An integral `JsonNumber` becomes an `int`.
   - A fractional one becomes a `float` only when that float equals it exactly. So `0.5`
     converts, while `0.1` and `2.00000000000000000001` are refused: a rounded number could pass
     `type`, `minimum` or `multipleOf` checks that the exact value fails.
   - A number with an exponent at or beyond FUND02's 4096-character token limit is refused.
   - Every other value must already be plain JSON.
   - Every refusal raises `InstanceError`. Values are copied.

Every new check was mutated once (16 mutants) and a test failed for each. The three new
adapter tests also fail against the unfixed adapter.

## Consequences

- A report passes only for the pinned 83 cases, so a forger cannot vouch for a forged row by
  also supplying its digest. Every failed report now names a problem.
- SEM02A and other consumers can locate a failing keyword exactly through references.
- `ValidationIssue` has two more fields, and `from_error` takes an optional locator.
- `test_a_changed_pinned_expectation_is_reported` now also asserts the two new `coverage`
  problems. This strengthens the test: the per-case `metadata`/`outcome` counts are unchanged.

## Alternatives considered

- **Rebuilding the `$ref`-inclusive path by walking `schema_path`**: rejected. A schema with both
  `$ref` and sibling keywords makes each step ambiguous, which is the defect itself.
- **Overriding the engine's `$ref` keyword to tag errors**: rejected. It would rely on jsonschema
  internals (the private resolver).
- **Lossy float conversion of every fractional number**: rejected for the reason in §5.

## Revisit trigger

- A registered body gains a `false` subschema in a position the engine descends into.
- A jsonschema upgrade changes `ValidationError.schema` or how `false` subschemas are reported.
- A consumer needs to validate fractional numbers that have no exact float.
