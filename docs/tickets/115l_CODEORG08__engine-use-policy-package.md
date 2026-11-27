# CODEORG08 — engine.use_policy: source-use policy authority

- **Sequence:** 115l · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg07
- **Branch:** stevenvitali/enargeia-v09-codeorg08
- **PR base:** stevenvitali/enargeia-v09-codeorg07 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG07
- **Run:** `implement-spec spec=docs/tickets/115l_CODEORG08__engine-use-policy-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 508 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 223 KB (policy source 98 KB, policy tests 86 KB, other importers 5 KB, ADR-009/010/026 22 KB, slices 12 KB) ≈ 145k tokens at 3.5 bytes/token; edits ≈ 800 rewritten lines ≈ 10k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 224k tokens.

PR-Identity: CODEORG08

## Goal

Move the source-use policy authority from `engine/foundation/fund04` to `engine/use_policy` with cohesive modules, a cycle-free registry, frozen tables, a pinned lazily loaded record-schema resource and a clearly named policy-record validator boundary; remove the empty `engine/foundation` package.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/foundation/fund04/*.py` (not the body of `schemas.json`); `engine/foundation/__init__.py`; all of `tests/engine/foundation/fund04/`; `tests/engine/data/data00f0/test_repair01c_second_audit.py:589-603` and `test_e1_repairs.py:575` (fund04 imports).
- Slice reports: foundation-src FOUNDATION-SRC-01/-08/-11/-12/-13/-16/-18/-19/-20/-21/-22 and §6; foundation-tests FOUNDATION-TESTS-10/-13/-16; app-tests APP-TESTS-03. ADR-009, ADR-010 (cited by this code) and ADR-026 (the lone-surrogate boundary the docstring states); REPAIR01A contract F-030 amendment.

## In scope — deliverables

1. `engine/use_policy/` per module-map.json: `evaluation.py`, `gate.py` (gate and `_SEALED` seal, one object), `registry.py` + `registry_records.py` (value types; the `registry`↔`entitlement` runtime cycle removed), `vocabulary.py`, `records.py` (`VersionRef` → `RecordVersion`), `scope_rules.py`, `entitlement.py`, `record_schemas.py` + `record_schemas.json`. `__all__` in the package root, one import path per symbol (FOUNDATION-SRC-21).
2. Module-level tables frozen (`MappingProxyType`); `record_schemas.json` loaded lazily once and verified against a new SHA-256 code pin (cccb4fbb…) before parsing; `HISTORICAL_TORONTO_USE_DECISIONS` moves to the tests.
3. `record_schemas.py` docstring states the boundary: the closed policy-record validator (JSON Schema, the same meaning of "schema" as `engine.schemas`), distinct from `engine.schemas` (lone-surrogate divergence; REPAIR01A F-030 owns consolidation).
4. `engine/foundation/__init__.py` is deleted (its last subpackage leaves); no consumer names `engine.foundation` afterwards.
5. Tests → `tests/engine/use_policy/`; the `World` builder and `Available` control fake move to `tests/support/use_policy.py` (the data00f0 test imports it from there); tautological/no-op assertions fixed; storage-seam test renamed by behaviour; `world` fixture renamed `policy_world`.

## Out of scope

- Changing any policy reading, reason code or gate semantics (D-FUND04-6, D-REPAIR01A-1/-2 stay with their owners).
- Validator consolidation (REPAIR01A).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG08 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- The allow/deny matrix, gate, registry and record-schema tests pass unchanged in intent; a seeded byte change in `record_schemas.json` is refused by the new pin; no import cycle (dependency test).
- Wheel-owned check: `uv build --wheel`, install with `--no-deps` into a fresh venv outside the checkout, expose the locked dependencies (as `docs/engineering/review/baseline-support.json` records), and run the renamed equivalent of `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; the moved packages give the same results as the baseline.

## Acceptance criteria

- [ ] **AC1** — `engine/foundation/` is gone; `engine/use_policy/` exists; `check_review.py landed --ticket CODEORG08` passes; the registry/entitlement cycle is gone. *(deterministic · layer: engineered)*
- [ ] **AC2** — The record-schema resource is pinned and lazily loaded; tables are frozen; seals single objects. *(deterministic · layer: engineered)*
- [ ] **AC3** — Full suites and the wheel probe pass with no lost test. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-01 (major, accept), FOUNDATION-SRC-08 (major, adapt), FOUNDATION-SRC-11 (minor, accept), FOUNDATION-SRC-12 (minor, accept), FOUNDATION-SRC-13 (minor, accept), FOUNDATION-SRC-16 (minor, accept), FOUNDATION-SRC-18 (minor, accept), FOUNDATION-SRC-19 (minor, accept), FOUNDATION-SRC-20 (minor, accept), FOUNDATION-SRC-21 (minor, accept), FOUNDATION-SRC-22 (minor, accept), FOUNDATION-TESTS-01 (major, accept), FOUNDATION-TESTS-10 (minor, accept), FOUNDATION-TESTS-13 (minor, accept), FOUNDATION-TESTS-16 (minor, accept), APP-TESTS-03 (major, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T12:09:03Z — coordinator routing note (D-CODEORG03A-2)

engine/foundation/fund04/schemas.py:97-101 walks `$ref` fragments without ~0/~1 unescaping, which makes it a second pointer walker that the codec sole-owner guard cannot see. When this ticket moves the policy package, replace the walk with engine.codec.json_pointer, or justify keeping it in this ticket's ADR. Show that the resolved targets are identical for every registered `$ref`. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T23:40:14Z — coordinator routing note (CODEORG07 review)

When this ticket edits tests/architecture/test_dependency_rules.py, fix the advice the INTERNAL_SUBPACKAGES rule gives (around line 588). For a module under engine.security.identity it says "import from engine.security.identity", but importing from that package is itself a violation; the advice must point to the public `engine.security` seam. ADR-085 §2's ADMIN02 suggestion has the same mismatch. Record the correction in this ticket's ADR (the 140_ADMIN02 routing note is already worded correctly). Also, if cheap: drop `snapshot` from engine.security.identity.store's `__all__` (it is a test-only reader) or add a check that no production module references it; and stop the seeded control in tests/engine/security/test_single_objects.py from leaving `engine.seeded_seal_leak` bound after the test. Harness: claude-code/claude-opus-5-5/coordinator.

