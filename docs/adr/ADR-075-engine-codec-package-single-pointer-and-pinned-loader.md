# ADR-075 — engine.codec: one package, one RFC 6901 pointer and typed comparison, one pinned loader

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG03A (115g), B45; implements ADR-069 §1, §3, §7, §8 and ADR-070 §6 for the codec
- **Requirement ids:** B45; CODEORG03A AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115g_CODEORG03A__engine-codec-package.md
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The codec lived in `engine/foundation/fund02` and published every symbol twice: once by name, once
through a re-exported submodule (FOUNDATION-SRC-21). Its general pinned-document loader,
`conformance.load_source`, sat in the vector oracle and raised a bare `ValueError`
(FOUNDATION-SRC-14). The RFC 6901 pointer, the typed comparison of two JSON views and the
"hash, then parse twice" loader existed in three to four copies (APP-02, APP-TESTS-22):
`data00j0/pointer.py` (also used by data00f0), `data00f1/sources.py`, `sem00f/source.py`, the
admin `load_source` callers, and inline token unescapes in the workbench catalog, the SEM00F
journey, the schema registry and the validator. A ticket-import ban had forced the copies.

The contract fixes the target modules and the rule that every consumer keeps its results and
exception types, with the behavioural differences as explicit parameters. It leaves these readings
to the implementation.

## Decision

1. **Package and public API.** `engine/codec/` holds `canonical_json` (was `cjson`), `digests`
   (was `profiles`), `refs`, `literals` (was `values`), `producer_codecs` (was `producers`),
   `conformance`, and the new `json_pointer` and `pinned`. The files moved with `git mv`, so every
   seal, sentinel, singleton and identity-compared class (`ZERO`, `PROFILES`, `SUBJECT_BUILDERS`,
   `PRODUCER_CODECS`, `ENGINE_CJSON`, `FIXTURE_PYTHON_JSON_ASCII`, `NativeRef`, `JsonNumber`) is
   one object. `engine/codec/__init__.py` lists symbols only in `__all__`; it no longer
   re-exports submodules (Python still binds an imported submodule as a package attribute; the
   rule is the published API). Production consumers import every name from `engine.codec`; tests
   may import the modules (ADR-069 §2), so the moved and rewritten test imports keep their module
   form (`canonical_json as cjson`) and CODEORG03B regroups the codec tests. The public API adds the
   names consumers already took from internal modules: `MAX_NESTING_DEPTH`, `MAX_NUMERIC_TOKEN`,
   `C201_SCHEMA_ID`, `C202_SCHEMA_ID`, `D201_SCHEMA_ID` and `C202_PORT_NATIVE_KINDS`. It also adds
   `D201_CONTRACTS_PATH` and `D201_CONTRACTS_SHA256`, which `conformance` owns and CODEORG09's
   consumers will import (ADR-070 §6). `engine.codec.conformance` stays the vector-oracle module
   imported by name (the module-map entry point). No alias of an old path is left (ADR-069 §7).
2. **One pinned loader (`pinned.py`).** `load_pinned_json(data, sha256, name)` checks the SHA-256
   of the exact bytes, then parses them with engine-cjson/1. `load_pinned_views` also returns the
   stdlib `json` view (`PinnedJson(exact, plain)`). `require_pinned_bytes` is the check alone, and
   `sha256_problems` is its decisive test seam. A mismatch raises `PinnedSourceError(ValueError)`
   with the former message, `"<name>: sha256 <actual> != pinned <expected>"`. A strict-parse failure
   raises the codec's `CodecError` unchanged, as `load_source` did. So the admin callers see the
   same messages; the mismatch type is now a `ValueError` subclass (FOUNDATION-SRC-14 asks for a
   typed error), so every `except ValueError` still catches it. `tests/engine/codec/test_pinned.py`
   pins the message, the type and the parse-before-plain-view order. data00j0, data00f1 and SEM00F map the two failures onto their
   own `source-hash` and `source-parse` codes with the former detail text. The stdlib view is read
   only after the strict parse succeeds. Once that parse succeeds, `json.loads` cannot fail: the
   bytes are valid UTF-8 JSON with no duplicate key or BOM, and every number token has at most 4096
   characters, below the 4300-digit integer limit. So data00j0 now reading the plain view before
   its identity check changes no outcome. `load_source` is removed (module-map symbol row).
