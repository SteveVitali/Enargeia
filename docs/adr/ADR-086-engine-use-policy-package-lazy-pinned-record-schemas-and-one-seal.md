# ADR-086 — `engine.use_policy`: modules by responsibility, lazily loaded pinned record schemas, one seal

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG08 (115l), B45
- **Requirement ids:** B45; CODEORG08 AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115l_CODEORG08__engine-use-policy-package.md (incl. its D-CODEORG03A-2 and
  CODEORG07-review routing notes); ADR-009 §1; ADR-026–028; ADR-069 §3, §7, §8; ADR-073; ADR-085
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The source-use policy authority lived in `engine/foundation/fund04`, the last subpackage of the
`engine/foundation` layer label. Its evaluator module mixed requests, the algorithm, the seal, the
F2 gate and the identity adapters (FOUNDATION-SRC-16); `registry.py` and `entitlement.py` formed a
runtime import cycle broken by a function-local import (-13); `catalog.py` held plain `dict`
tables (-18) and derived its enums from `schemas.json`, which `schemas.py` read and parsed at import
with no code pin (-19); `HISTORICAL_TORONTO_USE_DECISIONS` was production data only tests read
(-20); `VersionRef` named a second shape beside `engine.codec.VersionRef` (-12); the root re-exported
whole submodules (-21). `schemas.py:97-101` walked `$ref` fragments by `/` without the RFC 6901
`~1`/`~0` unescape, a second pointer walker the codec guard cannot see (D-CODEORG03A-2). The test
conftest exported 21 helpers that tests and the data00f0 schema tests imported (D-CODEORG02-1,
APP-TESTS-03), and several assertions could not fail (FOUNDATION-TESTS-16).

## Decision

1. **Layout (module-map rows).** `engine/use_policy/`: `evaluation.py` (requests, `evaluate_use`,
   field disposition, identity adapters), `gate.py`, `registry.py` + `registry_records.py`,
   `records.py`, `vocabulary.py` (was `catalog.py`), `scope_rules.py` (was `rules.py`),
   `entitlement.py`, `record_schemas.py` + `record_schemas.json` (bytes unchanged, 100% rename).
   `engine/foundation/__init__.py` is deleted. No alias, no second import path.
2. **The gate module owns the sealed outcomes.** `_SEALED` must be one object in `gate.py`, and
   both `Evaluation.sealed` and the evaluator's `_record` use it, so the types the seal checks
   (`Evaluation`, `Binding`, `GateFailure`, `Projection`), `_canonical`, `_seal`, `gate_failure`,
   `gate`, `release_policy` and the `PolicySource` protocol with `UNAVAILABLE_POLICY` live in
   `gate.py`; `evaluation.py` imports them. Putting `Evaluation` in `evaluation.py` would need
   `gate → evaluation` for the type and `evaluation → gate` for the seal: a cycle. Every record,
   result, reason code, seal check and error message is unchanged (differential below).
3. **Cycle-free registry.** `Delegation`, `SourceHold`, `CustomerEntitlement`, `DecisionEntry` and
   `PolicySnapshot` move unchanged to `registry_records.py`; `entitlement.py` imports them at run
   time and `registry.py` imports `entitlement_excess` at module level. A test scans the package's
   module graph, function-local and `TYPE_CHECKING` imports included, and finds no cycle.
4. **Pinned, lazily loaded record schemas.** `RECORD_SCHEMAS_SHA256 = cccb4fbb…5c47` pins the
   packaged bytes. They are read on first use through `importlib.resources`, checked by
   `engine.codec.load_pinned_views` (pin before any parse; the stdlib view, the one the validator
   always read, is used) and parsed once under a lock, with `_reset_for_tests()` as the one test
   seam. `SCHEMAS` and the nine schema-derived enums of `vocabulary` (`ACTS`, `DIMENSIONS`, …) are
   declared names resolved by PEP 562 `__getattr__`; package modules read them as
   `vocabulary.ACTS` at call time. So importing `engine.use_policy` reads no file (child-process
   test). `SOURCE_SHA256` and the vocabulary tables are `MappingProxyType`. `SCHEMAS` is a
   read-only top-level view; the nested schema documents are the parsed JSON, not deep-frozen,
   because the pin tests compare them with the source selectors by equality and the keyword check
   requires `dict` nodes (as before, nothing writes them).
5. **`$ref` through the codec pointer.** `_resolve` resolves the fragment with
   `engine.codec.resolve_pointer` and keeps its `ValueError` messages. Every `$ref` of the
   extraction, every `<uri>#/$defs/<Name>` and every whole-document URI resolves to the very same
   object as the former walker (a frozen copy in the test); `a~1b`/`c~0d` now resolve as RFC 6901
   says. The two differ only on malformed fragments no registered reference uses (trailing or
   doubled `/`, a fragment without a leading `/`, array indexes). Closes the use-policy leg of
   D-CODEORG03A-2.
