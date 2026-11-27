# Engineering conventions

These rules apply to every change in `engine/`, `frontend/`, `tests/` and `tools/`. Rules marked
**[checked]** are enforced today by the command named. Rules marked **[planned check: …]** name the
automated check that will enforce them; until that check exists in the tree, the reviewer checks
the rule by hand. The remaining rules need reviewer judgment, and the reason is given.
Where the layout itself is concerned, see [architecture.md](architecture.md); decisions are in
[ADR-069](../adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md).

Existing gates stay as they are: Ruff (`E F W I B UP SIM RUF`, line length 100, `ruff format`),
mypy strict on `engine/`, `tools/` and `tests/support/`, TypeScript `tsc --noEmit`, ESLint and
`prettier --check`, the review checker (`check_review.py inventory`, `map` and `live`, its self-test), the
architecture tests in `tests/architecture/`, `make lint`, `make test` (PostgreSQL tests fail rather
than skip without Docker, and a test reaching the server without the `pg` marker fails
collection). Passing them is necessary, not sufficient.

## Naming

1. **Name by responsibility.** Packages, modules and public symbols say what they own
   (`engine/security/identity`, `schema_validator`, `apply_row_security`). Ticket IDs (`FUND03`,
   `DATA00F0`, `OPS01`, review rounds) never appear in paths, module names, public symbols, test file
   names or user-visible copy. **[checked: the name scan in
   `tests/architecture/test_dependency_rules.py`, for production paths and module names]**
2. **Design-contract IDs are allowed where they name the external contract**: in constants, data,
   docstrings and type names whose wire identity is that contract (`C202ArtifactRef`,
   `D201_CONTRACTS_SCHEMA_ID`). Never as a package name. Gloss the ID in words the first time a
   module uses it.
3. **Ticket and ADR IDs belong in provenance**: commit messages, ADRs, run ledgers, and trailing
   references in docstrings or comments (`See ADR-028.`). As data, only in a field that says it is
   provenance.
4. **One meaning per name.** Do not reuse a module or class name for a different concept in another
   package (`catalog.py` ×3 and `VersionRef` ×2 were the counter-examples). In package and module
   names, "schema" means JSON Schema only; SQL installers are named after what they install
   (`engine.database.core_contract`, `engine.database.storage`), and PostgreSQL namespaces are
   "database schemas" in prose (ADR-070). Judgment: the reviewer checks new names against `rg`.
5. Python: `snake_case` modules and functions, `PascalCase` classes, `UPPER_CASE` constants; a verb
   for functions (`load_journey`), a noun for modules (`evaluation.py`, not `evaluate.py`). Do not
   shadow the standard library (`tokens.py`, not `secrets.py`). TypeScript: `camelCase` functions,
   `PascalCase` types and components, kebab-case file names that match the main export.

## Modules and packages

6. **Cohesion over size.** A module owns one responsibility a reader can state in a sentence. Split
   when it mixes responsibilities (storage rows, domain rules and wire shaping in one class), not
   when it reaches a line count. There is no lines-per-file quota.
7. **Shallow, named structure.** A package exists because it owns a responsibility, not to mirror a
   process step. No `utils`/`common`/`helpers` dumping grounds: a shared helper lives with the
   owner whose concept it is (`engine.codec.json_pointer`), and is created only when a second real
   consumer exists.
8. **Generic code is not hidden in a feature package.** SQL splitting, catalog inventory and the
   migration runner live in `engine/database/`, not inside the first schema that needed them.

## Dependencies and public APIs

9. **Follow the dependency rules** in architecture.md. **[checked]** for the planned layout by
   `python docs/engineering/review/check_review.py map`; **[checked:
   `tests/architecture/test_dependency_rules.py`]** on the live tree. A new edge between packages,
   or a new row in the named import-exception table, is an ADR-level decision; update the layer
   table and the guide in the same change.
