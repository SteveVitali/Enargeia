# ADR-088 — `engine.schemas`: one selection table, one registry, one validator, and the checkout locator

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG09 (115m), B45
- **Requirement ids:** B45; CODEORG09 AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115m_CODEORG09__engine-schemas-package.md (incl. the 2026-11-26 coordinator
  routing note); ADR-069 §1–§4, §7, §8; ADR-070 §6; ADR-072 §5; ADR-017, ADR-019, ADR-021,
  ADR-026–ADR-030 (their decisions are kept; names change as listed here)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The schema registry was split by ticket: `engine.data.data00j0` registered 114 selections under
the registrar `DATA00J0` (`j0_registry()`), and `engine.data.data00f0` extended that registry with
66 more under `DATA00F0` (`f0_registry()`) and owned the validator (`f0_validator()`). A reader had
to know which ticket owned a selection (APP-04). Three copies of the locked singleton and its test
reset hook existed (APP-11), the keyword vocabulary was written twice (APP-12), two modules were
named `QUALIFICATION` and two `inventory_problems` (APP-09), the documents were found with
`Path(__file__).parents[3]` (APP-05) and the D201 contracts digest was written in three modules
(FOUNDATION-SRC-15). The contract moves all of it into `engine/schemas` without changing a
registry entry, a validation result, an issue location, a refusal or a singleton's identity.

## Decision

1. **Package.** `engine/schemas/`: `documents` (the five pinned documents and `SCHEMA_DOCUMENTS`,
   C201, C202, D201, F2, D202), `selections`, `registry`, `shape`, `validator` and `singleton`.
   The package root declares `__all__` and is the one import path for every public name; it does
   not re-export its modules.
2. **One ordered table with provenance as data.** `SELECTIONS` lists the 180 registered
   selections as `SelectionRow(document, selector, provenance)`: the DATA00J0 companion's 114 rows
   (`provenance="DATA00J0"`), then the DATA00F0 companion's 66 own rows in its order
   (`"DATA00F0"`). `SELECTION_INVENTORY` is the DATA00F0 companion's 176 rows (formerly
   `F0_INVENTORY`), from which the 66 are taken, so they are written once. `SelectionProvenance`
   is the `Literal` of the two values (ADR-069 §4: ticket ids as data only in a provenance field).
3. **`registrar` is renamed `provenance`.** `SchemaEntry.registrar` → `provenance`,
   `SchemaRegistry.registrars` → `provenances`, `entries(registrar=)` → `entries(provenance=)`,
   and the first parameter of `register`/`extend`. The refusal of a repeated provenance keeps its
   code `registrar` and its message (`registrar 'X' is empty or has already registered`), and
   `composition_problems` keeps its message texts: refusal codes and messages are behaviour.
4. **One registry accessor.** `schema_registry()` builds the complete set once: `register` of the
   first provenance's rows, then `extend` by the next, which is exactly the sequence
   `f0_registry()` ran (`j0_registry()` then `extend`). Entries, documents, the `$ref` closure and
   every refusal are unchanged; there is no separate DATA00J0 singleton any more. A registry of the
   DATA00J0 slice alone is an ordinary `register` result; tests take one from
   `tests/support/schemas.py` (`closure_registry()`, with the slices `CLOSURE_SELECTIONS`,
   `SHARED_FIXTURE_SELECTIONS`, `INVENTORY_CLOSURE_SELECTIONS` and `CLOSURE_DOCUMENTS` derived
   from the table). `composition_problems` now requires the DATA00J0 entries to be the very
   entries of `schema_registry()` (formerly: of `j0_registry()`), so a separately built equal
   registry is still reported.
5. **Oracles.** `selection_problems(registry, expected, *, provenance)` (the provenance is now
   required) and `selection_inventory_problems` (formerly `inventory_problems`, APP-09) keep their
   messages and their order. Both use `inventory_diff`, the one ordered-inventory comparison
   (missing in reference order, unexpected in candidate order, first order difference); CODEORG10B's
   corpus inventory uses it too (ADR-072 §5).
6. **One validator.** `schema_validator()` (formerly `f0_validator()`); `schema_validator().registry
   is schema_registry()`. Results are unchanged, including `ValidationResult.qualification` (the
   former DATA00F0 text, now `VALIDATION_QUALIFICATION`; the registry's is
   `REGISTRATION_QUALIFICATION`). The `$ref` memo's `ContextVar` is named
   `schema_validation_ref_memo`. The jsonschema/referencing private API is confined to one marked
   section (APP-24, ADR-028). The validator's subschema walk uses `shape`'s public vocabulary
   (`SUBSCHEMA_KEYWORDS`, `SUBSCHEMA_MAP_KEYWORDS`, `SUBSCHEMA_LIST_KEYWORDS`), as does the
   registry's schema-position rule (APP-12). `instance_problems` joins the public API because the
   case harness uses it from outside the package.
