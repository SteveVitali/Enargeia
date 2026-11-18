# ADR-025: REPAIR01B recheck corrections (amends ADR-024)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01B
- **Requirement ids:** none owned (FUND02 owns none either)
- **Spec:** ticket 113a deliverables 2–4 and 7, AC1–AC4; D201 §4.2 (`08_data_platform.md`); ADR-022, ADR-023, ADR-024

## Context

A recheck review of open follow-up PR #20 (head `cba7c3f1`) closed all seven second-audit
findings. Its verdict was PASS-WITH-FIXES, with 1 minor and 4 nits (reviewer model and effort
unverified). ADR-024 is immutable, so this ADR records the corrections and amends ADR-024 where
its text overclaimed. Only FUND02 code and its tests changed. No canonical text, packet,
fixture, registered body or pinned digest changed. No output changed for any value `parse`,
`JsonNumber.from_int` or `JsonNumber.from_decimal` produces.

## Decision

1. **A huge exponent is a `CodecError` (N-1, minor).** ADR-024 §1 says that for the documented
   input types `encode` "either returns bytes that parse back or raises `CodecError`". At
   `cba7c3f1` that was false for an `int` exponent of more than 4300 decimal digits.
   `encode(JsonNumber(False, "1", 10**5000))` raised `ValueError: Exceeds the limit (4300
   digits) for integer string conversion` while building the token. `canonical()` and
   `as_decimal()` raised the same error.

   Now `JsonNumber.__post_init__` refuses an exponent `e` with `|e| >= 10**(MAX_NUMERIC_TOKEN -
   2)`, raising `CodecError` `reject_numeric_token_limit`. Such an exponent has at least 4095
   decimal digits, so even the shortest token `1e<e>` is over 4096 characters. The check is an
   integer comparison against a precomputed constant. It never converts the exponent to text.
   `canonical()` repeats the check for an `int` exponent, so a value mutated after construction
   (`object.__setattr__`) is refused in the same way. `encode` and `as_decimal` both go through
   `canonical()`, so every path that builds a token is now safe.

   The bound is just above every exponent the producers can make:
   - `parse`: a token of at most 4096 characters gives `|e| <= 10**4094 - 1`, for example
     `1e` followed by 4094 nines;
   - `from_int`: the exponent is the int's digit count;
   - `from_decimal`: `Decimal`'s exponents stay below about `10**18`.

   A parsed value whose canonical token is longer than 4096 characters is still refused by
   `encode`'s exact length check, exactly as before. An example is `12e` followed by 4093 nines,
   whose canonical form has 4098 characters.
2. **`e-0` is refused on output (N-2, nit).** The canonical-number output check was
   `e-?(?:0|[1-9][0-9]*)`, which accepted `e-0`. It is now `e(?:0|-?[1-9][0-9]*)`. A value
   mutated to exponent `"-0"` is refused with `reject_invalid_number`, never emitted.
3. **The fixture codec's `RecursionError` handler is removed (N-3, nit).** At the 128-container
   bound the handler in `fixture_python_json_ascii_sha256` was unreachable. CPython's C JSON
   encoder does not count Python frames against the recursion limit, and the handler's mutant
   survived. **This corrects ADR-024 §7.** It said that a `RecursionError` from a caller
   already near the interpreter limit "is mapped to `BindingError`, so none escapes". The claim
   now is narrower: **no `RecursionError` escapes for bodies within the 128 bound called from
   ordinary depth.** No more than that is claimed. The `producers.py` docstring says the same.
4. **Hashing allowlist entries are selected by AST (N-4, nit).** In
   `test_review_corrections.py`, `_HASHING_ENTRIES` used to select modules by the text
   `"import hashlib"`. That missed `from hashlib import …`, `hmac` and `_hashlib`, and it
   matched a comment or a string. It now uses `_DigestScan(tree).hashlib_imported`, the guard's
   own reading. Today the selected set is the same five modules. A future hashing entry whose
   imports the added-site snippets cannot use now fails the test's precondition loudly instead
   of dropping out of the parametrization.
5. **Two more known heuristic limits of the ownership guard (N-5, nit).** These add to ADR-024
   §4's list. The guard does not detect:
   - a **`JSONEncoder` subclass** (`class E(json.JSONEncoder): …`) instantiated or called with
     `sort_keys=True`. The guard recognises `json.JSONEncoder`, `json.encoder.JSONEncoder` and
     names bound to them, but not a class derived from one;
   - a **hand-sorted `json.dumps(dict(sorted(x.items())))` in a module that imports no hash
     module.** Without a hash module, neither the plain dumps nor the sorted items is a reviewed
     site. A digest computed over that output in another module goes undetected.

   ADR-023 §7 still holds: the guard is a heuristic test of the listed shapes, not a proof.
6. **Docstring.** The `cjson.py` module docstring now names the reject codes
   `reject_duplicate_key`, `reject_unsupported_type`, `reject_decimal_range` and
   `reject_numeric_token_limit`, the last one for the construction-time exponent bound.

## Consequences

- ADR-024 §1's claim now holds for any `int` exponent. An exponent that no token could carry is
  refused at construction with `CodecError`, a `ValueError`.
- Constructing a `JsonNumber` with `|exponent| >= 10**4094` is refused. No producer in the
  codebase makes one.
- The fixture codec's `RecursionError` claim is limited to bodies within the bound called from
  ordinary depth.
- The 128-container and encode-side token bounds stay implementation limits until the operator
  decides D-REPAIR01B-3. D-FUND02-2 stays OPEN.

## Alternatives considered

- **Raise `sys.set_int_max_str_digits` or catch the `ValueError`:** rejected. The first changes
  process-wide state. The second still converts a huge int to text before refusing it.
- **Check the exact token length in `__post_init__`:** rejected. `parse` legitimately makes
  values whose canonical token is up to 4102 characters. D201 §4.2 fixes the 4096 bound on the
  parse side, so such values must still parse and be refused only by `encode` (ADR-022).
- **Use a `bit_length()` threshold:** equivalent but less exact. A threshold of 13601 bits
  would also be sound. The decimal constant states the reason directly.
- **Keep the `RecursionError` handler as a defence:** rejected. It was unreachable at the
  bound, and an untestable branch overstated the guarantee.

## Revisit trigger

- The operator's decision on D-REPAIR01B-3.
- A change to `MAX_NUMERIC_TOKEN` or to the D201 §4.2 parse bound.
- A Python version whose JSON encoder counts frames differently, or a body bound above 128.
- A guard bypass of either newly listed shape found in the codebase.