3. **One pointer and typed comparison (`json_pointer.py`).** The module owns:
   - `PointerError(LookupError)`;
   - `escape` and `unescape`;
   - `resolve_pointer(document, pointer, *, error=PointerError)`;
   - `value_problems(exact, plain, at="", *, key_order=True, sort=True)`;
   - `typed_problems(expected, actual, *, unordered=frozenset())`.

   The two comparisons are two contracts, not copies of one, and they keep their former messages.
   `value_problems` checks that an exact view agrees with the plain view of the same document; it
   was the data00j0 function and the SEM00F `typed_value_problems`. `typed_problems` compares two
   JSON values, each side exact or plain, strict on types; it was the data00f1 function. The
   differences between the former copies are parameters:
   - `key_order` (data00j0);
   - `unordered` (data00f1);
   - `sort=False` (SEM00F reported in walk order and quotes its first five problems);
   - `error` (each consumer's exception class).

   Leading zeros, `~` escapes and float refusal were the same in every copy and are tested once.
4. **Exception classes stay what callers catch.** data00j0's pointer module *is* the codec module
   now, so data00j0 and data00f0 catch the codec's `PointerError` itself. data00f1 (`sources`) and
   SEM00F (`source`, re-exported by the package) keep their own `PointerError` as a subclass of the
   codec's. Each also keeps a one-line `resolve_pointer` that calls the codec's with
   `error=PointerError`, so no `except` clause and no asserted type changes. These are bindings of
   the one resolver, not copies. The inline unescapes in the catalog, the journey `_locate`, the
   registry's `_schema_position` and the validator call `unescape`. Their walks keep their own
   semantics: object members only in the journey, a parent walk that sets a member in the catalog.
5. **Known result change, one message.** Every former copy accepted a Unicode decimal digit as an
   array index (`str.isdigit`), and the codec keeps that. The former SEM00F copy printed an
   out-of-range index as its integer value; the other copies, and now all consumers, print the
   token as written. For an ASCII token the two texts are equal, so no case of the former suites
   changes. `test_a_non_ascii_digit_index_is_reported_as_written` pins the difference.
6. **Differential oracle in tests.** `tests/engine/codec/test_json_pointer.py` keeps the former
   implementations verbatim at `de745922` as a deliberate independent oracle. Only their names
   change, so the three can live in one module. Over the union of the former suites' cases, each
   consumer's current path and its former copy give equal results, equal exception type (the
   consumer's caught class for a former `PointerError`) and equal message. The data00j0
   E1-07-005 differential ("accepted duplication") now compares the codec with itself. It stays,
   with a comment that points here.
7. **Sole-owner guard.** `tests.support.codec_guard.sole_owner_violations` reports, outside the
   codec:
   - the RFC 6901 escapes `~0`/`~1` as a string value;
   - a hash module together with a JSON parse (`json.loads`/`load` or the codec's `parse`), a
     second pinned loader.

   `tests/architecture/test_codec_sole_owner.py` runs it over every engine module, with seeded
   copies (the former pointer and loader shapes, aliased forms) and the four former owners with a
   copy appended. The typed comparisons are not scanned (no robust syntactic signature). The
   differential tests and review cover them.
8. **Guards and tables, updated by removal only.**
   - The dependency-rules layer table maps `engine.codec` to `codec` in place of
     `engine.foundation.fund02` and `engine.data.data00j0.pointer`.
   - The 30 known internal imports of codec or pointer modules are deleted: every importer now
     takes the names from the package.
   - The `engine/foundation/fund02` ticket-name row is deleted.
   - No entry is widened.
   - The codec guard names its owner by the `engine.codec` module object.
9. **Test edits beyond import lines** (intent unchanged):
   - `conformance.load_source(...)` becomes `load_pinned_json(...)` in the codec conftest and
     `test_vectors.py`.
   - The import texts inside the guards' input strings name `engine.codec` (they model a module
     that imports the codec).
   - SEM00F's `test_source.py` calls `value_problems(..., sort=False)` in place of the removed
     `typed_value_problems`.
   - The data00j0 decisive "digest" check patches `engine.codec.pinned.sha256_problems`, where the
     decisive pin check now lives; without the patch the registration is refused, with it accepted.
   - The data00j0 E1-07-005 comment, its SEM00F comparison line and its `escape` assertion, which
     named SEM00F's removed `escape` (§6).
   - The seeded-path strings of two dependency-rules controls name `engine/codec`.

## Consequences

- One import path per codec symbol; finding a pointer or pin check means reading `engine/codec`.
- data00f1 and SEM00F no longer hash or parse their sources themselves. A later change to pointer
  or number semantics is made once.
- `engine/foundation/fund02/`, `engine/data/data00j0/pointer.py` and `tests/engine/foundation/fund02/`
  are gone; the codec tests run from `tests/engine/codec/` unchanged except imports (CODEORG03B
  regroups them).
- D-FUND02-1, D-FUND02-2 and D-REPAIR01B-3 keep their owners and duties; their code locators now
  read `engine.codec` (dated routing note in DEFERRALS).

## Alternatives considered

- **One comparison function with a dialect switch.** It would merge two contracts behind a flag
  and keep two sets of messages. Rejected for two named functions in one module.
- **Delete the consumer `PointerError` classes and catch the codec's.** It changes the classes the
  tests assert and the SEM00F package exports. Rejected, as the contract requires.
- **Keep data00j0's `digest_problems` as the decisive seam and hash twice.** It would keep a second
  pin check in front of the loader. Rejected for the codec seam `sha256_problems`.
- **Replace the catalog and journey walks with `resolve_pointer`.** Their semantics differ: the
  catalog sets a member at a parent with `int()` indices, and the journey walks members only with
  its own error. Replacing them would change refusals on malformed packets. Rejected; only the
  token grammar moves.

## Revisit trigger

A consumer needs a pointer behaviour the parameters cannot express. A second runtime implements the
pointer or pinned loader (D-FUND02-2's corpus). A syntactic signature for a typed-comparison copy
becomes reliable enough to scan.
