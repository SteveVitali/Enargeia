# ADR-027: REPAIR01C independent-review corrections (amends ADR-026)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01C
- **Requirement ids:** none owned (DATA00F0 owns none either)
- **Spec:** ticket 113b deliverables 1–3, 5(d) and 6; ADR-019 §2 (plain-JSON instances); ADR-026 §1–2 and the item-6 differential

## Context

The independent review of REPAIR01C at `6abd64c8` returned PASS-WITH-FIXES: no blocker or major
finding, 4 minor and 4 nit. Seven findings are this ticket's (the eighth, the ledger edit, is the
coordinator's). All were reproduced at `6abd64c8`:

1. With `f0_registry()`'s lock removed (mutant L1) or its inner re-check removed (L2), all 162
   DATA00F0 tests passed. Every thread of the concurrency test called `f0_validator()` first, so
   the composed registry was always built under the validator's lock.
2. `_has_surrogate` called `text.encode`, so a `str` subclass overriding `encode` hid a lone
   surrogate; `validate` then raised `UnicodeEncodeError` from the ECMA `pattern`, and
   `json_instance` returned the subclass unchanged.
3. A value that holds one container object more than once (`n = [n, n]` repeated) expanded
   exponentially: in `json_instance`'s conversion (18 levels 0.11 s, 20 levels 0.42 s, 22 levels
   1.78 s) and in the engine, whose error message is the repr of the whole expansion (built in C,
   where no signal handler runs). 40 levels never finished. ADR-026 and the module docstring said
   no hang came from the walk.
4. Mutant V6 (the skip of an already-walked container removed) survived.
5. `json_instance` checked a `dict` subclass, then iterated it again to convert; a subclass whose
   second `items()` call returns a cycle raised `RecursionError`.
6. "FUND04 never more permissive" was stated without the corpus it was shown on.
7. The run ledger said "50/50 killed" without L1, L2 or V6.

## Decision

1. **A JSON value is a tree.** The one iterative walk (`validator._structure_problems`, serving
   `instance_problems`, `validate_entry` and `json_instance`) enters each container object once.
   A container met again on its own path is still a cycle; met again on another path it is
   refused as `container already reached by another path (shared)`. This supersedes ADR-026 §1's
   "a container shared by two paths is not a cycle; it is walked again only where it sits deeper".
   Every container is now walked once, so the walk is linear in the instance, a refused instance
   never reaches the engine or the conversion, and the depth bound holds on every path without
   re-walking.

   No instance produced by FUND02's `cjson.parse` or stdlib `json.loads` shares a container, so
   no result for one changes. Checked before the change: the only production caller,
   `run_c202_adapter`, validates bodies selected by SEM00F (`copy.deepcopy` of a parsed value,
   which never shares). With the change applied, the data and foundation suites (1384 tests,
   including the FUND04 differential and all 83 C202 cases) gave 1382 passed and 2 failed: the
   two tests below, both of which asserted ADR-026's shared-container behaviour on purpose.
2. **Exact types only.** Strings must be exactly `str`, containers exactly `dict` or `list`, for
   `json_instance` too (ADR-026 kept accepting `dict`/`list` subclasses there). A subclass is
   reported as `<type> is not a plain JSON value`: it may override `encode` or iteration, so what
   was checked need not be what is validated or converted. The conversion iterates with
   `dict.items(value)`. `_has_surrogate` calls `str.encode(text, "utf-8")` (defence in depth: with
   the exact-type check it is equivalent to `text.encode`, mutant V11).
3. **Decisive lock tests.** The concurrency subprocess runs three scenarios: every thread
   validator-first (as before), every thread registry-first, and mixed. Only the last two reach
   `f0_registry()` outside the validator's lock; both kill L1 and L2 (8 registry builds registry-first and 5
   mixed, instead of 1; validator-first still builds once under either mutant).
4. **The differential's claim is qualified.** FUND04's closed validator is never more permissive
   than `f0_validator` *on the named corpus*: FUND04's conftest `World` bindings and evaluations
   (and their fields) and their mutants, 1266 instances over the six shared F2 definitions.
   It is not a proof over all instances. `AGENTS.md`'s DATA00F0 sentence says so.

## Consequences

- `instance_problems` reports one problem per extra occurrence of a shared container; a value
  that used to validate as its tree expansion is now an `InstanceError`. A caller holding such a
  value must pass a tree (a parsed value, or a structure built without reusing a container
  object; `copy.deepcopy` keeps any sharing its input has).
- **Changed existing tests (flagged).** Both are REPAIR01C's own tests of ADR-026 behaviour that
  this ADR reverses; the sharing in them is deliberate, not incidental, so their assertions
  changed rather than their values:
  - `test_over_deep_and_shared_instances`: the shared value is now refused (two named problems,
    `json_instance` raises); the same value as a tree (deep copies) still validates and converts.
  - `test_a_shared_container_is_rechecked_where_it_sits_deeper` is renamed
    `test_a_container_reached_shallow_and_again_deep_is_refused_as_shared`: the shared container
    is refused where it recurs, and its tree form (a deep copy at depth 3) is still held to the
    nesting bound with the same problem as before.
  No fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or
  `C202_MEMBER_ORDER` changed. No consumer changed.
- The adapter, registry, member-order pins and the 83 C202 outcomes are unchanged.
- Structural only, as before: no runtime eligibility, source truth or authorization.

## Alternatives considered

- **Keep shared containers and memoize the engine or the conversion.** The engine is
  `jsonschema`; its error messages repr the instance, so the expansion cannot be avoided without
  wrapping or patching the engine (a second validator path). Refusing is simpler and correct:
  FUND02's parser and stdlib `json` never produce sharing.
- **Convert subclasses during the checked walk** (`dict.items` in the walk, building the copy
  there). Keeps subclass acceptance in `json_instance` but leaves `validate` refusing them, two
  rules for one notion of "plain JSON". Refusing everywhere is one rule.
- **Test the surrogate with a U+D800–U+DFFF scan.** Equivalent once the type is exact; the exact
  type also closes the conversion leak (a subclass returned unchanged).

## Revisit trigger

- A producer of instances that legitimately shares containers (an object pool, an interning
  parser) becomes a validator caller.
- The engine is replaced or stops repr-ing instances in its messages (the shared refusal would
  still be required for the conversion).
- FUND04's closed validator, the F2 definitions or the FUND04 `World` corpus change: re-run the
  differential and restate its corpus.
