## FUND02.1 — Additive platform and engine storage schema

Implements `docs/tickets/107_FUND02.1__additive-platform-and-engine-storage-schema.md`
(packet `docs/build/planning/v09/packets/FUND02.1/`). Stacks on #4 (FUND01.2).

**Requirement ids:** none owned. The ticket is "Contributor only; no additional sole requirement
ownership", and `requirements-owner.json` has no nodes.

### Summary
- **Exact install.** The two accepted successor SQL artifacts are byte-pinned packaged copies:
  - platform overlay: `platform_contract`, SHA-256 `6ab3d5b1…c4f1`, 313 statements;
  - D201: `engine_p2`, `ea84e76e…c480`, 109 statements.

  `install(conn)` runs them whole, in original order, once, after FUND01.2's complete J1
  installation, in one READ COMMITTED transaction under FUND01.2's singleton migration lock. It then
  adds the `D201.SourceRecordHandleV2` `schema_catalog` row that the D201 SQL assigns to its
  installer, and commits only after verification passes. `dry_run(conn)` rehearses, rolls back, and
  proves that exactly J1 remains. Nothing is granted.
- **Prerequisites and refusals.** PostGIS 3.6 in `public` is an administrator prerequisite; the
  installer never creates it. The installer refuses a target that has any of these:
  - J1 not exact;
  - a role that is SUPERUSER or BYPASSRLS, does not own J1, or has members;
  - default ACLs;
  - PostGIS missing, outside `public`, unusable or of another minor;
  - another extension;
  - any object outside J1 that no extension owns (prior, partial or marker installs included).
- **Verification** (`require_complete_installation`) proves two things:
  - **J1 is unchanged** apart from the exact declared D201 delta. Reverting the five delta keys
    reproduces FUND01.2's pinned definition digest.
  - **The storage schemas** have exactly the declared objects, the final function bodies, all bodies
    compiling (but one, see below), the pinned definition digest `56d6d7bc…c260`, no runtime
    privilege, one NOSUPERUSER NOBYPASSRLS owner without members, no disabled trigger, no
    undeclared rule/collation/storage/reloptions/replica identity/statistics, and a supported
    PostGIS.
- **One canonical defect, surfaced (D-FUND02.1-2, operator decision).** In
  `platform_contract.check_page_tokens()`, overlay statement 59 puts an unparenthesized `CASE` inside
  a PL/pgSQL `IF`, so it cannot compile on PostgreSQL 18. It is installed byte-exact with body checking
  off for that one statement. Its trigger therefore refuses every `page_result` insert (fail closed).
  The canonical bytes are unchanged.

### What changed
- `engine/foundation/fund02_1/` (`artifacts.py`, `definition.py`, `installer.py`, `sql/`).
- `engine/foundation/fund01_2/`: `installed_definition` / `installed_function_bodies` gain a
  backward-compatible `schemas` keyword, plus a docstring pointer to the FUND02.1 verifier.
- `tests/engine/foundation/fund02_1/`, shared `storage_db` / `storage_factory` fixtures in
  `tests/conftest.py`, `AGENTS.md` (one Engineering-commands bullet).
- Build memory:
  - ADR-005 (installer decisions) and ADR-006 (review hardening; amends ADR-005's wording and status);
  - `docs/adr/README.md`;
  - DEFERRALS D-FUND02.1-1 and D-FUND02.1-2;
  - `docs/build/runs/FUND02.1.md`, this file, BUILD_INDEX, LEDGER.

### Verification
- `make lint`: clean (ruff check, ruff format, mypy strict).
- `make test`: 344 passed (129 new FUND02.1) against PostgreSQL 18.6 / PostGIS 3.6.4 in a
  throwaway `postgis/postgis:18-3.6` container (pinned digest).
- Fresh-context independent review (separate subagent, Claude Opus 5.5, high effort) found 0 blockers,
  2 majors and 10 minors/nits. The code findings were fixed and then rechecked by the same reviewer;
  details are in the run ledger.
- The live stage is offline-only: no deployed runtime was used, and none is authorized (D-FUND02.1-1).

Hosted CI is read after push (ci-boundary.sh, this PR and ancestors #4, #3) and recorded as the
`ci:` line in the run ledger and the PHASE LOG.

| AC | required layer | achieved | status | evidence |
|---|---|---|---|---|
| AC1 exact ordered overlay + D201 after J1 once; PG/PostGIS/roles, order, typed constraints, rollback, no implicit grants | engineered + fixture-verified | engineered + fixture-verified | MET (one surfaced canonical defect, D-FUND02.1-2) | test_artifacts, test_install_pg, test_preflight_offline, test_schema_pg |
| AC2 new tables inaccessible to runtime writers; install supplies no admission/readiness/qualification | engineered + fixture-verified | engineered + fixture-verified | MET | privilege/RLS/tenant tests, owner-membership refusal and drift, install-writes-no-record test |
| AC-DISABLED | fixture-verified | fixture-verified | MET | entrypoint-surface test; no grants |
| AC-LAYERS | actual layers at their gates | engineered + fixture-verified | MET-ENGINEERED (D-FUND02.1-1) | runtime/deployment/independent verification withheld under HUMAN-H101 |
| Universal | — | see CI line | MET | ADR-005/006, D-rows, ledger and index advanced in the closeout commit |

**Deferrals:** opened D-FUND02.1-1 (kind P, HUMAN-H101) and D-FUND02.1-2 (kind D, operator
canonical amendment). D-FUND01.1-2 stays OPEN: today is still its opening date, so the check-history
status-date rule blocks the flip (F-005).

**Deviations from the spec:** the canonical SQL is not changed. One statement is executed with
`check_function_bodies` off (ADR-005/006). This is pending operator confirmation, as is the
transactional reading of "rollback" carried over from ADR-003.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
