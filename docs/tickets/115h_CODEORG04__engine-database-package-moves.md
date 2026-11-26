# CODEORG04 — engine.database: core contract, storage, isolation and row security

- **Sequence:** 115h · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg03b
- **Branch:** stevenvitali/enargeia-v09-codeorg04
- **PR base:** stevenvitali/enargeia-v09-codeorg03b while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG03B
- **Run:** `implement-spec spec=docs/tickets/115h_CODEORG04__engine-database-package-moves.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 590 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 305 KB (database source 175 KB (SQL excluded), database tests read selectively ≈ 60 KB, tests/conftest.py and support 14 KB, ADR-003/005/008/014/015 41 KB, slices 15 KB) ≈ 169k tokens at 3.5 bytes/token; edits ≈ 800 rewritten lines ≈ 10k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 252k tokens. Estimate at the limit (≈ 250k) after the fixed reading was re-measured (ADR-071 §3): the coordinator's measured preflight admits it or splits it by a reviewed scoped extend before dispatch; no seam is pre-decided here.

PR-Identity: CODEORG04

## Goal

Put the ordered database setup in one package named by responsibility — `engine/database/{core_contract,storage,isolation.py,row_security}` plus the shared `sql_script` and `catalog_inventory` modules — with public seams for what is shared, the ADR-069 identity decisions applied, and domain-named fixtures.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/foundation/{fund01_1,fund01_2,fund02_1,amend01}/*.py` and `engine/foundation/fund03/isolation.py`; `tests/conftest.py` and `tests/support/postgres.py`; the test directories of those packages and `tests/engine/foundation/fund03/test_isolation_pg.py` (imports, fixtures and path literals; full reads only where edited); `tests/engine/foundation/fund04/test_schemas.py:55-66`; `tests/engine/data/data00j0/test_sources.py:55-56`; ADR-003, ADR-005, ADR-008 (isolation), ADR-014, ADR-015 (the ADRs this code cites).
- Slice reports: foundation-src FOUNDATION-SRC-01/-02/-04/-05/-10/-21/-22/-25 and §6; foundation-tests FOUNDATION-TESTS-01/-11/-18.

## In scope — deliverables

1. Moves per module-map.json: `core_contract/` (`base.py`, `manifest.py`, `definition.py`, `installer.py`, `sql/core_base.sql`, `sql/core_tail.sql`), `storage/` (`artifacts.py`, `definition.py`, `installer.py`, `sql/platform_overlay.sql`, `sql/engine_storage.sql`), `isolation.py`, `row_security/` (`policies.py`, `installer.py`), `sql_script.py`, `catalog_inventory.py`, `migration.py` (`MIGRATION_LOCK_KEY` with its literal preimage and the shared `InstallationReport`). "Schema" is not used for SQL packages (ADR-070 §2). `engine/foundation/fund03/isolation.py` leaves security; nothing in security imports database. Each package `__init__` declares `__all__`, one import path per symbol (FOUNDATION-SRC-21).
2. Public seams instead of reaching into internals: what storage/isolation/row security share is exported from `engine.database.migration` and `engine.database.core_contract` (safe search path, schemas, non-owner privileges, report, lock key).
3. ADR-069 §5: `artifact_path` values re-pinned to the new SQL paths; the resource lookup no longer derives from a package-path prefix; a new test, `tests/engine/database/test_installation_evidence.py` (a module-map `create` row), shows that evidence carrying an old path is refused by each `verify_installation_evidence` (core contract and storage) with the existing error. The historical pre-AM-01 overlay record (`PRE_AM01_OVERLAY`, `tests/engine/foundation/fund02_1/test_install_pg.py:122` at `df428f29`) keeps its literal old path; the ticket adds a same-path variant (the same record with `artifact_path` re-pinned to the new path) so the refusal is still shown to come from its content digests, not from the path alone. Both are exact `retained_references` in module-map.json: the old overlay path in `tests/engine/database/storage/test_install_pg.py`, and the four old `artifact_path` values in `tests/engine/database/test_installation_evidence.py`; a retained reference applies only to this ticket and only in its named file (ADR-071 §2).
4. `completion_owner='FUND01.2'` becomes the domain wording `'core-contract installer'`, and the one test asserting it (`tests/engine/foundation/fund01_1/test_artifact.py:108`, `assert BASE.completion_owner == "FUND01.2"`) changes to the new value in the same commit, recorded in the run ledger as a listed expected-value change (the field is not part of any digest or evidence). Other ticket IDs in names/messages become domain wording the same way.
5. `MIGRATION_LOCK_KEY`: a new permanent test (`tests/engine/database/test_migration.py`) pins both the preimage bytes `b"enargeia:fund01.2:j1-integrated-installation"` and the derived integer value, so a rename can never change it (ADR-069 §6).
6. Symbol renames per module-map.json (`COMPLETENESS_GUARDS`, `CORE_CONTRACT_CHANGES`, `ENGINE_STORAGE`, `STORAGE_ARTIFACTS`, `load_storage_artifacts`, `apply_row_security`, `require_row_security`, `ROW_SECURITY_POLICY_DIGEST`, `RowSecurity*Error`, …). `SqlArtifactIdentity.name` values stay.
7. The test-only `apply_base_fragment` moves to `tests/support/database/base_fragment.py`.
8. Fixtures renamed in one step with all consumers and AGENTS: `j1_db`/`J1Db` → `core_contract_db`/`CoreContractDb`, `amended_db`/`amended_factory`/`AmendedDb`/`build_amended_database(amend=)` → `row_security_db`/`row_security_factory`/`RowSecurityDb`/`build_row_security_database(with_policies=)`; `storage_db` unchanged.
9. Tests move: `tests/engine/database/{core_contract,storage,row_security}/` (the fund01_1 and fund01_2 conftests merge), `tests/engine/database/test_isolation_pg.py`, `tests/engine/database/test_sql_script.py`; SQL path literals in fund04/data00j0 tests read through the production loaders.
10. Package docstring of `engine/database` states the setup order including the administrator PostGIS step.

