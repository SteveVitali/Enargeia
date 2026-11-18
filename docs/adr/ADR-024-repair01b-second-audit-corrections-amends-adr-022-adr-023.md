# ADR-024: REPAIR01B second-audit corrections (amends ADR-022, ADR-023)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01B
- **Requirement ids:** none owned (FUND02 and DATA00J0 own none either)
- **Spec:** ticket 113a deliverables 2–4, 7 and 15, AC1–AC4 and AC7; D201 §4.2 (`08_data_platform.md`); ADR-022, ADR-023

## Context

A second independent audit of open follow-up PR #20 (head `c7d52700`) returned
PASS-WITH-FIXES: 0 blocker, 0 major, 7 minor, 3 nit (auditor model and effort unverified).
ADR-022 and ADR-023 are immutable, so this ADR records the corrections and amends them where
their text overclaimed. No canonical text, packet, fixture, registered body or pinned digest
changed. No FUND04, DATA00F0 or SEM00F code changed.

## Decision

1. **Every encode output parses (finding 1).** ADR-022's Consequences say "Every encode output
   parses again". At `c7d52700` that was false for some inputs:
   - `JsonNumber(False, "1", 1.5)` encoded as `1e1.5`, a `True` exponent as `1eTrue` and a
     string exponent `"x"` as `1ex`;
   - `JsonNumber(False, 1, 0)` raised `AttributeError`;
   - a mapping whose iterator yields a key twice encoded `{"a":…,"a":…}`, which `parse` refuses;
   - a mapping whose `__getitem__` raises gave a bare `KeyError`.

   Now:
   - `JsonNumber.__post_init__` requires `type(negative) is bool`, `type(digits) is str` (in
     the documented digit form) and `type(exponent) is int`. Anything else raises `CodecError`
     `reject_invalid_number`, and so do subclasses.
   - `encode` checks each number token it emits against the canonical grammar. A value
     mutated after construction (`object.__setattr__`) is refused, never emitted.
   - Keys are compared as exact `str` text. A repeated key raises `reject_duplicate_key`, even
     from str subclasses that are equal but hash apart.
   - A failing `__iter__`/`__getitem__` becomes `CodecError` `reject_unsupported_type`.
   - String values and keys are rendered from an exact `str`, so a subclass cannot override
     `translate`. A `Decimal` subclass is read through `Decimal(value)`, so an overridden
     `as_tuple` is ignored.

   For values built from the documented `JsonValue` types, `encode` either returns bytes that
   parse back or raises `CodecError`.
2. **`as_decimal` range (finding 2).** `JsonNumber.as_decimal` raises `CodecError`
   `reject_decimal_range`, not `decimal.InvalidOperation`, when the exponent is outside what
   `Decimal` can represent (`1e1000000000000000000`, `12345e999999999999999998`). It does the
   same when the caller's context does not trap `InvalidOperation`, where a NaN would
   otherwise come back. Inside fund02/data00j0:
   - `data00j0/shape.py` decides a count keyword (`minLength`, `maxItems`, …) from the exact
     digits and exponent. It never builds an `int` or `Decimal` first. A count whose exponent is
     above 18 is a shape problem ("exceeds the count bound 1e19"), like `refs._integer`'s bound.
     `{"minLength": 1e100000000}` hung `register` for more than 150 s at `c7d52700`; it now
     returns promptly with a `selection` refusal.
   - `multipleOf` takes its sign from the exact fields. A value `Decimal` cannot hold is a shape
     problem, never an escaping exception.
   - **A count above 1e19 is an implementation limit.** A literal integer count of 20 or more
     digits used to register and is now refused. No registered body comes close: all 180 bodies
     still register.

   **Per-consumer effect** (each probed with `1e1000000000000000000`; their suites pass
   unchanged):
   - `fund02/refs._integer`: unaffected. It bounds the exponent (`> 18`) before converting.
   - `data00j0/pointer.value_problems` and `sem00f/source.typed_value_problems`: when the plain
     side is a float (the only stdlib decoding of such a token), they still report a typed
     difference. Only when the plain side is an `int` do they now raise `CodecError` (a
     `ValueError`) instead of `InvalidOperation` (an `ArithmeticError`). From `register` that
     cannot happen, because the plain view of a token over 4096 characters never exists and an
     exponent token decodes to a float. The pointer helper is unchanged, so the SEM00F
     differential stays exact.
   - `fund04/schemas.py` `_number_value` (through `validate`: `type: number`, `const`/`enum`,
     `minimum`): `CodecError` instead of `InvalidOperation`. `SchemaError` is also a
     `ValueError`, so a caller that catches `ValueError` now catches both. FUND04 code is
     unchanged; REPAIR01A owns any mapping.
   - `data00f0/validator.plain`: `CodecError` instead of `InvalidOperation`. A registered
     body's numbers are integer tokens of at most 4096 characters (J0's typed-value check
     refuses any other), so `plain` cannot meet one in the composed registry.
   - `data00f0/validator.json_instance`: unaffected. It refuses `exponent >= 4096` first, with
     `InstanceError`.
