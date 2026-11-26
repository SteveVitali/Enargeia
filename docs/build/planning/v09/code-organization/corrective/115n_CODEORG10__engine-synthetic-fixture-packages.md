# CODEORG10 — engine.synthetic: review journey, contract cases and corpus

- **Sequence:** 115n · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg09
- **Branch:** stevenvitali/enargeia-v09-codeorg10
- **PR base:** stevenvitali/enargeia-v09-codeorg09 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG09
- **Run:** `implement-spec spec=docs/tickets/115n_CODEORG10__engine-synthetic-fixture-packages.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. inputs ≈ 220 KB source (embedded data tables skimmed) + ≈ 120 KB tests read selectively ≈ 85k tokens; edits ≈ 1,500 lines. Estimated complete run ≈ 220k tokens.

## Goal

Gather the synthetic-fixture realm code into `engine/synthetic` — the populated C202 review journey, the C202 contract-case conformance run and the shared fixture corpus — under names that say what they are, with production forbidden to import it.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/semantics/sem00f/`, `engine/data/data00f1/`, `engine/data/data00f0/{adapter,assignments,member_order}.py`; their tests' imports, fixtures, module-path strings and guards (`sem00f/test_closure.py`, `data00f1/test_ownership.py`, data00f0 `test_consumers.py`, child-process strings).
- Slice reports: app-src APP-01/-03/-05/-09/-10/-11/-20/-23/-25 and §6; app-tests APP-TESTS-06 and §6. ADR-016, ADR-029–034; D-DATA00F1-1..6, D-SEM00F-1/-2 (owners unchanged).

## In scope — deliverables

1. `engine/synthetic/review_journey/` (`load_journey`, `source.py`, `records.py`, `integrity.py`), `engine/synthetic/contract_cases/` (`check_contract_cases`, `CASE_ASSIGNMENTS`, `CASE_MEMBER_ORDER`, `conformance.py`), `engine/synthetic/corpus/` (`build_corpus`, `specs.py`, `factory.py`, `references.py`, `sources.py`, `generation_inputs.py` with `prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError`, `HistoricalScopeUnavailable`).
2. Pointer/typed-comparison/loader copies already replaced (CODEORG03); `parents[3]` roots replaced by `engine.checkout`; realm, pin and URI constants owned once; distinct names for `Problem`, `SchemaAssignment`, `FixtureSourceError` per concept; `report: Any` typed.
3. `engine/data/`, `engine/semantics/` removed. The dependency-rules test forbids any production package from importing `engine.synthetic` (replacing the substring guards, which now derive names from module objects and walk recursively).
4. Tests → `tests/engine/synthetic/{review_journey,contract_cases,corpus}/`; child-process code built from `module.__name__`.

## Out of scope

- Simplifying the anti-forgery scaffolding (APP-25, rejected).
- Changing any fixture byte, pin, expected-unresolved oracle or A3 behaviour.
- Regrouping round-named tests (CODEORG11).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG10 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Corpus `passed`, the 28 pinned unresolved references, the A3 closure (71: 51/11/9), the 83 contract cases and the journey recipe differential all equal before/after.
- Each ownership/closure guard fails on a seeded production import of `engine.synthetic` and on a seeded copy, then passes.
- Checkout-only check: the moved entry points run from the checkout layout (named in the tests below); no standalone-wheel support is added.

## Acceptance criteria

- [ ] **AC1** — `engine/data/` and `engine/semantics/` are gone; `check_review.py landed --ticket CODEORG10` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — All fixture conformance results and identity seals unchanged; guards rename-proof and removal-sensitive. *(deterministic · layer: fixture-verified)*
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

- Owned decisions come from CODEORG01 (ADR-069, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-01 (major, accept), APP-02 (major, accept), APP-03 (major, adapt), APP-05 (major, adapt), APP-09 (minor, accept), APP-10 (minor, adapt), APP-11 (minor, accept), APP-20 (minor, adapt), APP-23 (minor, accept), APP-TESTS-04 (major, adapt).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 … CODEORG14 → ADMIN01A2.