## Out of scope

- Consolidating the three installers, errors or seed builders (CODEORG05A/05B).
- Any change to SQL bytes, digests, policies, grants or installer behaviour.
- A new composed installer function (FOUNDATION-SRC-02 adaptation).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG04 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Every pinned SHA-256, statement count, sequence digest, `INTEGRATED_DEFINITION_SHA256`, `STORAGE_DEFINITION_SHA256` and `ROW_SECURITY_POLICY_DIGEST` equal before/after (fresh PG install).
- `MIGRATION_LOCK_KEY` value equal before/after (the new permanent test) and the concurrent-installer lock tests pass.
- Old-`artifact_path` evidence refused (new test, fails if the re-pin is reverted); the pre-AM-01 record's same-path variant is refused too.
- Codec guard allowlist updated in one table and still fails on a seeded hashing site.
- `make test-pg-teardown` before and after (this ticket changes harness or path layout).
- Wheel-owned check: `uv build --wheel`, install with `--no-deps` into a fresh venv outside the checkout, expose the locked dependencies (as `docs/engineering/review/baseline-support.json` records), and run the renamed equivalent of `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; the moved packages give the same results as the baseline.

## Acceptance criteria

- [ ] **AC1** — `engine/foundation/{fund01_1,fund01_2,fund02_1,amend01}` and `fund03/isolation.py` are gone; `check_review.py landed --ticket CODEORG04` passes; the dependency-rules test has no remaining security→database exception. *(deterministic · layer: engineered)*
- [ ] **AC2** — All SQL bytes, digests, the lock key and database identities are unchanged; `artifact_path` is re-pinned and old evidence is refused, per ADR-069; the lock-key value is pinned by a permanent test. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — No cross-package import reaches a non-exported database internal; renamed fixtures are used everywhere and AGENTS has the dated note. *(deterministic · layer: engineered)*
- [ ] **AC4** — Full Python/PG suite, `make test-pg-teardown`, lint and the wheel probe pass with no lost test. *(deterministic · layer: fixture-verified)*
- [ ] **AC5** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

## Requirement IDs to satisfy and stamp in the PR

B45 and this ticket's local ACs. No canonical REQ id changes owner; functional owners keep their verification.

## Cross-cutting invariants

- Manifest `## Cross-cutting invariants` 1–9 apply unchanged; this ticket changes no behaviour, wire/database identity, authorization, grant, codec, registry, validator, evaluator or loader ownership.
- Directive §7 (`docs/build/planning/v09/code-organization/directive.md`): exact wire/database identities, canonical/fixture bytes and digests, security/refusal semantics and every original test's intent are preserved; seals, sentinels, singletons and identity-compared classes exist exactly once (ADR-069 §8).
- No compatibility alias or second import path is left behind (ADR-069 §7). Historical records under `docs/build/**`, executed contracts and ADRs are not rewritten; amend by dated notes only.
- Held C11/D2-P31 contents, source acquisition, paid services, deployment, publication, messages beyond the PR workflow and merging stay out of scope.

## Operating clauses

- Every rule in `docs/tickets/00_MANIFEST.md § Operating rules` applies and gets a gap-table row (clock, CI at pushed head, status layers, history, deferrals, reporting, context/extension). B47/B48: one draft PR per ticket through the guarded `ticket-pr.py` path. Worker never edits GATE DECISIONS, OPEN FINDINGS, RETURN PASS or the harness line.

## Notes

- Owned decisions come from CODEORG01 (ADR-069, ADR-070, ADR-071, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-01 (major, accept), FOUNDATION-SRC-02 (major, adapt), FOUNDATION-SRC-04 (major, accept), FOUNDATION-SRC-05 (major, accept), FOUNDATION-SRC-10 (major, accept), FOUNDATION-SRC-21 (minor, accept), FOUNDATION-SRC-22 (minor, accept), FOUNDATION-SRC-25 (minor, accept), FOUNDATION-TESTS-01 (major, accept), FOUNDATION-TESTS-11 (minor, accept), FOUNDATION-TESTS-18 (minor, accept), APP-TESTS-07 (major, adapt).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