7. **One locked-singleton helper.** `singleton.BuiltOnce` builds its value exactly once, also on
   concurrent first access (the double-checked lock the three copies had; ADR-026). Its one test
   seam, `reset_for_tests(restore=None)`, forgets the value or puts back an earlier object;
   tests reach it as `registry._REGISTRY` and `validator._VALIDATOR`. The build looks up
   `register` and `SchemaValidator` at call time, so the existing patch targets still intercept.
8. **Checkout locator.** `engine.checkout.repository_root()` returns the directory holding the
   `engine` package when its `pyproject.toml` declares `[project] name = "enargeia-engine"`, and
   raises `CheckoutNotFoundError` (a `FileNotFoundError`) otherwise. It does not search further up:
   a package installed inside a checkout's `.venv` is not that checkout's code. `read_document`
   resolves it lazily, so outside a checkout the registry is still refused as `source` /
   `source-path`, as before (support mode unchanged: checkout-only; the wheel probe shows it).
9. **One D201 contracts pin.** `engine.schemas.documents.D201` and the storage catalog
   registration take `engine.codec.D201_CONTRACTS_PATH`/`D201_CONTRACTS_SHA256` (ADR-070 §6).
   The storage package stops re-exporting both (one import path per symbol, FOUNDATION-SRC-21);
   `tests/architecture/test_library_entry_points.py` drops them from its storage list. The copy
   inside the pinned storage SQL text stays.
10. **The case harness stays in `engine/data/data00f0`** until CODEORG10A: its root re-exports
    only the harness. Its known edges and the layer entry `engine.data.data00f0 → schemas` stay
    (CODEORG10A removes them); `engine.data.data00j0` leaves the layer and ticket-name tables.
11. **The DATA00F1 ownership guard is narrowed** (coordinator routing note):
    `FORBIDDEN_IMPORTS` forbids `f"{schemas.__name__}."`, every internal module of the schemas
    package (also `from engine.schemas import <module>`), and allows the package root. Seeded
    controls show a submodule import fails and the root passes.
12. **Tests.** `tests/engine/data/data00j0/` moved to `tests/engine/schemas/`; the DATA00F0
    `test_validator.py` moved there; its `test_registry.py` and `test_companion.py` were appended
    to the files of the same name. Fixtures: `registry` is `schema_registry()`, `validator` is
    `schema_validator()`, `closure_only_registry` is the DATA00J0 slice alone (the former DATA00J0
    tests run on it, so each assertion keeps its meaning), `shared_fixtures_companion` is the
    DATA00F0 companion decoded by its own decoder (both decoders stay independent). Assertions
    changed with their intent kept:
    - the DATA00J0 entries of the one registry equal a registry of that slice alone, entry by entry
      and body by body (formerly: are the same objects as `j0_registry()`'s);
    - the single-construction test of the former J0 registry counts the DATA00J0 entries of the
      one registry (114, as before) and patches `register`; the DATA00F0 one patches `register`
      instead of `j0_registry`; both reset tests use the seam and restore the session objects;
    - `selection_problems` calls pass `provenance="DATA00J0"`; the DATA00F0 consumer test checks
      `VALIDATION_QUALIFICATION`; the D201 source test checks the codec's one constant;
    - parametrizations over a package's `__all__` and the former-owner path of the codec guard
      follow the new names (`test-id-map.json` in `docs/build/reports/CODEORG09-proof/`).

13. **Review fixes (fresh independent review, before push).** `selection_inventory_problems`
    reports a caller `inventory=` that repeats a row (`pinned inventory repeats a selection`);
    the former code raised `ValueError` from a strict `zip` instead, so no committed caller's
    result changes. `inventory_diff` gives no order index when either side repeats a key. A test
    runs the lookup, pinning, resolution, fresh-copy and exact-number properties over all 180
    entries of the one registry, and the DATA00J0 companion oracle runs on it too, so the former
    DATA00J0 properties are proven on the production registry, not only on the slice registry.
    Tests import public names from the package root; the no-parent-walk guard also refuses
    `.parent.parent`.

## Consequences

- A reader finds every schema concern under `engine/schemas`, and the provenance of a selection
  in the table, not in the package layout.
- Consumers that need a registry of one provenance build it with `register`; nothing else
  changes for `engine.data.data00f1`, `engine.data.data00f0` or the workbench, which import from
  `engine.schemas`.
- CODEORG10A/10B/12A adopt `engine.checkout`; CODEORG10B reuses `inventory_diff`; CODEORG11A
  regroups the round-named schema tests and the conftest helpers (D-CODEORG02-1).

## Alternatives considered

- **A `StrEnum` for provenance.** Equal to the strings, but its `repr` differs inside entries and
  messages; a `Literal` over plain strings changes nothing a result carries.
- **Keep a DATA00J0 singleton next to the complete one.** Two accessors is what APP-04 removes.
- **A locator that walks up to the first marker.** It would hand an installed wheel inside a
  checkout's `.venv` that checkout's files; the package directory's own marker is the exact test.
- **Keep the storage re-export of the D201 names.** Two import paths for one constant.

## Revisit trigger

A third provenance (a new selection source), a durable schema registry (D-REPAIR01B-1), or a
jsonschema/referencing upgrade (the private-API section and the memo differential).
