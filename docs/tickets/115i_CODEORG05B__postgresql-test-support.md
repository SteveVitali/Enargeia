# CODEORG05B — PostgreSQL test support: one contract-row builder and role connections

- **Sequence:** 115i · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg05a
- **Branch:** stevenvitali/enargeia-v09-codeorg05b
- **PR base:** stevenvitali/enargeia-v09-codeorg05a while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG05A
- **Run:** `implement-spec spec=docs/tickets/115i_CODEORG05B__postgresql-test-support.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 569 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 284 KB (database tests 230 KB, tests/conftest.py and tests/support 44 KB, slices 10 KB) ≈ 163k tokens at 3.5 bytes/token; edits ≈ 1,000 rewritten lines ≈ 12k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 247k tokens. Estimate at the limit (≈ 250k) after the fixed reading was re-measured (ADR-071 §3): the coordinator's measured preflight admits it or splits it by a reviewed scoped extend before dispatch; no seam is pre-decided here.

PR-Identity: CODEORG05B

## Goal

Give the PostgreSQL tests one contract-row builder and one role-connection helper, public harness methods instead of private attributes, and fixtures named by shape.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- `tests/conftest.py`, `tests/support/postgres.py`, `tests/support/database/`; the database test conftests and the seed helpers (core-contract base/integrated `Seed`, row-security seed helpers, storage inline SQL, use-policy storage-seam inserts); the tests that open role connections (`rg -n 'SET ROLE|set role|_conn\(' tests`).
- Slice reports: foundation-tests FOUNDATION-TESTS-05/-09/-10/-14/-17/-18.

## In scope — deliverables

1. `tests/support/database/contract_rows.py`: one builder for core-contract rows with base and integrated variants (the `valid_from` and default drifts resolved explicitly, each choice tested).
2. `PgCluster.role_conn(db, role)` (always rolls back), `adopt_roles`, `admin_execute` replace the nine hand-written role connections and harness private attributes; no `SET ROLE` narrowing on shared connections; the shared `storage_db` never committed to.
3. Fixtures `empty_conn`, `world`, `owner_conn`, `seed`, `rejected` renamed by shape; repeated cases parametrized with ids where touched; pinned oracles named once with their source, deliberate copies marked.

## Out of scope

- Any production code change.
- Changing any expected value, pin or count.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG05B --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- A seeded write through `role_conn` is rolled back (control); a seeded commit to `storage_db` fails the guard.
- `make test-pg-teardown` before and after (this ticket changes harness or path layout).

## Acceptance criteria

- [ ] **AC1** — One contract-row builder and `role_conn` replace the four seed paths and nine hand-written role connections; harness private attributes are no longer used by tests; `check_review.py landed --ticket CODEORG05B` passes. Its rows are the `contract_rows.py` create row and four `absent` rows under `tests/engine/` (ADR-071 §2): no `class …Seed` builder, no `pg_cluster._admin`, no `cluster._roles`, no `.execute(f'SET ROLE …` on a shared connection. They fail on the tree before this ticket. The rest of this AC (one builder with both variants, `role_conn` always rolling back, fixture names by shape) is carried by the controls under *Tests to write and run* and by AC2. *(deterministic · layer: engineered)*
- [ ] **AC2** — Full suites and `make test-pg-teardown` pass with no lost test. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-TESTS-05 (major, accept), FOUNDATION-TESTS-09 (minor, accept), FOUNDATION-TESTS-10 (minor, accept), FOUNDATION-TESTS-14 (minor, accept), FOUNDATION-TESTS-17 (minor, accept), FOUNDATION-TESTS-18 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

