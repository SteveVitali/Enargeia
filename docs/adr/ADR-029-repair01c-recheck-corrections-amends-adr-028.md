# ADR-029: REPAIR01C recheck corrections (amends ADR-028)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01C
- **Requirement ids:** none owned (DATA00F0 owns none either)
- **Spec:** ticket 113b deliverables 1, 4, 5(d) and 6; ADR-019 §2; ADR-028 §1–3

## Context

The recheck of REPAIR01C at `1145c35c` returned **PASS-WITH-FIXES**. It closed second-audit
findings 2–7 and closed finding 1 only in part. It reported 1 new major finding, 3 minor and
1 nit; the reviewer's model and effort are unverified. Each finding was reproduced at
`1145c35c` by a test that fails there:

1. **N1 (major).** `evaluate_case` checked the row, then ran the caller's code
   (`record.schema`, `record.body()`), then validated the same mutable `body` object. A
   `body()` that rewrote its own row's `instance` in place, with plain types, and returned a
   committed copy passed with no problem. This affected all 66 artifact cases.
2. **N2 (minor).** `AdapterReport.passed` and the coverage check compared assignments with
   `==`. Because of that, a `FixtureSchemaAssignment` subclass whose `__eq__` always returns
   True passed. It had another `schema_def`, a flipped expectation and a `metadata()` that
   showed the pinned values. Python equality also treats `expected_valid: 0` as equal to
   `False`.
3. **N3 (minor).** The hand-written `ValidationIssue` (ADR-028 §2) lost `copy.copy`,
   `copy.deepcopy`, `pickle` and `__match_args__`. All of them worked on the frozen dataclass
   at `ce8082ba`.
4. **N4 (nit).** Wherever the engine descends into an object holding `$schema`, jsonschema's
   `evolve` switches to the class that `$schema` names (`validator_for`). That class has no
   ECMA `pattern` hook and no `$ref` memo. No registered body holds one.
5. **N5 (nits).**
   - (a) If a value's metaclass `__name__` raises, `instance_problems` raises too.
   - (b) ADR-028 §3 and the comment in `_converted` say that no exact int within the digit
     limit exists beyond exponent ±4096. That is wrong: for exponents 4096–4299, for example
     `1e4200`, one exists.
   - (c) No test killed the memo mutants K1 (key without the dynamic scope), K2 (key without
     the base URI) or T1 (a process-global memo).

## Decision

1. **Every caller value is checked, then privately copied, before any further caller code
   runs.**
   - In `_evaluate`, the shared body of `evaluate_case` and `run_c202_adapter`, the row is
     deep-copied right after `instance_problems` accepts it.
   - The exact-parse row is deep-copied right after `json_instance` accepts it. Its types are
     exact, so neither the check nor the copy runs caller code.
   - Every digest, order pin, value comparison, metadata comparison and the validation then
     read only these copies.
   - `record.schema` and `record.body()` are each read once. Each schema field is read once
     and must be exactly a `str` (`_exact_strs`). The record body is checked and then compared
     at once, with no caller code in between.
   - After the caller's record code has run, the caller's row and exact row are read again by
     `_same_tree`, which compares exact types first, never uses a foreign key's `__eq__`, and
     ends on the finite private copy. If either changed, the case gets
     `body: row changed while the case was evaluated` or
     `record: exact parse row changed while the case was evaluated`.
   - In `run_c202_adapter`, the following are each read once:
     - the caller's assignment table;
     - `fixture.registry`;
     - each record's `origin` and `pointer`, which must be exactly `str` (a non-`str` pointer
       is the `record` problem `artifact record pointer is not a str`);
     - each declared `artifact_id`/`schema_source`, which must be exactly `str`.
   - Scope: a change made by a later case's code to a row that was evaluated earlier is not
     that row's input. That row was validated as the committed original, by the pinned digest.
2. **Assignments are resolved, never compared through the caller's `__eq__`.**
   - `_resolved` reads the three fields through `FixtureSchemaAssignment`'s own slot
     descriptors, never through a subclass's properties or methods. It reads the metadata
     mapping once.
   - The fields must be exact types, and the metadata must be a plain JSON object.
   - It returns the pinned original when the copy equals it by value with types (the key is
     the digest plus a `repr` of the metadata items, so `0` is not `False`). Otherwise it
     returns a private `FixtureSchemaAssignment` copy.
   - A subclass gets the per-case `coverage` problem
     `assignment is not exactly a FixtureSchemaAssignment`, even when its values are pinned.
   - Coverage uses identity with the resolved assignment. `AdapterReport.passed` requires
     exactly 83 outcomes of type `CaseOutcome`, each resolving to its pinned original with no
     problem.
   - Where no pinned original matches, the private copy is evaluated: its own schema and
     expectation, as before. Each of its fields is held to the pins by the case checks: the
     selector by the pinned row digest, the digest by the row, and the metadata by the pinned
     exact parse.

   This departs from the reviewer's suggestion to always evaluate with the pinned
   assignment's schema and expectation. That suggestion would have changed three existing
   assertions (`test_adapter.py::test_a_changed_pinned_expectation_is_reported`,
   `::test_schema_substitution_is_reported` and
   `::test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass`). It would also
   have dropped their per-case `metadata`/`outcome` diagnostics. No caller code is consulted
   either way.
