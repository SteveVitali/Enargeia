# CODEORG05A — engine.database shared migration modules

- **Sequence:** 115i · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg04
- **Branch:** stevenvitali/enargeia-v09-codeorg05a
- **PR base:** stevenvitali/enargeia-v09-codeorg04 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG04
- **Run:** `implement-spec spec=docs/tickets/115i_CODEORG05A__database-shared-migration-modules.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 578 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 293 KB (engine/database 175 KB, installer tests read selectively ≈ 80 KB, ADR-003/005/014 Decision sections 28 KB, slices 10 KB) ≈ 165k tokens at 3.5 bytes/token; edits ≈ 1,000 rewritten lines ≈ 12k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 250k tokens. Estimate at the limit (≈ 250k) after the fixed reading was re-measured (ADR-071 §3): the coordinator's measured preflight admits it or splits it by a reviewed scoped extend before dispatch; no seam is pre-decided here.

PR-Identity: CODEORG05A

## Goal

Remove the duplicated installer machinery inside `engine.database`: one migration runner, one pinned-SQL verifier, one definition-snapshot module, one hygiene module and one error base, with byte-identical digests.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/database/` after CODEORG04; the installer, verifier and drift-detection tests (fault-injection tests that patch `_execute`/`_read`/`_within` in full, the rest by imports and fixtures).
- Slice reports: foundation-src FOUNDATION-SRC-02/-03/-05/-15/-23/-24/-25/-26; foundation-tests FOUNDATION-TESTS-07 (database seams). Decision sections of ADR-003, ADR-005, ADR-014.

## In scope — deliverables

1. `engine/database/migration.py`: one runner (isolation level, advisory lock, execute with error wrapping, report) used by core_contract, storage, isolation and row_security; one error base `MigrationError` with the existing specific classes as subclasses (names and messages unchanged); explicit checks replace `assert` on database rows; one `Connection` alias; `_PreState` becomes a dataclass and the string sentinel an exception.
2. One pinned-SQL artifact verifier for base, tail and storage artifacts that keeps **both** sequence-digest algorithms byte-for-byte (dict records in the core manifest, lists in storage artifacts).
3. `engine/database/definition.py` (generic snapshot/digest helpers from `core_contract/definition.py`, lines 108-272 at `df428f29`; J1 typed projections stay in core_contract) and `engine/database/hygiene.py` (foreign-object and undeclared-property checks); the owner SUPERUSER/members check is applied consistently only if the behaviour-preservation tests show it is already required — otherwise recorded, not added.
4. Single definitions for duplicated constants (`ALLOWED_NON_OWNER_PRIVILEGE`, `_declared_keys`/`_policy_keys`, nesting-aware comment skipping). The D201 contracts digest is not touched here (CODEORG09 owns it, ADR-070 §6).
5. Fault-injection tests that patched `_execute`/`_read`/`_within` use the runner's named seams and are shown to still intercept.

## Out of scope

- Any change to SQL bytes, digests, grants, policies or refusal semantics.
- Test seed builders, `role_conn` and fixture renames (CODEORG05B).
- Package moves (done in CODEORG04).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG05A --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Installer, verifier, drift-detection and RLS suites pass unchanged in intent; every pinned digest equal; a seeded change to one installer's lock/isolation handling now fails all three installer test groups (one runner).
- `make test-pg-teardown` before and after (this ticket changes harness or path layout).
- Wheel-owned check: `uv build --wheel`, install with `--no-deps` into a fresh venv outside the checkout, expose the locked dependencies (as `docs/engineering/review/baseline-support.json` records), and run the renamed equivalent of `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; the moved packages give the same results as the baseline.

## Acceptance criteria

- [ ] **AC1** — One runner, one verifier, one error base, one snapshot module and one hygiene module exist; no duplicated `_run`/`_execute`/privilege query remains (duplication check in the run ledger); `check_review.py landed --ticket CODEORG05A` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Both sequence-digest algorithms and all database digests are byte-identical before/after. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — Full suites and `make test-pg-teardown` pass with no lost test; patch targets still intercept. *(deterministic · layer: fixture-verified)*
- [ ] **AC4** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-02 (major, adapt), FOUNDATION-SRC-03 (major, accept), FOUNDATION-SRC-05 (major, accept), FOUNDATION-SRC-15 (minor, accept), FOUNDATION-SRC-23 (minor, adapt), FOUNDATION-SRC-24 (minor, accept), FOUNDATION-SRC-25 (minor, accept), FOUNDATION-SRC-26 (minor, accept), FOUNDATION-TESTS-07 (major, adapt).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T16:18:28Z — coordinator routing note (CODEORG04 review)

The CODEORG04 move narrowed tests/architecture/test_library_entry_points.py. The old `core-contract-base` case pinned 23 public names with `callables_only=False`. Now `core_contract` pins lower-case callables only, and engine.database.sql_script, catalog_inventory, migration and isolation are not in `PACKAGES`: their `__all__` is unpinned and they have no `__main__`/`main` check. When this ticket reworks those shared modules, add exact entry-point cases for each (full `__all__`, no `main`), with seeded controls. Harness: claude-code/claude-opus-5-5/coordinator.
