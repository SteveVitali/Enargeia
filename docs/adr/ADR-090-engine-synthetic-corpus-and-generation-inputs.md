# ADR-090 — `engine.synthetic.corpus`: the fixture corpus and the generation inputs

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG10B (115n), B45
- **Requirement ids:** B45; CODEORG10B AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115n_CODEORG10B__engine-synthetic-corpus-and-generation-inputs.md
  (incl. its dated coordinator notes of 2026-11-26T06:27:26Z, 2026-11-27T02:37:57Z and
  2026-11-27T04:27:18Z); ADR-069 §2, §4, §7, §8; ADR-070 §1, §6; ADR-071 §1, §3; ADR-072 §5;
  ADR-088 §5, §8, §11; ADR-089; ADR-031–ADR-034 (their decisions are kept; names change as
  listed here)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The fixture corpus factory and its A3 generation inputs were the last package under
`engine/data` (`engine/data/data00f1`), named after the ticket that created them. ADR-069 places
them in `engine.synthetic.corpus`; ADR-070 §1 and ADR-071 §1 name the five generation-input names
the planned DATA03B adapter may import from there. The CODEORG01 findings landed here are
FOUNDATION-SRC-21, APP-01, APP-02, APP-03, APP-05, APP-09, APP-10, APP-11, APP-20, APP-23, APP-25
(docstring only), APP-27 and APP-TESTS-04/06. Two coordinator notes add: rename the corpus
reason text that still names `f0_registry` as a recorded output change, adopt
`engine.checkout.repository_root()`, rename `f0_validated` where this ticket owns it, switch the
ownership guard to the shared import scan with seeded controls for every form, and fix the stale
SEM00F docstring of the resolver.

## Decision

1. **Layout.** `engine/synthetic/corpus/`: `specs` (← `data00f1/corpus`), `factory`,
   `references` (← `resolution`), `sources` and `generation_inputs` (← `a3`). `engine/data/`
   (with its stale `__init__.py`, APP-27) is deleted; no alias is left (ADR-069 §7). The package
   root declares `__all__` and no longer lists its own modules (FOUNDATION-SRC-21): `a3`,
   `corpus`, `factory`, `resolution` and `sources` were exported as package names; tests reach the
   modules as submodules.
2. **Names** (APP-01, APP-09). `prepare_a3_inputs` → `prepare_generation_inputs`;
   `A3GenerationInputs` → `GenerationInputs`; `A3PreparationError` → `GenerationInputsError`;
   `A3HistoricalUnavailable` → `HistoricalScopeUnavailable`; `resolve_historical_scope_vector`
   keeps its name. These are exactly the five names of ADR-071 §1, defined at
   `engine.synthetic.corpus`. Distinct names per concept: `inventory_problems` →
   `corpus_inventory_problems`, the corpus `Problem` → `CorpusProblem`, the two `QUALIFICATION`
   constants → `CORPUS_QUALIFICATION` / `GENERATION_INPUTS_QUALIFICATION`, `FixtureSourceError` →
   `CorpusSourceError` (the review journey keeps its own), `PointerError` → `CorpusPointerError`,
   `LoadedDocument` → `LoadedSource` (`engine.schemas` keeps its own), `SchemaAssignment` →
   `CorpusSchemaAssignment`. `build_corpus`, `FixtureCorpus`, `CorpusRecord`, `CorpusSpec`,
   `CORPUS`, `EXPECTED_UNRESOLVED`, `FixtureFactoryRefusal`, `IdentityRule`,
   `ReferenceResolver`, `Resolution`, `ResolutionStatus`, `REGISTRY_ORDER` and
   `SOURCE_DOCUMENTS` keep their names.