3. **A `$ref` lands on a schema position (finding 3).** ADR-022 §7 checked only the target's
   type, so `#/$defs/A/properties`, `#/$defs/A/examples/0` and `#/$defs/A/const` registered
   whenever the value there was an object. `resolve_ref` keeps the type check and adds a
   position check, `registry._schema_position`, built on shape's `_SCHEMA`, `_SCHEMA_MAP`
   and `_SCHEMA_LIST`. The pointer inside the registered entry must be:
   - empty (the entry itself);
   - a member of a schema-map keyword;
   - an item of a schema-list keyword;
   - or the value of a single-schema keyword, recursively.

   Proven first: all 696 `$ref`s in the 180 bodies of the composed union resolve directly to an
   entry (inner pointer `""` for every one), so closure and DATA00F0's ref agreement are
   unaffected.
4. **The ownership guard covers more shapes (finding 4).** The guard missed these shapes:
   - a sorted dumps hashed in another module;
   - `getattr(json, "dumps")`;
   - `json.encoder.JSONEncoder(sort_keys=True)`;
   - a hand-sorted `json.dumps(dict(sorted(x.items())))` plus hashlib;
   - `sys.modules["hashlib"]`, `_hashlib` and `hmac.digest`.

   `_DigestScan` now:
   - flags any `json.dumps`/`dump`/`JSONEncoder` with `sort_keys` not literally false outside
     fund02, **with or without** a hash module. This includes `json.encoder.JSONEncoder` and
     `from json.encoder import JSONEncoder`;
   - flags a hash module (`hashlib`, `_hashlib`, `hmac`) together with any dumps call, or with
     a `sorted(<x>.items())` value that is not a loop or comprehension iterator;
   - resolves `getattr(json, "dumps")` (a folded name), `sys.modules[...]`,
     `sys.modules.get(...)` and `from sys import modules`.

   Site kinds are `hashlib`, `sorted-dumps`, `dumps` and `sorted-items`. A hashing module pins
   all its sites; a non-hashing module pins only its sorted dumps.

   **The reviewed allowlist gains four modules.** The three installer JSON digests the auditor
   named, and one more the widened rule caught:
   - `engine/foundation/fund01_2/definition.py`: `definition_digest` (1 hashlib, 1 dumps,
     1 sorted-items) backs the pinned `INTEGRATED_DEFINITION_SHA256`; `installed_definition`
     returns the key-sorted snapshot (1 sorted-items);
   - `engine/foundation/fund01_2/manifest.py`: `sequence_digest` (1 hashlib, 1 dumps) pins the
     J1 statement split; also `verify_tail_bytes` (1) and `assemble_from` (2) hashlib uses;
   - `engine/foundation/fund02_1/artifacts.py`: `sequence_digest` (1 hashlib, 1 dumps) pins the
     J2 statement split; also `apply_source_amendments`, `verify_artifact_bytes` and
     `statement_sha256` (1 hashlib each);
   - `engine/foundation/fund02_1/installer.py` (new, not in the audit's list):
     `StorageEvidence.to_json` (1 sorted-dumps) is an unhashed evidence rendering, and the module
     imports no hash module. The "any sorted dumps" rule flags it.

   None of these modules changed, and no digest is re-pinned.

   **Known heuristic limits:** the guard does not detect names spelled at run time
   (`.lower()`, `[::-1]`, `bytes([...])`, `.replace`) or hand-written encoders. ADR-023 §7
   still holds: this is a heuristic test of the listed shapes, not a proof.
5. **D-FUND02-2 versus D-REPAIR01B-3 (finding 5).** D-FUND02-2's REPAIR01B note says the second
   runtime "must agree byte-for-byte on both, including the refusals". D-REPAIR01B-3 withholds
   any claim that a second runtime must match those bounds. An appended, timestamped addition
   to D-FUND02-2 (not a status flip) makes its two bound legs depend on D-REPAIR01B-3's operator
   decision.
6. **A missing envelope member (finding 6).** A new test removes each of `id`, `version`, `kind`
   and `schema_version` from a journey record and re-hashes the C202 subject. It then asserts
   `BindingError`. This kills mutant P6 (`if name in artifact and …`). The code already refused
   it, so no code changed.
7. **Fixture-codec keys and depth (finding 7).** `fixture_python_json_ascii_sha256` (and so
   `verify_fixture_identity`) refuses two things with `BindingError`, checked iteratively before
   `json.dumps`:
   - a non-string object key. Stdlib `json` coerced `{1: "a"}` and `{True: …}` to the keys
     `"1"`/`"true"`, so two values shared one hash;
   - nesting deeper than `cjson.MAX_NESTING_DEPTH` (128). The deepest committed C202 record is
     14.

   A `RecursionError` from a caller already near the interpreter limit is mapped to
   `BindingError`, so none escapes. DATA00F0's adapter and SEM00F's journey pass unchanged.

### Nits

- **N1 (recorded limit):** `register()` on a fresh registry accepts a non-J0 file that claims
  C202's URI. `extend` from `j0_registry()` refuses it, because the URI is already registered
  with a different identity. A registry's URI uniqueness is per registry. J0's declared URIs are
  not reserved globally, and a consumer must start from `j0_registry()` (as DATA00F0 does) to
  get that protection.
- **N2:** percent-encoded fragments are not decoded; such a `$ref` fails closed. Left as is.
- **N3:** the `cjson.py` module docstring now labels the encode-side token refusal and the
  128-container bound as implementation limits (ADR-023 §6, D-REPAIR01B-3).

### Recorded deviation: existing test assertions changed (for coordinator confirmation)

Findings 3 and 4 require refusing shapes that some landed test assertions accepted. Each change
keeps the test's intent and asserts the repaired rule. No source vector, fixture, pinned digest
or canonical byte changed.
- `tests/engine/data/data00j0/test_registry.py`
  `test_a_ref_into_a_registered_body_resolves_to_its_sub_node`: it resolved
  `#/$defs/ArtifactRef/properties` (the bare map). It now resolves `…/properties/id` and
  asserts that the bare map is refused.
- `tests/engine/data/data00j0/test_e1_repairs.py`
  `test_values_returned_by_public_accessors_do_not_alter_the_registry`: `…/Digest/properties`
  becomes `…/Digest/properties/hex`, with the mutated member changed from `hex` to `pattern`.
- `tests/engine/foundation/fund02/test_e1_repairs.py`:
  - `test_the_ast_guard_still_allows_real_consumers`: two cases that are now violations moved to
    a "now reviewed" list asserted flagged: `json.dumps(record, sort_keys=True)` alone, and
    hashlib plus `json.dumps(sort_keys=False)`;
  - `test_the_dumps_allowlist_is_exact_and_not_stale`: the four new entries are added, and it
    now uses `_needs_digest_review`, which replaces `_hashes_sorted_json`.
- `tests/engine/foundation/fund02/test_review_corrections.py`:
  - three consumer cases are now asserted flagged;
  - the pinned-sites test compares `reviewed_sites()`;
  - the added-site test is parametrized over the hashing entries. The non-hashing entry is
    covered in `test_second_audit.py`.

## Consequences

- `encode`'s "every output parses" claim (ADR-022) now holds for the documented input types,
  with `CodecError` otherwise.
- Callers of `as_decimal` see `CodecError` (a `ValueError`) at Decimal's edge, never
  `InvalidOperation`.
- J0 refuses counts above 1e19 and `$ref`s to non-schema positions. Body authors must point a
  `$ref` at a schema.
- Any new sorted dumps outside fund02, and any new dumps or hand-sorted items in a hashing
  module, needs a reviewed allowlist entry and an ADR.
- The fixture codec refuses non-string keys and depth over 128.
- Fixture-verified only. D-FUND02-2 and D-DATA00J0-1 stay OPEN, and the bounds stay
  implementation limits until the operator decides D-REPAIR01B-3.

## Alternatives considered

- **Leave the pointer helper raising, or make it report a problem:** it stays unchanged.
  Reporting would break its exact agreement with SEM00F's helper, and J0 cannot reach the
  raising case.
- **Accept huge counts without any bound (they need no conversion):** rejected. That would
  register values the DATA00F0 projection would have to convert, and the auditor asked for the
  `refs._integer` bound.
- **Reserve J0's URIs in `register` (N1):** not done. Fresh registries are a test seam, and
  `extend` from `j0_registry()` already refuses the forgery.
- **Flag every `sorted(x.items())` in a hashing module, loop iterators included:** rejected. It
  would pin iteration that serializes nothing.

## Revisit trigger

- The operator's decision on D-REPAIR01B-3.
- A new hashing or sorted-dumps site in an allowlisted module.
- A body that needs a `$ref` to a non-schema position or a count above 1e19.
- A second engine-cjson runtime (D-FUND02-2).
- REPAIR01A's handling of `CodecError` in FUND04.