3. **`ValidationIssue`.**
   - `__reduce__` returns `(ValidationIssue, fields)`, with `alternatives` converted, so the
     pending engine errors are never copied. `copy`, `deepcopy` and `pickle` (protocol 0 too)
     rebuild an equal, immutable value.
   - `__match_args__` is the dataclass's field order: `instance_path`, `schema_path`,
     `keyword`, `message`, `entry_uri`, `keyword_location`, `alternatives`.
4. **No `$schema` in a registered body.**
   - Bodies are projected as `$defs` entries under the projection's own root, and only that
     root names 2020-12. So construction refuses any object in any body that holds `$schema`
     (`_dialect_problems`).
   - The check covers every object, in a schema position or not, because a `$ref` may point
     at any node. DATA00J0's shape check already refuses `$schema` in a schema position, so
     this is defence in depth.
   - Shown with a directly built registry, with J0's shape check patched out in the test only.
   - The 180 registered entries hold no `$schema` member anywhere.
5. **N5.**
   - (a) Type names are read through `type.__dict__["__name__"]`, with a fixed fallback label
     (`_type_name`).
   - (b) Correction (behaviour unchanged): beyond exponent +4096 no float exists, but exact
     ints within the 4300-digit limit do (exponents 4096–4299, for example `1e4200`).
     `json_instance` still refuses them, as it did at `1145c35c`. The code comment says so.
     ADR-028 §3's "no exact int within the limit … exists there" is wrong for positive
     exponents.
   - (c) Decisiveness tests:
     - The validator's own `_Engine` over a synthetic `referencing` registry (DATA00J0
       refuses `$id`/`$dynamicRef`/`$dynamicAnchor` in bodies), memoized against unmemoized.
     - Under the dynamic scopes of `strlist`/`intlist`, `$dynamicRef` binds one `$ref` on one
       node and target differently (kills K1).
     - One target reached under two retrieval URIs, and one object embedded under two `$id`
       bases (each kills K2).
     - Validate, change the instance in place, validate again (kills T1).

## Consequences

- No result changes for a JSON-valid instance produced by `cjson.parse` or `json.loads`, or
  for the committed cases:
  - the 83 cases pass;
  - the memo differentials pass;
  - the 180 entries build, with `meta_schema_problems() == []` and
    `ref_agreement_problems() == []`.

  The new refusals reach only caller objects: subclasses, foreign mappings, rewritten rows and
  `$schema` bodies.
- **Changed existing tests:** none. No fixture, expected value, pinned digest,
  `C202_ASSIGNMENTS`, row digest or `C202_MEMBER_ORDER` changed. No consumer outside
  DATA00F0's tests exists or changed.
- `CaseOutcome.assignment` is the caller's own object, as before. A report holding a foreign
  object fails `passed`.
- `jsonschema` is still called only in `validator.py`. The tests drive its `_Engine` with a
  `referencing` registry, as the differential already drives `_unmemoized_result`.
- The adapter still trusts the `validator` argument. A caller-supplied `SchemaValidator`
  subclass is the caller's own engine. The default is `f0_validator()`.

## Alternatives considered

- **Evaluate every case with the pinned assignment** (the reviewer's suggestion): rejected
  for now, see Decision 2.
- **Copy first, check the copy.** `copy.deepcopy` of an unchecked value runs caller code
  (`__deepcopy__`, `__reduce_ex__`), and it recurses without the 128-level bound. Check, then
  copy.
- **Refuse `$schema` only in schema positions (`_subschemas`).** That would miss an object a
  `$ref` pointer reaches outside a schema position. Every object is checked instead.
- **Re-check every row after the whole run.** That would report changes made after a case's
  evaluation. Those do not affect what was validated.

## Revisit trigger

- A registered body needs `$schema` anywhere, including a property named `$schema`, which
  this check refuses conservatively. Or a body needs `$id`/`$dynamicRef`, which J0 lifts.
- The adapter accepts assignments, records or validators from untrusted code beyond the
  fixture handles.
- jsonschema changes `evolve`/`validator_for`, or the ValidationIssue fields change (then
  `__match_args__` and `__reduce__` must follow).
