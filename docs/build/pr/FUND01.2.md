## FUND01.2 — Typed guards and complete integrated installation

Implements `docs/tickets/106_FUND01.2__typed-guards-and-complete-integrated-installation.md`
(packet `docs/build/planning/v09/packets/FUND01.2/`). Stacks on #3 (FUND01.1).

**Requirement ids:** none owned. The ticket is "Contributor only; no additional sole requirement
ownership" and `requirements-owner.json` has no nodes.

### Summary
- The sole integrated J1 installation: FUND01.1's base via `load_base()` (unchanged) plus the
  packaged original tail (lines 1214-1853, SHA-256 `6d8c5bc5…70fd`), verified as the full original
  `docs/research/J1_artifacts/P01_schema.sql` (SHA-256 `45f3d52f…793f`, 645 statements in pinned
  order). The canonical SQL is not changed by one byte; no SQL is added.
- `install(conn)` runs everything in one READ COMMITTED transaction under a singleton advisory
  lock and a fixed `search_path`, verifies, then commits; `dry_run(conn)` rehearses and rolls back.
  Both refuse missing/changed base or tail before any SQL, and refuse non-empty (prior, partial,
  marker), non-UTF8, non-PostgreSQL-18, superuser/BYPASSRLS, no-CREATE or default-privilege targets.
  Any failure rolls the whole installation back. Nothing is granted.
- `verify_installation` / `require_complete_installation` (read-only): declared objects, FUND01.1
  later guards, final function bodies (tail `CREATE OR REPLACE check_refund_capacity`), the 44 typed
  document guards = the J1 contract map, catalog rows, no runtime privileges (incl. column grants),
  and a pinned digest of the complete definition snapshot.
- `InstallationEvidence` stores FUND01.1's `assembly_binding()`; `verify_installation_evidence`
  rejects it once the bytes change, and rejects rehearsals.
- Coordinator-directed F-002: CI `push` now runs only for `main`, so each PR head runs once.

### What changed
- `engine/foundation/fund01_2/`: `sql/j1_tail_lines_1214_1853.sql` (byte copy), `manifest.py`,
  `definition.py`, `installer.py`, `__init__.py`.
- `tests/engine/foundation/fund01_2/` (offline + PostgreSQL), shared `j1_db` fixture and
  `database(encoding=...)` option in `tests/conftest.py`, `tests/test_harness_config.py` trigger test.
- `.github/workflows/ci.yml` (trigger only), `AGENTS.md` (two Engineering-commands bullets).
- Build memory: ADR-003, ADR-004, `docs/adr/README.md` (regenerated), DEFERRALS (D-FUND01.1-2
  annotated as verified, D-FUND01.2-1 opened), `docs/build/runs/FUND01.2.md`, this file.

### Design decisions
ADR-003 (manifest, atomic installer, verification and evidence; rollback is the transaction, no
post-commit uninstall per G5 §4; no in-database marker) and ADR-004 (CI trigger, amends ADR-001).

### Verification
- `make lint`: ruff check, ruff format --check, mypy strict on `engine/` — clean.
- `make test`: 215 passed (115 new) against PostgreSQL 18.6 in a throwaway `postgis/postgis:18-3.6`
  container (pinned index digest); also 215 passed via `ENARGEIA_TEST_PG_DSN` (the CI path), with
  every throwaway database and role dropped afterwards.
- Installation evidence: definition digest `392325cd…6b3f` reproduced across fresh databases and
  role names; FUND01.1 later guards all missing after the base, none after the tail; base→integrated
  interface diff is additive except the canonical `invoice.provider_charge_id DROP NOT NULL`.
- Fresh-context independent review (separate subagent, Claude Opus 5.5, high effort): 2 major and
  7 minor findings, all fixed and rechecked by the same reviewer; details in
  `docs/build/runs/FUND01.2.md`.
- Live stage is offline-only; no deployed runtime was used or is authorized (D-FUND01.2-1).

Hosted CI is read after push (ci-boundary.sh, this PR and ancestor #3) and recorded as the `ci:` line in the run ledger and the PHASE LOG.

| AC | required layer | achieved | status | evidence |
|---|---|---|---|---|
| AC1 assemble exact base + tail, SHA/order, install + rollback | engineered + fixture-verified | engineered + fixture-verified | MET | test_manifest, test_install_pg (catalog == declared(all 645), evidence, dry run → empty) |
| AC2 typed ref / catalog / RLS / immutable / deferred cycles / final refund + invalidation functions | engineered + fixture-verified | engineered + fixture-verified | MET | test_integrated_guards_pg (27 cases) |
| AC3 refusals, atomic whole rollback, no deployment qualification | engineered + fixture-verified | engineered + fixture-verified | MET | test_manifest, test_install_offline, test_install_pg, test_detection_pg; version refusal offline only |
| AC-DISABLED | fixture-verified | fixture-verified | MET | entrypoint surface test; no grants |
| AC-LAYERS | actual layers at their gates | engineered + fixture-verified | MET-ENGINEERED (D-FUND01.2-1) | runtime/deployment/independent verification withheld under HUMAN-H101 |
| Universal | — | see CI line | MET | ADR-003/004, D-rows, ledger and index advanced in the closeout commit |

**Deferrals:** opened D-FUND01.2-1 (kind P, HUMAN-H101). D-FUND01.1-2 verified and annotated; its
DONE flip is left to the next boundary because check-history rejects a same-day status flip.
D-FUND01.1-1 stays open.
**Deviations from the spec:** none. F-001 (default PUBLIC USAGE on J1 types) is not covered by the
canonical tail and is left to FUND03 (privilege isolation); no SQL was added.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
