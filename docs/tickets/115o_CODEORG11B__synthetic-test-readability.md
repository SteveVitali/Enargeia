# CODEORG11B — Synthetic test readability

- **Sequence:** 115o · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg11a
- **Branch:** stevenvitali/enargeia-v09-codeorg11b
- **PR base:** stevenvitali/enargeia-v09-codeorg11a while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG11A
- **Run:** `implement-spec spec=docs/tickets/115o_CODEORG11B__synthetic-test-readability.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 462 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 177 KB (remaining contract-case round files ≈ 60 KB, corpus round files ≈ 70 KB, conftests and child_output 25 KB, ADR-031–034 Decision sections 12 KB, slices 10 KB) ≈ 132k tokens at 3.5 bytes/token; edits ≈ 2,500 rewritten lines ≈ 30k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 232k tokens.

PR-Identity: CODEORG11B

## Goal

Regroup the review-round synthetic tests (contract-case adapter, corpus) by invariant, replace test-to-test import chains with a support module, and make process-global test state scoped.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- The remaining `tests/engine/synthetic/contract_cases/` round files (after CODEORG11A), `tests/engine/synthetic/corpus/{test_review,test_recheck,test_second_audit,test_adverse}.py`, the synthetic conftests and `child_output.py`.
- Slice report app-tests APP-TESTS-01/-02/-04/-05/-14/-15/-18/-19/-20 and §3 candidate names; Decision sections of ADR-031–034.

## In scope — deliverables

1. Files named by behaviour: at least `contract_cases/test_case_forgery.py`, `corpus/test_corpus_seal.py` and `corpus/test_generation_inputs.py` (module-map `create` rows, ADR-071 §2), the others named by behaviour; each invariant in one place; the round-named files listed in module-map.json are dissolved (their `delete` rows also fail on a tree where CODEORG10A/10B have not moved them, because `landed` checks their reviewed names).
2. Shared fakes (`FakeFixture`, forged bodies, mutants) in `tests/engine/synthetic/support.py`; no test imports another test module.
3. `child_output` self-tests next to it; monkeypatch-scoped global state; parametrize ids; fixture names qualified (`corpus_companion`, …).
4. Provenance narration in docstrings replaced by stated invariants with IDs last.

## Out of scope

- Any production code change.
- Changing any expected value, pin or count.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG11B --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- A collected-assertion inventory before/after maps every assertion (and every parametrized case id) of the old files to the new ones; the count of distinct asserted conditions does not drop.
- Full suites pass; each file under `tests/engine/synthetic` also passes when run alone.

## Acceptance criteria

- [ ] **AC1** — No synthetic test file is named after a review round and no test module imports another; `check_review.py landed --ticket CODEORG11B` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Every assertion survives (inventory map); every file passes alone and in the full suite. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-TESTS-01 (major, accept), APP-TESTS-02 (major, accept), APP-TESTS-04 (major, adapt), APP-TESTS-05 (major, accept), APP-TESTS-14 (minor, accept), APP-TESTS-15 (minor, accept), APP-TESTS-18 (minor, accept), APP-TESTS-19 (minor, accept), APP-TESTS-20 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T04:27:18Z — coordinator routing note (CODEORG10A review)

tests/engine/synthetic/contract_cases/test_conformance.py:300 asserts the tautology `REALM == REALM` (it replaced base's two-constant check). When this ticket regroups the synthetic tests, drop it or make it meaningful, for example by pinning REALM's literal value. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T05:08:32Z — coordinator routing note (CODEORG10B)

engine.synthetic.contract_cases still names its fields CaseOutcome.f0_validated / CaseReport.f0_validated (the old validator name). When this ticket regroups the synthetic tests, rename them to schema_validated (consistent with FixtureCorpus.schema_validated from CODEORG10B), with every consumer and pinned expectation updated explicitly and recorded. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T05:20:26Z — coordinator routing note (CODEORG10B review)

engine/synthetic/corpus/generation_inputs still emits "not a sealed f0-validated build" (kept byte-equal by ADR-090 §4). When this ticket renames CaseOutcome/CaseReport.f0_validated, also rename this output text to the current validator name as a recorded output change, with pinned expectations updated explicitly. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T05:52:44Z — coordinator routing note (CODEORG11A)

After CODEORG11A, the contract-case conftest's `companion` and `registry` fixtures and its companion-decoder copy are unused, and the adapter tests keep small `_entry`, `_row` and `_assignment` helpers that duplicate tests/engine/schemas/support.py. Remove or consolidate them here, keeping test intent. Harness: claude-code/claude-opus-5-5/coordinator.