6. **The policy-record validator boundary.** `record_schemas`' docstring states that it is the
   closed policy-record validator ("schema" in the JSON Schema sense, as in `engine.schemas`),
   distinct from `engine.schemas`' validator: it asserts `format: date-time`, accepts lone
   surrogates the shared validator refuses as non-JSON, and is never more permissive on JSON-valid
   instances of the shared F2 definitions (ADR-026–028). Consolidation stays REPAIR01A's (F-030).
7. **Package root.** `__all__` lists the public names of every module (99), imported eagerly
   except the ten schema-derived ones (lazy, like `engine.security`'s identity names); no
   submodule is re-exported. The root binds the function `gate`, which shadows the submodule
   attribute of the same name: the module is reached by `from engine.use_policy.gate import …` or
   `importlib.import_module`. The function keeps its public name (architecture.md entry point).
8. **`RecordVersion`.** `records.VersionRef` is renamed `RecordVersion` (module-map symbol row); its
   F1 schema definition stays `VersionRef`, which is the wire name.
9. **Tests.** `tests/engine/use_policy/` (fixture `world` → `policy_world`; files by module or
   behaviour: `test_evaluation.py`, `test_record_schemas.py`, `test_sealing_limits.py`,
   `test_evaluation_row_identity_pg.py`; one function renamed to drop a ticket ID); the conftest
   declares one fixture. `World`, `Available`, the JSON builders and
   `HISTORICAL_TORONTO_USE_DECISIONS` are `tests/support/use_policy.py`; the data00f0 corpus
   imports them from there. `tests/architecture/test_support_imports.py` adds the moved names and
   a fixtures-only rule for `tests/engine/use_policy/` (no conftest or test-module import), with
   seeded controls. The engine-module seal scan moves from the security test to
   `tests/support/single_objects.py` (`holders(value, engine)`; the package is passed in, since
   test support may not import the `engine` root layer) and gains a use-policy seal test.
   Changed assertions keep their intent and can now fail: the lifecycle walk asserts it reached
   `active` (was `step < len(...)`), the synthetic-fixture test checks every resource's host,
   issuer and provenance (was `R1.id == "R1"`), the unknown-owner test reads the recorded decision
   back (had none), and the row-identity test reads the accepted row back (had none).
10. **CODEORG07 review fixes.** The internal-subpackage rule's advice named the subpackage
    (`import from engine.security.identity`), itself a violation; it now names the nearest public
    package (`public_seam`, `engine.security`), with a seeded case. **Correction of ADR-085 §2:**
    its "ADMIN02 either exports the interface names from the package" means the public
    `engine.security` package (lazily, Django-free), never `engine.security.identity`; the
    140_ADMIN02 routing note is already worded so. `engine.security.identity.store.snapshot` is
    dropped from the store's `__all__` (a test-only reader; tests import it by name). The seeded
    seal-leak control no longer leaves `engine.seeded_seal_leak` bound on `engine`.

## Consequences

- A base-vs-head differential over 8 seeds (52,814 traced outcomes: evaluations, bindings, gate
  failures, registry refusals, entitlement excess, history, and the validator over the World
  records and their mutants incl. lone surrogates) shows 0 differences; with one validator rule
  patched off it shows 120 (`docs/build/reports/CODEORG08-proof/differential.json`).
- 3132 → 3161 collected tests, none lost (`test-id-map.json`: 165 renamed, 29 added).
- 16 scratch-copy controls, each failing when its check or guarded property is removed, intact
  passing (`controls.json`).
- The wheel ships `engine/use_policy/record_schemas.json` and the probe reads 4 documents from the
  installed package outside the checkout; the other results equal CODEORG07's.
- Consumers of `SCHEMAS`, `ACTS`, … keep their names; code that took `catalog`, `rules`,
  `schemas`, `evaluate` or `VersionRef` uses the new names.

## Alternatives considered

- **`Evaluation` in `evaluation.py`, seal in `gate.py`.** Needs a two-way import (§2). Rejected.
- **Seal in `evaluation.py`, gate on top.** Contradicts the module map (gate owns the seal) and
  leaves the seal beside the algorithm that produces sealed objects. Rejected.
- **Functions (`acts()`, `schema_documents()`) instead of PEP 562 names.** Clear, but renames ten
  public names every consumer and test reads. Rejected in favour of keeping the names.
- **Keep the `/`-split walker with a justification.** It cannot resolve an escaped member and is a
  second pointer grammar. Rejected.
- **Rename the function `gate`.** It is the documented entry point. Rejected.

## Revisit trigger

REPAIR01A consolidates the two validators (F-030); OPS01/OPS03 mount the evaluator or persist the
registry (the value types and seal stay single objects); a schema-derived name is needed at import
time by a new module; or a reference with a malformed fragment is added to the extraction.
