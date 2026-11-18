# ADR-026: E1 repairs for DATA00F0 (amends ADR-019 and ADR-021)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01C
- **Requirement ids:** none owned (DATA00F0 owns none either)
- **Spec:** ticket 113b deliverables 0–8, AC1–AC7; cross-cutting invariants 8 and 9; ADR-007 (one codec), ADR-009 §1 (FUND04's closed record validator), ADR-019, ADR-021, ADR-022/024/025 (REPAIR01B codec bounds and the `j0_registry()` lock)

## Context

The E1 evaluation (unit E1-02, rounds 1 and 2; records kept on branch
`stevenvitali/enargeia-v09-eval-e1` at `090d283`) confirmed minor and nit findings in the landed
DATA00F0 validator and C202 adapter. Re-confirmed at this ticket's base `65c8126b`:

- a string holding a lone surrogate reached the ECMA `pattern` engine, so `validate` and
  `run_c202_adapter` raised `UnicodeEncodeError` (E1-02-001, E1-02-r2-002); a surrogate member
  name or a surrogate on a path without `pattern` was not refused at all;
- `instance_problems` looped forever on a cyclic dict or list, and `json_instance` raised
  `RecursionError` on a cyclic or very deep value (E1-02-002, E1-02-r2-005);
- `f0_registry()` and `f0_validator()` used `functools.cache`, which builds once per concurrent
  first caller (8 builds for 8 threads; E1-02-003);
- `run_c202_adapter` kept the last of two artifact records at one pointer, ignored an artifact
  record no assignment names, and could not see a consistent member-reorder forgery, because the
  row digest is taken under the declared fixture codec, which sorts members (E1-02-004,
  E1-02-r2-001);
- several problem-reporting branches had no decisive test (E1-02-005..008, E1-02-r2-003,
  E1-02-r2-006), and the `AGENTS.md` sentence "the only schema validator" ignored FUND04's closed
  record validator (E1-02-009, E1-02-r2-004).

E1-02-r2-007 (the `schema_path` comment) was already closed by `af8815f` (ADR-021):
`validator.py` says the path "OMITS every `$ref` step". Verified, not changed.

ADR-019 §2 says that instances must be plain JSON values and that `pattern` has ECMA-262
semantics. Lone-surrogate and cyclic inputs contradicted both: a lone surrogate is not JSON text
and crashed the ECMA engine, and a cycle is not a JSON value but was walked forever.

## Decision

1. **Plain JSON is enforced before any keyword** (`validator.py`). One iterative walk serves
   `instance_problems` and `json_instance`. It refuses, as non-JSON:
   - any string or member name holding a surrogate code point (U+D800..U+DFFF, a lone
     surrogate: not Unicode scalar text);
   - a container met again on its own path (a cycle, direct or longer);
   - nesting deeper than `cjson.MAX_NESTING_DEPTH` (128) containers, the bound FUND02's parser
     applies, so every value the codec parses still converts.

   The walk terminates on any input. A container shared by two paths is not a cycle; it is
   walked again only where it sits deeper than at every earlier walk (at most 129 walks each), so
   the depth bound holds on every path. `validate_entry` runs the walk first, so no
   `UnicodeEncodeError`, hang or `RecursionError` comes from it. `json_instance` runs the same
   walk, accepting FUND02 `JsonNumber`s, then converts. That recursion is bounded by the depth
   check. It raises only `InstanceError`. ADR-019 §2's "anything else is refused" now includes
   these three cases, and ECMA semantics apply only to JSON text.
2. **Single construction under a lock** (`registry.py`, `validator.py`). `f0_registry()` and
   `f0_validator()` replace `functools.cache` with a module global, a `threading.Lock` and
   double-checked construction, the pattern REPAIR01B gave `j0_registry()`. Lock order is
   validator → registry → J0, never the reverse. Each module has a module-private
   `_reset_for_tests()`.
3. **Records** (`adapter.py`). Two artifact records at one body pointer are reported as `record`
   "artifact record pointer is repeated". Neither record is silently preferred: the first is
   still evaluated, and the report fails. An artifact record at a pointer that no **pinned**
   assignment names is reported as `record` "artifact record is not assigned".
4. **Member order is pinned without a serializer** (`member_order.py`; cross-cutting invariant 9,
   ADR-007). `C202_MEMBER_ORDER` maps each of the 83 `case_selector`s to the SHA-256 of the
   member pointers, joined by line feeds, of the case row in document order. The pointers are
   read as FUND02's order-preserving parser reads the committed C202 bytes.
   - `member_pointers` walks containers only (iterative, bounded by `MAX_NESTING_DEPTH`). No
     JSON serializer is called and no hash over a serialization is added.
   - The pin covers the whole case row: the metadata members and every member of the body
     (`/instance/...`), recursively through arrays. The row's position of `instance` is pinned
     too.
   - The pin is a separate mapping, so `FixtureSchemaAssignment`, `C202_ASSIGNMENTS` and every
     row digest are unchanged.
   - It applies when the row digest equals the pinned original digest of that case, that is, to
     the original value. A row holding another value is already reported (a digest mismatch, or
     an assignment that is not a pinned original).
   - No original member name holds a line feed (a test proves it), so the join is injective over
     reorderings of the original members.
5. **Statements.** `AGENTS.md` now calls `f0_validator` "the only fixture-schema validator" and
   names FUND04's closed record validator (ADR-009 §1). That validator asserts F2
   `format: date-time` for FUND04's own records, while `f0_validator` treats `format` as an
   annotation (the 2020-12 default).
   - A differential test covers the six F2 definitions both validators hold. Its 1266 instances
     are FUND04 `World` evaluations and bindings plus their mutants: missing member, extra
     member, wrong type, bad date-time, enum and `minLength` violations, negative or wrong-typed
     integers.
   - The test shows that FUND04 is never more permissive. The 62 instances FUND04 alone rejects
     are all `date-time` rejections, and FUND04 accepts them once its date-time check is patched
     out in the test.

## Consequences

- AC1–AC5 hold at the engineered/fixture layer. Everything is structural only: schema validity
  is never runtime rejection, source truth or authorization (D-SEM00F-2 unchanged).
- The 83 original cases pass unchanged. Canonical bytes, the companions, every registered body,
  `C202_ASSIGNMENTS` and every pinned row digest are unchanged; the 83 new order pins are
  re-derived from the committed bytes by a test.
- **Changed existing assertions:** none. **Consumer changes:** none. At the base, the importers
  of `engine.data.data00f0` are DATA00F0's own tests and REPAIR01B's tests
  (`tests/engine/data/data00j0/test_e1_repairs.py`, `test_second_audit.py`,
  `tests/engine/foundation/fund02/test_e1_repairs.py`). All pass unchanged.
- New refusals: a plain-JSON instance deeper than 128 containers is refused. FUND02's parser
  can never produce one, and no registered schema is that deep. A dict/list *subclass* stays
  accepted by `json_instance` (it copies) and refused by `validate`, as before.
- `functools.cache.cache_clear` on the two accessors no longer exists; tests use
  `_reset_for_tests()`.
- The mutation pass in the run ledger covers 42 problem-reporting branches of the adapter and
  registry plus 8 further checks. Every mutant is killed; there are no equivalents. Survivors of
  the first pass (an unavailable group, the two `passed` terms of a directly built report, an
  unregistered inventory selection) got killing tests.
- D-DATA00J0-2 is re-verified on the repaired tree and closed. Its "applies ECMA semantics"
  sentence is qualified: semantics apply to JSON text, and lone surrogates and cycles are now
  refused before the engine.

## Alternatives considered

- **Hash the row with `json.dumps(..., sort_keys=False)`**: rejected by the contract and ADR-007
  (a second serializer).
- **Store the pointer sequences themselves**: 6695 pointers would bloat the module; a SHA-256 per
  case is what the contract offers as the alternative.
- **Pin only the body (`instance`)**: rejected; it leaves the body's position among the row's
  members unpinned, and the row-level pin contains the body sequence.
- **Apply the order pin to every row**: would add a redundant order problem to rows already
  reported as a different value, and change existing exact-problem assertions without gain.
- **Reject only lone surrogates, not paired surrogate code points**: a Python `str` never holds a
  decoded pair (the JSON decoder joins it into one code point), so any surrogate code point is
  unpaired text. One rule is simpler.
- **Catch `UnicodeEncodeError`/`RecursionError` around the engine**: hides the cause and still
  walks cycles; refusing non-JSON first matches ADR-019's instance contract.
- **Memoize shared containers once**: misses the depth bound when a shared container recurs
  deeper; walking again where deeper keeps the bound with at most 129 walks per container.

## Revisit trigger

- A canonical or operator decision changes the engine-cjson/1 nesting bound (D-REPAIR01B-3,
  REC.2); the instance bound follows `cjson.MAX_NESTING_DEPTH`.
- C202's committed bytes change (the order pins and row digests are re-derived together).
- A durable or multi-process schema registry replaces the in-process accessors (D-REPAIR01B-1).
- FUND04's closed validator or the F2 definitions change. Re-run the differential, and stop if
  FUND04 is ever more permissive.
