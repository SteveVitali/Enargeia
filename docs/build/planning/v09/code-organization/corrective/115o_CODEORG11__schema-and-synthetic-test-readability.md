# CODEORG11 — Schema and synthetic tests organized by behaviour

- **Sequence:** 115o · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg10
- **Branch:** stevenvitali/enargeia-v09-codeorg11
- **PR base:** stevenvitali/enargeia-v09-codeorg10 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG10
- **Run:** `implement-spec spec=docs/tickets/115o_CODEORG11__schema-and-synthetic-test-readability.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. inputs ≈ 300 KB tests ≈ 85k tokens; edits ≈ 6,000 lines moved/rewritten. Estimated complete run ≈ 230k tokens (split by area — schemas, then synthetic — if the preflight exceeds the admitted window).

## Goal

Regroup the review-round test files of `tests/engine/schemas` and `tests/engine/synthetic` by invariant, replace test-to-test import chains with support modules, and make process-global test state scoped.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All round-named and helper-exporting test files in `tests/engine/schemas/` and `tests/engine/synthetic/` (former data00f0 `test_e1_repairs`, `test_repair01c_*`, `test_adapter` exports; data00f1 `test_review`, `test_recheck`, `test_second_audit`, `test_adverse`; data00j0 `test_e1_repairs`, `test_second_audit`, `test_adverse`), their conftests and `child_output.py`.
- Slice report app-tests APP-TESTS-01/-02/-05/-14/-15/-18/-19/-20 and §3 candidate names; ADR-026–034 for the invariants.

## In scope — deliverables

1. Files named by behaviour (app-tests §3 table is the starting point), e.g. `test_plain_json_instances.py`, `test_ref_memo_equivalence.py`, `test_numeric_limits.py`, `test_case_forgery.py`, `test_corpus_seal.py`, `test_generation_inputs.py`, `test_decisive_checks.py`; each invariant in one place.
2. Shared fakes (`FakeFixture`, registries, forged bodies, mutants) in per-area `support.py`; companion decoders shared where they are not deliberately independent (independence stated where kept); no test imports another test module.
3. SIGALRM `time_limit` replaced by a portable timeout; `set_int_max_str_digits` and class patches scoped by `monkeypatch`; `child_output` self-tests next to it; parametrize ids for case tables; fixture names qualified (`schema_companion`, `corpus_companion`, …).
4. Provenance narration in docstrings replaced by stated invariants with IDs last.

## Out of scope

- Any production code change.
- Changing any expected value, pin or count.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG11 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- A collected-assertion inventory before/after maps every assertion (and every parametrized case id) of the old files to the new ones; the count of distinct asserted conditions does not drop.
- Full suites pass; each new test file also passes when run alone (`pytest <file>` for every file under `tests/engine/schemas` and `tests/engine/synthetic`), proving no hidden order dependence.

## Acceptance criteria

- [ ] **AC1** — No test file under `tests/engine/{schemas,synthetic}` is named after a review round or ticket; no test module imports another. *(deterministic · layer: engineered)*
- [ ] **AC2** — Every original assertion is present (inventory map in the run ledger). *(deterministic · layer: engineered)*
- [ ] **AC3** — Full suites pass. *(deterministic · layer: fixture-verified)*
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

- Owned decisions come from CODEORG01 (ADR-069, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-TESTS-01 (major, accept), APP-TESTS-02 (major, accept), APP-TESTS-03 (major, accept), APP-TESTS-04 (major, adapt), APP-TESTS-05 (major, accept), APP-TESTS-14 (minor, accept), APP-TESTS-15 (minor, accept), APP-TESTS-18 (minor, accept), APP-TESTS-19 (minor, accept), APP-TESTS-20 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 … CODEORG14 → ADMIN01A2.
