# ADR-109: The codec pointer's array-index grammar is exactly RFC 6901

- **Status:** Accepted
- **Date:** 2026-11-28
- **Ticket:** REPAIR01A (117a), coordinator scope note 2026-11-26T12:09:03Z
- **Requirement ids:** none owned
- **Amends:** ADR-075 (the accepted non-ASCII index reading and its one changed message), ADR-076 §6 (routing). Otherwise unchanged.
- **Spec:** RFC 6901 §4 (`array-index = %x30 / ( %x31-39 *%x30-39 )`); LEDGER finding F-042; DEFERRALS D-CODEORG03A-1

## Context

`engine.codec.resolve_pointer` tested an array token with `str.isdigit()` and then `int()`. That
accepted non-ASCII decimal digits (`/arr/١`, `/arr/１` resolved to element 1), against RFC 6901 and
the module docstring, and raised a bare `ValueError` for a digit `int()` refuses (`/arr/²`) or a
token of more than 4300 digits. That `ValueError` escaped every consumer's `except PointerError`:
the schema registry's `$ref` resolution and registration, and the contract-case harness. CODEORG03A
preserved the behaviour because its contract barred codec changes.

## Decision

1. An array token must fully match `0|[1-9][0-9]*` (the literal ASCII range; never `\d` or
   `str.isdigit`). Anything else is `PointerError(... is not an array index)`, raised in the
   caller's `error=` class.
2. A canonical index with more digits than the array length's decimal form is out of range before
   `int()` runs; otherwise `int(token) >= len(node)` decides as before. Messages are unchanged
   (`is not an array index`, `index <token> out of range`).
3. Object members are unaffected: any string names a member.
4. Intended test change (flagged): the frozen-oracle differential in
   `tests/engine/codec/test_json_pointer.py` now lists `MALFORMED_INDEX_POINTERS` (`/arr/²`,
   `/arr/٠`): the former copies accepted or raised `ValueError`; the codec refuses them in the
   consumer's class. Every other pointer must still equal its former copy. The former
   `test_a_non_ascii_digit_index_is_reported_as_written` becomes
   `test_a_non_ascii_digit_index_is_refused_unlike_the_former_copies`; the former-copy oracle
   assertions stay.

Tests: `tests/engine/codec/test_json_pointer_indexes.py` (grammar, caller class, long indexes),
`tests/engine/schemas/test_ref_array_indexes.py` (registry `$ref`) and
`tests/engine/synthetic/contract_cases/test_case_selector_indexes.py` (case harness), each failing
on the base `345fe94f`.

## Consequences

Every malformed index is a `PointerError` that consumers already handle. No committed pointer,
`$ref` fragment or case selector uses a non-ASCII or over-long index, so no registered entry,
fixture result or digest changes.

## Alternatives considered

- **Keep `isdigit` and catch `ValueError` in each consumer:** spreads the grammar over consumers and
  keeps the non-RFC acceptance. Rejected.
- **`int()` with a raised limit:** still converts arbitrarily long attacker-supplied tokens.
  Rejected.

## Revisit trigger

A consumer needing the RFC 6901 `-` (past-the-end) token, or a pointer grammar change in RFC 6901
errata.
