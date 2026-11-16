## FUND01.1 — Denied physical storage primitives

Implements `docs/tickets/105_FUND01.1__denied-physical-storage-primitives.md` (packet
`docs/build/planning/v09/packets/FUND01.1/`). First code ticket: it also lays down the Python/uv
toolchain, the isolated PostgreSQL 18 test harness and hosted CI that later tickets reuse
(operator decisions B3/B4).

**Requirement ids:** none owned. The ticket is "Contributor only; no additional sole requirement
ownership" and `requirements-owner.json` has no nodes.

### Summary
- The exact denied J1 base (original `docs/research/J1_artifacts/P01_schema.sql` lines 1-1213,
  SHA-256 `88bc676d…1edf`) is packaged byte-for-byte and verified on every load. It is not an
  installation: it grants nothing, carries no completeness marker and is never operational on its own.
- FUND01.2 gets a consumer interface: `BASE` identity, `load_base()` (verified bytes plus ordered
  statements), `assembly_binding()` / `verify_assembly_binding()` (changed bytes invalidate
  recorded evidence), `declared_objects` / `catalog_objects` / `catalog_interface` (object and
  type/constraint inventories), and `LATER_GUARDS` with a fail-closed `refuse_incomplete_installation`.
- Foundation: `pyproject.toml` + `uv.lock` (Python 3.13.18; psycopg 3.3.8 = spec candidate pin;
  pytest/ruff/mypy pinned), `Makefile`, shared PG18 harness `tests/conftest.py`, CI
  `.github/workflows/ci.yml`, a short "Engineering commands" section in `AGENTS.md`.

### What changed
- `engine/foundation/fund01_1/`: `sql/j1_base_lines_0001_1213.sql` (byte copy), `artifact.py`,
  `sqlsplit.py`, `inventory.py`, `apply.py` (isolated fixture entrypoint only), `__init__.py`.
- `tests/conftest.py` (harness), `tests/test_harness_config.py`,
  `tests/engine/foundation/fund01_1/` (offline + PostgreSQL tests).
- `pyproject.toml`, `uv.lock`, `.python-version`, `Makefile`, `.gitignore`, `.github/workflows/ci.yml`,
  `AGENTS.md` (appended section).
- Build memory: ADR-001, ADR-002, `docs/adr/README.md` (regenerated), DEFERRALS D-FUND01.1-1/-2,
  `docs/build/runs/FUND01.1.md`, this file.

### Design decisions
See ADR-001 (toolchain, harness, CI; Docker absent ⇒ PG tests fail loudly, never skip) and ADR-002
(base artifact and consumer interface; no installer, manifest, grant or marker in FUND01.1).

### Verification
- `make lint`: ruff check, ruff format --check, mypy strict on `engine/` — clean.
- `make test`: 96 passed against PostgreSQL 18.6 in a throwaway `postgis/postgis:18-3.6`
  container (pinned index digest); the same suite also passed via `ENARGEIA_TEST_PG_DSN` (the CI
  path), with every throwaway database and role dropped afterwards. Without Docker the PG tests
  fail loudly (exit 1), never skip.
- Fresh-context independent review (separate subagent, Claude Opus 5.5, high effort): one major
  finding (the harness could revert to the superuser on rollback, bypassing RLS) and five minors,
  all fixed or recorded; details in `docs/build/runs/FUND01.1.md`.
- Live stage is offline-only; no deployed runtime was used or is authorized.

| AC | required layer | achieved | status | evidence |
|---|---|---|---|---|
| AC1 exact base, whole statements, structural tests | engineered + fixture-verified | engineered + fixture-verified | MET | `test_artifact.py` (range, boundary, tamper), `test_sqlsplit.py`, `test_base_pg.py` (inventory, policies, ALTER effects, deferred FKs), `test_base_behavior_pg.py` (36 cases, all 8 base trigger functions) |
| AC2 no install-complete / grants / readiness; fail closed | engineered + fixture-verified | engineered + fixture-verified | MET | effective-ACL and privilege tests, no descriptions/markers, `refuse_incomplete_installation`, apply refusals, atomic failure |
| AC3 consumable by identity/hash/order + type/constraint interface | engineered + fixture-verified | engineered + fixture-verified | MET | binding tests incl. changed packaged bytes, `catalog_interface` snapshot tests |
| AC-DISABLED | fixture-verified | fixture-verified | MET | `test_only_library_entrypoints_are_published` |
| AC-LAYERS | actual layers at their gates | engineered + fixture-verified | MET-ENGINEERED (D-FUND01.1-1) | runtime and independent verification withheld under HUMAN-H101 |
| Universal | — | locally-green; hosted CI below | MET (CI recorded at closeout) | D-rows, ADR-001/002, ledger and index advanced in the closeout commit |

**Deferrals:** opened D-FUND01.1-1 (kind P, HUMAN-H101: actual runtime/composed evidence and
independent verification), D-FUND01.1-2 (kind H, FUND01.2 consumes the base and closes the
declared later guards). Closed: none.
**Deviations from the spec:** none. The canonical SQL is unchanged byte for byte.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
