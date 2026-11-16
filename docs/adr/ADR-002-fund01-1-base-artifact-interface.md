# ADR-002: FUND01.1 denied base artifact and its consumer interface

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND01.1
- **Requirement ids:** none (contributor only)
- **Spec:** ticket 105 deliverables 1-2, AC1-AC3, AC-DISABLED; packet FUND01.1 landing boundary

## Context
The base is original J1 SQL lines 1-1213 (SHA-256 `88bc676d…1edf`), cut from
`docs/research/J1_artifacts/P01_schema.sql` (SHA-256 `45f3d52f…793f`). It must stay byte-exact,
never present itself as an installation or grant anything, and be consumable by FUND01.2, which
alone assembles lines 1-1853 and owns the complete installation, rollback and completeness evidence.

## Decision
- Package an exact copy at `engine/foundation/fund01_1/sql/j1_base_lines_0001_1213.sql` so the
  engine does not depend on a documentation path at runtime. Tests prove it equals both the
  original's lines 1-1213 and the reviewed packet copy.
- `BASE` (frozen `BaseIdentity`) pins sha256, byte length, line count, statement count (251),
  source path/SHA/line range and PostgreSQL major 18, plus the denied posture
  (`install_complete=False`, `runtime_grants=()`, `completion_owner="FUND01.2"`).
- `load_base()` re-verifies the bytes and splits them into ordered `Statement`s with a small
  quote/comment/dollar-aware splitter; the tests prove the base ends on a whole statement boundary
  of the original (split(original) == split(base) + split(tail)).
- `assembly_binding()` is the record FUND01.2 stores in its assembly evidence;
  `verify_assembly_binding()` re-verifies the bytes and rejects a binding recorded for other bytes,
  range or statement count. Changing the base therefore invalidates prior evidence.
- `apply_base_fragment(conn)` is an isolated test/fixture entrypoint, not an installer: it refuses
  autocommit, unusable transactions and non-18 servers, executes each statement in order inside the
  caller's transaction and never commits, grants or marks anything.
- `LATER_GUARDS` declares 13 decisive tail objects (typed catalog, document authority trigger and
  RLS policy, typed document references, publication/principal guards, reconciliation tables,
  final refund/dispatch functions, paid-subscription view). `refuse_incomplete_installation(conn)`
  fails closed while any is missing; passing it is never completeness evidence.
- `declared_objects` / `catalog_objects` compare the inventory the SQL declares with what
  `pg_catalog` holds, so any extra marker, grant target or tail object is detected.
- `catalog_interface(conn)` snapshots the type/constraint interface (column types, NOT NULL,
  defaults, every constraint definition incl. deferrability, domain base types) so FUND01.2 can
  diff the base against its integrated result.

## Consequences
- FUND01.2 imports `load_base`, `assembly_binding`, `split_statements`, `declared_objects`,
  `catalog_objects`, `catalog_interface` and `LATER_GUARDS`; after its integrated install `missing_later_guards` must be
  empty. It owns the installation manifest, rollback and completeness evidence; FUND01.1 has none.
- Three byte-identical copies of lines 1-1213 exist (original, packet, package); tests keep them equal.
- The splitter does not handle `E'...'` backslash strings or psql meta-commands; the J1 SQL has
  neither, and PostgreSQL executes every split statement individually, so a wrong split fails.

## Alternatives considered
- Read the base straight from `docs/research/...` at runtime: couples the engine to a docs path.
- Execute the base as one multi-statement query: loses per-statement error location and the
  cross-check of statement boundaries.
- Use pglast for splitting: a compiled parser dependency for a check PostgreSQL already performs.
- A placeholder `install()` that always raises: would pre-empt FUND01.2's installer design.

## Revisit trigger
FUND01.2 needs a different binding shape, the canonical J1 SQL is amended (new identity, new ADR),
or a later artifact uses SQL constructs the splitter does not support.
