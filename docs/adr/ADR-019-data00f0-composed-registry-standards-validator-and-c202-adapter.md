# ADR-019: DATA00F0 composed schema registry, standards-engine validator and the C202 fixture-schema adapter

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00F0
- **Requirement ids:** none owned (fixture/schema producer contribution; `requirements-owner.json` has no roots)
- **Spec:** ticket 113 "C202 static schema producer contribution", Acceptance 1–5, and its two "Amended 2026-11-17" notes (A/E boundary, shared registration with DATA00J0, scope correction, 83-case adapter, registry = `engine.data.data00j0`); packet `docs/build/planning/v09/packets/DATA00F0/companion.json` (`selections`, `c202_fixture_schema_adapter`, `c202_schema_uri_bindings`, `c202_local_schema_bases`, `c202_static_validation_boundary`); ADR-016, ADR-017, ADR-018; DEFERRALS D-SEM00F-2, D-DATA00J0-2

## Context

DATA00F0 must (a) register its own 66 schema selections (D202 37, D201 23, C202 5, C201 1) in
DATA00J0's single registry under their unchanged original URI, version and digest, consume the 110
shared ones without re-registering them, and prove a closed 180-entry union; (b) expose the
composed registry *and a validator* to DATA00F1 and SEM02A; and (c) own the complete C202
fixture-schema adapter: all 83 original cases (66 journey artifacts, 7
`/x_review_correction_instances`, 10 `/schema_instance_checks`) validated through "the standard
registered-schema validator", with bodies from SEM00F's handles and no second loader.

No JSON Schema engine existed in the build: DATA00J0's `shape.py` is a hand-written keyword check
and D-DATA00J0-2 waits for "the first ticket that adds a JSON Schema standards engine". SEM00F
is test-only: no non-test `engine/` module may import it (ADR-016 compensating control).

## Decision

1. **Registry** (`engine/data/data00f0/registry.py`): `f0_registry()` = one cached
   `j0_registry().extend("DATA00F0", [Selection(d, s) for the 66])`. The four J0 documents are
   reused as the same `SchemaDocument` objects; D202 is added as
   `urn:enargeia:engine-phase2:D202:contracts:1`, version `1`, committed-bytes SHA-256
   `7e60c48c…c0ae` (its `$id`; equals the planning `original_sha256`). Bodies are read from the
   pinned bytes, never copied. `inventory_problems` is the ordered oracle over the companion's
   176 selections across both registrars (ADR-018 §6): order, registrar and typed body equality,
   strict everywhere except the four F-023 bodies (C202 EmissionRule, IRExpression; D202
   ValueResult, Diagnostic), which a test proves are exactly the ones needing `key_order=False`.
   `composition_problems` restates the union's invariants (J0 entries unchanged and first, exactly
   the 66 own, five documents, no whole-document URI, closed `$ref`).
