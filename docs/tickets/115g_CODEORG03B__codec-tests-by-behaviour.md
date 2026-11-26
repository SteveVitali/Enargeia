# CODEORG03B — Codec tests by behaviour

- **Sequence:** 115g · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg03a
- **Branch:** stevenvitali/enargeia-v09-codeorg03b
- **PR base:** stevenvitali/enargeia-v09-codeorg03a while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG03A
- **Run:** `implement-spec spec=docs/tickets/115g_CODEORG03B__codec-tests-by-behaviour.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 476 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 191 KB (codec tests 143 KB, tests/support/codec_guard.py 25 KB, codec public API 15 KB, slices 8 KB) ≈ 136k tokens at 3.5 bytes/token; edits ≈ 1,200 rewritten lines ≈ 14k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 218k tokens.

PR-Identity: CODEORG03B

## Goal

Regroup the codec's review-round test files by behaviour, so a reader finds each codec invariant's test next to its name, with every assertion kept.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `tests/engine/codec/` (moved by CODEORG03A) and `tests/support/codec_guard.py`; the public API of `engine/codec/__init__.py` (not the module bodies).
- Slice reports: foundation-tests FOUNDATION-TESTS-02/-08/-13/-16/-17/-21 and §6 (codec items); foundation-src FOUNDATION-SRC-34.

## In scope — deliverables

1. `tests/engine/codec/test_e1_repairs.py`, `test_recheck.py`, `test_review_corrections.py` and `test_second_audit.py` are dissolved into files named by behaviour: at least `test_canonical_json_bounds.py`, `test_adversarial_inputs.py`, `test_fixture_identity_subject.py` and `test_digest_allowlist.py` (module-map `create` rows, ADR-071 §2), the others named by behaviour; each invariant is tested in one place.
2. `EVADING_SHAPES` parametrized once with ids; the tautology at `test_recheck.py:135-142` (anchor at `df428f29`) replaced by an assertion that can fail; source-text greps replaced by AST checks; the sem00f/data parts of `test_e1_repairs.py` move to those areas' test directories (`tests/engine/semantics/sem00f/`, `tests/engine/data/…` at this point of the chain); the storage-seam test renamed by behaviour.

## Out of scope

- Any production code change.
- Changing any expected value, pin or count.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG03B --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- A collected-assertion inventory of the four round-named files before the move maps each assertion (and each parametrized case id) to its new test; the count of distinct asserted conditions does not drop.
- Each new test file passes when run alone.

## Acceptance criteria

- [ ] **AC1** — No codec test file is named after a review round; the four behaviour-named files of deliverable 1 exist; `check_review.py landed --ticket CODEORG03B` passes (it fails on the tree before this ticket, which still has the round files under their reviewed names, ADR-071 §2). *(deterministic · layer: engineered)*
- [ ] **AC2** — Every original assertion is present (inventory map in the run ledger); the replaced tautology fails on a seeded defect. *(deterministic · layer: engineered)*
- [ ] **AC3** — Full suites pass with no lost test. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-34 (minor, accept), FOUNDATION-TESTS-02 (major, accept), FOUNDATION-TESTS-08 (minor, accept), FOUNDATION-TESTS-13 (minor, accept), FOUNDATION-TESTS-16 (minor, accept), FOUNDATION-TESTS-17 (minor, accept), FOUNDATION-TESTS-21 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