3. **One deliberate output change.** The reason the two `EffectAllocationManifest` records
   (D201 correction_registry/2 and /18) carry in `CorpusSpec.note` said "is not registered in
   f0_registry (DATA00F0 selected no such schema)". It now says "is not registered in
   schema_registry (engine.schemas selects no such schema)"; the rest of the text, including
   `(D-DATA00F1-2)`, is unchanged. No earlier test pinned the text; the new
   `test_an_unregistered_declared_schema_is_recorded_with_its_current_owner` pins both texts
   explicitly (its control: reverting the text fails it). The base-vs-head differential shows
   these two notes as the only differences in 8,813 compared values.
4. **Other output texts kept.** Problem and oracle texts that name a plan item are outputs and
   stay byte-equal: the pinned-unresolved reasons (`SEM00F refuses a form …`, `registered FUND02
   subject`), `GENERATION_INPUTS_QUALIFICATION` (`DATA03B validates; A4 executes TX-P`), the
   preparation detail `not a sealed f0-validated build`, and the `semantic_owner_provenance` /
   `consumers_provenance` values. Comments and docstrings of the moved modules drop ticket IDs
   (ADR-089 §8).
5. **Provenance as data** (APP-20). `CorpusSpec.semantic_owner` / `consumers` →
   `semantic_owner_provenance` / `consumers_provenance`: the values are the planning companion's
   owner and consumer plan items, compared with the decoded companion by the tests.
   `FixtureCorpus.f0_validated` → `schema_validated` (built with exactly `schema_validator()`).
6. **Pins and URIs owned once** (APP-10). The realm check uses `engine.synthetic.REALM`; the C202
   document is `engine.schemas.C202`; the D201/D202 contract URIs of the schema assignments are
   `engine.schemas.D201.uri` / `D202.uri` (the local `D201_URI`/`D202_URI` are gone, values
   equal). The four source pins stay in `sources` and the A3 binding pin in `generation_inputs`,
   their one owner each. `require_fixture` stays a corpus function: it equals the contract-case
   check except that it raises `FixtureFactoryRefusal`, and sharing it would change a refusal
   class (out of scope for both).
7. **Checkout** (APP-05). `sources.read_bytes`, `committed_documents` and `factory.load_sources`
   take `root: Path | None = None` and read under `engine.checkout.repository_root()` when no root
   is given (`parents[3]` is gone). A missing checkout raises `CheckoutNotFoundError` (a
   `FileNotFoundError`) inside the existing `except OSError`, so it is a `CorpusSourceError`
   `source-path` refusal, as an unreadable file was. An unreadable A3 binding therefore raises
   `CorpusSourceError('source-path')` from `prepare_generation_inputs`, as at the base
   (`load_binding` never wrapped read errors), and so does an unreadable C202 document in its
   resolver. `CorpusSourceError` is not one of the five exception names, so the DATA03B adapter
   cannot catch it by name; that is pre-existing behaviour, kept here and routed to DATA03B
   (whose adapter boundary decides whether to wrap it). Support mode stays checkout-only (wheel
   probe).
   The patch seam is `corpus.sources.repository_root`.
8. **One inventory comparison** (APP-11, ADR-072 §5). `corpus_inventory_problems` takes missing,
   unexpected and first-order-difference from `engine.schemas.inventory_diff`. The meanings are
   the same: missing in pinned order, unexpected in caller order (repeats kept), an order index
   only when both sides hold the same keys once each. Messages and their order are unchanged
   (differential: exact, drop, extra, repeat, swap, body, wrong types).
9. **Types** (APP-23). The per-record checks take `report: Report`, `Report = Callable[[str,
   str], None]`.
10. **Anti-forgery scaffolding unchanged** (APP-25). `_SEALED`, `_seal_content`, `_same`,
    `_exact_records` and the derived `passed` move unchanged; the `factory` docstring now opens
    with the invariant (only the very corpus the build sealed from the module-pinned sources with
    exactly `schema_validator()` passes; no caller value vouches for itself), ADR ids last.
