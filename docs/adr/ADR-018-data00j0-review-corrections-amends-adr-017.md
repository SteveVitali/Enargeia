# ADR-018: DATA00J0 review corrections (amends ADR-017)

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00J0
- **Requirement ids:** none owned
- **Spec:** ticket 112 Acceptance 2 ("removing a decisive check makes a test fail") and its root clarification (the DATA00F0 extension seam); ADR-017

## Context

The independent fresh-context review (Claude Opus 5.5, effort high; PASS-WITH-FIXES, 0 blocker,
1 major, 4 minor, 6 nit) ran 49 mutants against the ADR-017 implementation. 11 survived, because
no test exercised the check concerned (M1). It also found four seam issues:

- DATA00F0 cannot compare its own companion bodies with `Selection.expecting`, because its
  delete/set factoring reorders members of four bodies: C202 `EmissionRule` and `IRExpression`,
  and D202 `ValueResult` and `Diagnostic` (m1).
- The registry could be built or mutated without the checks (m2).
- A positional `Selection(doc, sel, body)` silently dropped the body (m3).
- `$schema` was accepted inside a subschema body (m4).

ADR-017 is committed and immutable, so this ADR records the changes.

## Decision

1. **Targeted negatives for every surviving mutant** (`tests/engine/data/data00j0/test_strictness.py`):
   - a changed number in an expected body;
   - `true`/`1`, `null`/`false` and `"1"`/`1` inequality;
   - a fractional number in a selected body (stdlib/exact parity);
   - selectors outside the schema root;
   - a nested `$id` and a root without `$defs`;
   - a URI with a fragment;
   - exact RFC 6901 escape order and array indices.
2. **Order-insensitive expectations:** `SchemaEntry.problems_against(value, key_order=False)`,
   `Selection.expecting(..., key_order=False)` and `pointer.value_problems(..., key_order=False)`.
   With these, objects compare by JSON object equality; values, JSON types, numbers, nulls and
   array order stay exact. The default stays strict. DATA00F0 extends with its 66 using
   `key_order=False` against its own companion; a test runs exactly that and gets a closed
   180-entry union.
3. **Keyword-only expectation:** `Selection.expected` and `key_order` are keyword-only. A
   sentinel means "no expectation", so a JSON `null` is a real expected value.
4. **Enforced immutability:** only `register` and `extend` may build a `SchemaRegistry` (private
   build token). `__setattr__` and `__delattr__` raise, and the lookup maps are `MappingProxyType`
   views.
5. **Shape:**
   - `$schema` is refused inside a selected body, because 2020-12 forbids it below a resource root.
   - An empty `enum` stays refused. The spec says SHOULD be non-empty; refusing it is
     deliberately conservative.
6. **Recorded extension constraints:**
   - A body containing a fractional number (for example `multipleOf: 0.5`) cannot be registered
     while the stdlib-parity check stands. Lifting this needs its own decision.
   - `selection_problems` checks one registrar's entries in order. DATA00F0's oracle over the
     176 selections in its companion's order, across both registrars, is DATA00F0's to compose.
   - The re-pinned digests (n3) are kept and tested equal to the FUND04 and FUND02.1 constants.
     There is no C201 constant to import, and SEM00F's C202 constant is test-only.

## Consequences

Removing any decisive check now makes a test fail (the reviewer's recheck confirms or refutes
this). DATA00F0 has a supported deep-equality path. The registry cannot be forged or altered
in-process except through the checked constructors.

## Alternatives considered

- Making key order always insensitive: rejected. Strict order is the lossless default, and only
  one consumer's encoding needs the relaxation, so it is opt-in.
- Freezing the registry by convention only: rejected, because the review showed a forged
  registry was easy to build.

## Revisit trigger

A canonical schema with a fractional keyword value is selected, or a consumer needs a
cross-registrar inventory oracle in the library.