2. **Validator** (`validator.py`): the standards engine is `jsonschema` 4.26.0
   (`Draft202012Validator`) with `referencing` 0.37.0, plus `regress` 2026.9.1 for ECMA-262
   regular expressions (all pinned in `uv.lock`; versions at least ten weeks old). It never reads
   files: each registered document becomes one in-memory projection holding only its registered
   `$defs` (plain copies of the exact FUND02 bodies; integers only, by J0's stdlib-parity rule),
   reachable under the original document URI (absolute refs such as the F2 URN) and an internal
   hierarchical base `file:///<repository path>` (relative refs such as `C201-contracts.json#…`),
   which reproduces `SchemaRegistry.resolve_ref` (ADR-017 §4). An unregistered body is
   unreachable, so no partial or substituted body can validate. The resource registry has no
   retrieval function: nothing is fetched.
   - `pattern` uses ECMA-262 (`regress`, `u` flag): `$` does not match before a trailing line
     feed, unlike Python `re` (a 64-hex digest plus `\n` is refused). A registered body using
     `patternProperties` (jsonschema would apply Python `re`, also inside `additionalProperties`)
     or a pattern that is not ECMA-262 is refused when the validator is built. No registered body
     uses `patternProperties`; all 10 patterns compile.
   - `format` is an annotation (the 2020-12 default, as in the G2 design-phase validation
     environment, which ran without a FormatChecker); RFC 3339 instants stay SEM00F's static check.
   - Instances must be plain JSON values (`dict` with `str` keys, `list`, `str`, `int`, finite
     `float`, `bool`, `None`); anything else (e.g. a FUND02 `JsonNumber`, a tuple) is refused.
   - `validate(instance, uri[, fragment], version=, digest=)` goes through `registry.require`, so
     a schema or version/digest substitution is refused; `validate_entry` refuses an entry of
     another registry.
   - Evidence methods: `meta_schema_problems()` (every body against the official 2020-12
     meta-schema shipped offline by `jsonschema-specifications`), `ref_agreement_problems()`
     (every `$ref`: the engine's target is the very projection node `resolve_ref` names, compared
     by object identity), `pattern_inventory()`.
3. **Adapter** (`assignments.py`, `adapter.py`): the 83 assignments are pinned in companion order
   (case selector, original case metadata with types and member order); the body selector is
   `<case>/instance` and the target `C202-contracts.json#/$defs/<schema_def>`.
   `run_c202_adapter(fixture)` takes SEM00F's loaded `PopulatedFixture` from the caller (a
   structural `Protocol`; the module does not import SEM00F and does not read C202), refuses a
   non-`synthetic-fixture` realm, a fixture claiming runtime authority, or a source other than the
   registered C202 bytes, and reports problems by code: coverage (missing/unassigned/repeated
   case), record (SEM00F artifact record or its schema assignments differ), body (row or record
   body not equal to SEM00F's exact parse), metadata (changed expectation or schema_def against
   the pinned original), schema (target unregistered or not at the pinned version/digest) and
   outcome (structural result differs from `expected_valid`).
   The companion prose "6 schema_instance_checks, 7 correction_instances and 10
   review_correction_instances" is superseded by its assignments list and the source (66 + 10 + 7),
   as the root note says; the sources agree with 66 + 10 + 7.
4. **Location.** A library (no database object, grant, route or operation; F-013 not triggered),
   `engine/data/data00f0/`, tests in `tests/engine/data/data00f0/`. Consumers (DATA00F1, SEM02A)
   use `engine.data.data00f0` (`f0_registry`, `f0_validator`, `SchemaValidator`, `run_c202_adapter`).

## Consequences

- One registry, one standards validator, original identities; the 83 cases reach their expected
  structural outcome (76 valid, 7 invalid, each failing at the location its own reason names).
- D-DATA00J0-2's three checks now run (meta-schema, `$ref` agreement, ECMA-262 patterns), with no
  disagreement except the recorded Python-`re` `$` difference, which no consumer relies on.
- New runtime dependencies (jsonschema, referencing, jsonschema-specifications, rpds-py, attrs,
  regress); rpds-py and regress are compiled wheels (cp313 manylinux x86_64 wheels are locked).
- Static structural conformance only. The semantic constraints C202 says JSON Schema cannot prove,
  SEM00F's integrity recipe, R1 mutation-guard enforcement (SEM04E), the ordered journey (SEM05)
  and every runtime, source, human or production claim stay their owners'.
- The root note's "68 of the 66 bodies' `$ref`s point into J0-registered documents" states no
  counting rule (the code observes 127 references from own bodies resolving to J0 entries, 22
  distinct J0 targets); the tests assert the invariant (own bodies close only over the union),
  not the number.

## Alternatives considered

- **A hand-written validator over the 22 keywords used**: rejected; "standard registered-schema
  validator" and D-DATA00J0-2 call for a standards engine, and hand-written semantics would be a
  second, unverified interpretation.
- **Python `re` for `pattern`** (jsonschema's default): rejected; 2020-12 specifies ECMA-262 and
  Python's `$` accepts a trailing line feed in digests.
- **Format assertion**: rejected for now; not the 2020-12 default, needs further dependencies, and
  instants are already checked statically by SEM00F.
- **Rewriting relative `$ref`s or using the URN as the only base**: rejected; bodies are never
  changed, and a URN base gives RFC 3986 no hierarchy for `C201-contracts.json#…`.
- **The adapter in a test package or inside SEM00F**: rejected; DATA00F0 owns it as an interface
  for later tickets, and SEM00F's package is SEM00F's. A structural protocol keeps the realm rule.

## Revisit trigger

- A registered body needs `patternProperties`, `format` assertion, `$anchor`/`$dynamicRef`, or a
  fractional number.
- A second runtime must validate these schemas (cross-runtime agreement, cf. D-FUND02-2).
- SEM02A lands the durable operator registry: move these entries there with the same identities.
- A canonical amendment changes any pinned file's bytes or the C202 case list.