10. **One public import path per symbol.** A package's `__init__.py` declares its public API in
    `__all__`; code outside the package imports from the package, never from its internal modules.
    Inside a package, import siblings directly. A package whose root must stay framework-free
    names its framework-loading modules public by their own path (`engine.security.middleware`,
    `engine.security.passwords`; ADR-094). **[checked:
    `tests/architecture/test_dependency_rules.py`]** (it treats an
    import of another package's internal module as a violation, except a listed public framework
    module imported by one of its listed workbench importers for names of its own `__all__`
    (ADR-095), and checks each listed module loads Django and is never imported by its root).
11. **Package imports must be cheap.** An `__init__.py` must not pull in a framework a consumer may
    not need. Django is loaded only by `engine.security.passwords`, `engine.security.middleware`
    and `engine.workbench`; `engine/security/__init__.py` and `engine/security/identity/__init__.py`
    resolve identity names lazily and `engine.security.identity.store` imports no Django, so
    `engine.database` (including a store implementing that interface), `engine.control`,
    `engine.codec` and `engine.use_policy` never load it (ADR-070, ADR-071). **[checked: `tests/architecture/test_django_free_imports.py`, in a child
    process, including `engine.security.identity` and its store]**
12. **Framework entry points named by dotted strings** (Django settings, URLconf, middleware,
    `python -m` modules) are public. List them in architecture.md; rename them only together with
    every string that names them.
13. **No compatibility aliases by default.** A move updates every consumer in the same change. A shim
    needs a real consumer, one authoritative implementation and a written removal condition.
14. **Sole owners stay sole.** One codec, registry, validator, evaluator, identity authority and
    loader per concept. Reuse it; do not copy it. Seals, sentinels, singletons and identity-compared
    classes exist once; a move never re-executes a copy. **[checked for the codec, the JSON
    pointer and the pinned-document loader: `tests/architecture/test_codec_sole_owner.py`]**

## Errors, types, state and side effects

15. **Typed errors.** Each package has one error base and specific subclasses; raise the most
    specific one. Never use `assert` for runtime checks (it disappears under `python -O`); never
    return an error as a string. Security refusals keep their contract shapes (`SafeFailure`,
    `Decision`, `ServiceAuthError`; ADR-008): new code reuses one of them rather than adding a shape.
16. **Types say what they mean.** Full annotations in `engine/` (mypy strict). Use one alias per
    concept (`Connection = psycopg.Connection[Any]` once, in the database package), dataclasses
    instead of positional tuples, `HttpRequest` instead of `Any`.
17. **Immutable module state.** Module-level tables are tuples, frozensets or `MappingProxyType`.
    Lazily built singletons use the one locked-singleton helper of their package and expose one
    documented reset seam for tests.
18. **No I/O at import.** Read files, packets and resources lazily, verify pinned bytes by SHA-256
    before parsing, and parse once.
19. **Resources travel with their loader.** Packaged files are read through
    `importlib.resources.files(__package__)`. Checkout-only files (under `docs/` or `frontend/dist`)
    are located only through `engine.checkout`, never with `Path(__file__).parents[N]`. Record a new
    entry point's support mode (wheel-owned or checkout-only) in architecture.md.
20. **Domain logic does not build HTTP responses.** Views and middleware translate domain results
    into HTTP; domain objects do not import Django.

## Tests and fixtures

21. **Tests mirror the code.** `tests/engine/<package>/<module-area>/` mirrors `engine/<package>/`;
    a module's tests are found next to its name. Files are named by behaviour
    (`test_session_revocation.py`), never by review round or ticket.
22. **A test states one invariant.** Its name says it; the docstring's first sentence explains it in
    words; IDs (ADR, threat, finding) come last as references. Use `pytest.param(..., id=...)` for
    cases, not loops or if/elif ladders.