11. **The ownership guard** (coordinator note of 2026-11-27T04:27:18Z, APP-TESTS-06).
    `tests/engine/synthetic/corpus/test_ownership.py` scans every module of the package, walked
    recursively, with `tests.support.imports.reaching`, resolving relative forms against each
    module's own dotted name. `FORBIDDEN_IMPORTS` is `review_journey.__name__`, every internal
    module of `engine.schemas` (derived with `pkgutil` from the package object; the root stays the
    allowed interface), `jsonschema` and `referencing`. Seeded controls cover the absolute,
    via-root, aliased, relative (module and package), `import_module` (also aliased and relative),
    `__import__` `fromlist` and constant-name forms for both target kinds, and a nested
    subpackage of a copy of the package. Review fix: the shared scan
    (`tests/support/imports.py`) now resolves a relative `import_module` whose package argument
    is the importing module's `__package__` or `__name__` (seeded
    `relative-import-module-dunder-package` cases; control `imports-dunder-package-unresolved`). A vacuous-target test asserts every target is
    importable.
12. **Dependency rules.** `engine.data` and `engine.data.data00f1` leave the layer table, and the
    `engine/data/data00f1` row leaves `KNOWN_TICKET_NAMES`; the two seeded controls that used the
    old path now seed `engine.synthetic.corpus.factory` and an importer inside
    `engine/synthetic/corpus/`. `SYNTHETIC_IMPORT_EXCEPTIONS` stays empty (DATA03B adds the one
    row). No known-departure entry remains for this ticket's edges. Review fix: a new test
    asserts each of the five allowed names is a public name of the real corpus package, so a
    rename there cannot leave the table naming nothing.
13. **Tests** move to `tests/engine/synthetic/corpus/` with their file and function names
    (CODEORG11B regroups them); two ownership controls are renamed to say what they report
    (`test-id-map.json`: 3250 → 3271 collected, 139 renamed, 21 added, none lost). No corpus test
    builds child-process code, so there was no module-path string to rebuild from `__name__`.
    `tests/engine/synthetic/test_checkout.py` gains the corpus and generation-input cases.
14. **Not renamed here.** `CaseOutcome`/`CaseReport.f0_validated` belong to the contract cases
    (CODEORG10A's package, out of this ticket's scope); routed to the coordinator (CODEORG11B,
    which regroups the contract-case tests that assert the field, is the natural owner). The probe
    labels in `docs/engineering/review/probe_support.py` that name `data00j0.j0_registry` /
    `data00f0.f0_validator` are the keys of the reviewed `baseline-support.json`, compared label
    by label, so they are kept; two corpus probes were added under current names.

## Consequences

- `engine/` has no ticket-named package left except the workbench (CODEORG12A). The DATA03B
  adapter finds its five names at `engine.synthetic.corpus`; the exception table stays empty and
  fail-closed until then.
- Every corpus result, refusal, oracle and seal is unchanged apart from the two reason texts
  (differential in `docs/build/reports/CODEORG10B-proof/`).
- Historical records (ADRs 031–034, DEFERRALS rows, run ledgers) keep the old names; the
  DEFERRALS locator note and module-map.json translate them.

## Alternatives considered

- **Keep `a3.py` as the module name.** A3 is a design-contract ID and allowed in constants, but
  the module owns the generation inputs; the module map names `generation_inputs`. Rejected.
- **Rename every output text that names a plan item.** That changes oracle and refusal texts the
  tests and later owners compare; only the one text the coordinator routed is changed. Rejected.
- **Share `require_fixture` from the realm root.** It would change the corpus refusal class or
  the contract cases' module; both are behaviour or scope changes. Rejected for now.
- **Keep the corpus's own inventory diff.** A third copy of the one comparison (APP-11). Rejected:
  the meanings are equal, so `inventory_diff` is used.

## Revisit trigger

DATA03B records its adapter (the exception row); a later owner renames the contract cases'
`f0_validated` or the plan-item output texts; the review baseline is re-recorded (then the probe
labels can take current names); or `require_fixture` gains a third copy.