23. **Support code is not collected.** Shared fakes, builders and helpers live in `tests/support/`
    (cross-area) or a `support.py` module next to the tests. **No test module imports another test
    module or a conftest**; conftest files declare fixtures only. **[checked]** for every module
    under `tests/` by `tests/architecture/test_support_imports.py`: every import statement, every
    `import_module`/`__import__` of a constant name (any alias, `name=`, relative with a package or
    a `level`, `fromlist`), every `pytest_plugins` entry (assigned, augmented or appended), and
    every conftest defining only fixtures and `pytest_*` hooks. Not checked: loading a file by
    path (`spec_from_file_location`, `runpy.run_path`) and module names computed at run time
    (ADR-097).
24. **No process-global surprises.** Django test settings are configured once (`tests/support`);
    per-test changes use `override_settings`/`monkeypatch`. Database tests connect as a NOSUPERUSER
    role, roll back, and never rely on another test's committed state.
25. **Guards must stay able to fail.** A test that bans an import or a pattern derives names from
    module objects, walks directories recursively and asserts it inspected a non-empty set. Every
    new automated check gets a removal-sensitive control: a seeded violation it must report.
26. **Private access is a declared seam.** Prefer the public API. A deliberate fault-injection test
    may patch an internal; it names the seam, lives in a clearly named module, and a refactor that
    moves the internal moves the patch target in the same commit and proves it still intercepts.
27. **Pinned oracles are named once.** Expected digests, counts and packet paths are constants with
    their source; deliberate independent copies say so. Never edit an expected value to make a test
    pass; never pin a living record (BM-TEST-01).
28. Frontend: unit tests in `frontend/tests/unit/` mirror `src/`; Playwright specs in
    `frontend/tests/browser/`; helpers in `frontend/tests/browser/support/`, named after their export.
    Discovery globs are recursive and each runner asserts it found tests. Shared unit fakes are
    support modules (`frontend/tests/unit/client-fakes.ts`), never `*.test.ts`. **[checked:
    `frontend/tests/run-unit-tests.ts` fails an empty node:test discovery and any `*.test.ts`
    under `frontend/tests/` outside `tests/unit/`; Playwright fails a run with no test (never
    `--pass-with-no-tests`); ESLint rejects an un-awaited or `void`ed node:test subtest in
    `tests/unit/` (ADR-099, ADR-100)]**

## Frontend

29. `src/` is organised by responsibility: `api/` (wire parsing, registration, client), `polling/`
    (schedule, visibility, poll), `shell/` (React components), `inspection/` (the common inspection
    components, public through `workbench-inspection.ts`). One module owns each piece of state.
30. Wire types and constants come from `wire.generated.ts` or one exported constant; tests import
    them rather than repeating literals.
31. User-visible copy describes the capability, never a ticket ("available when the current-control
    service is connected", not "until OPS01").

## Generated, pinned and third-party files

32. **Generated files are never edited by hand.** `frontend/src/wire.generated.ts` comes from
    `tools/generate_workbench_wire.py`; locks come from `uv lock`/`npm`. `make lint` checks the
    generator output. **[checked]**
33. **Pinned business bytes are never restyled.** Packaged SQL/JSON and design contracts change only
    through their owning decision with re-pinned digests and an ADR.
34. **Third-party internals** (Django CSRF private API, jsonschema private API) are used only in one
    isolated module next to the pin note (ADR-008, ADR-028), with a regression test.
35. **Committed helper scripts** (planning, review or diagnostic scripts under `docs/`) pass
    `ruff check` and `ruff format --check` explicitly before they are frozen; once a record pins
    their hashes they are history and are not edited (D-CODEORG01-1).

## Documentation

36. Keep [architecture.md](architecture.md) current: a change that moves, adds or removes a package,
    entry point or dependency edge updates it in the same commit. README links the guides.
37. Docstrings describe responsibility and invariants in domain words. Historical notes belong in
    ADRs and run ledgers, not in module docstrings.
