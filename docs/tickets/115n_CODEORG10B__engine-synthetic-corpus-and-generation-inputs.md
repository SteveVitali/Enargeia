# CODEORG10B — engine.synthetic: corpus and generation inputs

- **Sequence:** 115n · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg10a
- **Branch:** stevenvitali/enargeia-v09-codeorg10b
- **PR base:** stevenvitali/enargeia-v09-codeorg10a while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG10A
- **Run:** `implement-spec spec=docs/tickets/115n_CODEORG10B__engine-synthetic-corpus-and-generation-inputs.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-071 §3, corrected by ADR-072 §5): reads ≈ 448 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 163 KB (corpus source 90 KB read in full, tests read selectively ≈ 45 KB, ADR-031–034 Decision sections ≈ 20 KB, slices 8 KB) ≈ 128k tokens at 3.5 bytes/token; edits ≈ 400 rewritten lines ≈ 5k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 199k tokens.

PR-Identity: CODEORG10B

## Goal

Move the shared fixture corpus and its A3 generation inputs into `engine/synthetic/corpus` under names that say what they are, and remove the emptied `engine/data` package. Second half of the former CODEORG10, split at its named seam (ADR-071 §3).

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/data/data00f1/` and `engine/data/__init__.py`; the public API of `engine/synthetic/` (from CODEORG10A, not the module bodies); the data00f1 tests' imports, fixtures, module-path strings and guards (`data00f1/test_ownership.py`, child-process strings) and `tests/engine/synthetic/test_checkout.py`.
- Slice reports: app-src APP-01/-03/-05/-09/-10/-11/-20/-23/-25/-27 and §6; foundation-src FOUNDATION-SRC-21; app-tests APP-TESTS-06 and §6. Decision sections of ADR-031–034; D-DATA00F1-1..6 (owners unchanged).

## In scope — deliverables

1. `engine/synthetic/corpus/` (`build_corpus`, `specs.py`, `factory.py`, `references.py`, `sources.py`, `generation_inputs.py` with `prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError`, `resolve_historical_scope_vector` and `HistoricalScopeUnavailable`). `__all__` in the package root, one import path per symbol (FOUNDATION-SRC-21). The five generation-input names are the exact set ADR-071 §1 allows the DATA03B adapter to import.
2. `parents[3]` roots replaced by `engine.checkout`; pin and URI constants owned once; a distinct name for `FixtureSourceError` per concept; `Callable` types instead of `report: Any` (`data00f1/factory.py:456,493,517` at `df428f29`, APP-23); the corpus inventory diff (`inventory_problems`, `data00f1/factory.py:535-572`) uses the one inventory-diff helper `engine.schemas` keeps after CODEORG09 instead of a third copy (APP-11; if the two diffs differ in meaning, the run ledger says why and the copy stays).
3. `engine/data/` (including `engine/data/__init__.py`, APP-27) removed. The dependency-rules test still forbids any production import of `engine.synthetic`; its exception table stays empty. The ownership guards this ticket touches derive names from module objects and walk recursively.
4. The anti-forgery scaffolding is moved unchanged (APP-25); the module docstring of `corpus/factory.py` states the invariant it implements, with the ADR ids last.
5. Tests → `tests/engine/synthetic/corpus/`; child-process code built from `module.__name__`; `tests/engine/synthetic/test_checkout.py` gains the `build_corpus` and `prepare_generation_inputs` cases.

## Out of scope

- The review journey and contract cases (CODEORG10A).
- Simplifying the anti-forgery scaffolding (APP-25, rejected; only its docstring changes).
- Changing any fixture byte, pin, expected-unresolved oracle or A3 behaviour.
- Regrouping round-named tests (CODEORG11A/11B).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG10B --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Corpus `passed`, the 28 pinned unresolved references, the A3 closure (71: 51/11/9), `resolve_historical_scope_vector` raising `HistoricalScopeUnavailable` and the 83 contract cases all equal before/after.
- Each ownership guard fails on a seeded production import of `engine.synthetic` and on a seeded copy, then passes.
- Checkout-only check: `build_corpus` and `prepare_generation_inputs` run from the checkout layout through `engine.checkout` (`tests/engine/synthetic/test_checkout.py`); no standalone-wheel support is added.

## Acceptance criteria

- [ ] **AC1** — `engine/data/` is gone; `engine/synthetic/corpus` exists; `check_review.py landed --ticket CODEORG10B` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — All fixture conformance results and identity seals unchanged; guards rename-proof and removal-sensitive; the synthetic-import exception table is empty. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-21 (minor, accept), APP-01 (major, accept), APP-02 (major, accept), APP-03 (major, adapt), APP-05 (major, adapt), APP-09 (minor, accept), APP-10 (minor, adapt), APP-11 (minor, accept), APP-20 (minor, adapt), APP-23 (minor, accept), APP-25 (minor, reject), APP-27 (minor, accept), APP-TESTS-04 (major, adapt). APP-25 lands as the `corpus/factory.py` docstring.
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T02:37:57Z — coordinator routing note (CODEORG09 review and audit)

When this ticket moves the corpus: (1) engine/data/data00f1/corpus.py's `_UNREGISTERED` reason text still says "is not registered in f0_registry (DATA00F0 selected no such schema)". It is part of corpus output, so CODEORG09 kept it byte-equal. Rename it here to the current owner (schema_registry / the schemas package) as a deliberate, recorded output change in this ticket's ADR, updating the pinned expectations explicitly. (2) Adopt engine.checkout.repository_root() for data00f1/sources.py's parents[3] root lookup. (3) The CaseOutcome/AdapterReport field `f0_validated` and the probe labels in docs/engineering/review/probe_support.py ("data00j0.j0_registry", "data00f0.f0_validator") still use old names; rename them where this ticket owns them (or note which ticket does). Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T04:27:18Z — coordinator routing note (CODEORG10A review)

The data00f1 ownership guard (tests/engine/data/data00f1/test_ownership.py) sees only top-level absolute imports. Relative, importlib, `__import__` fromlist, constant-name and nested-subpackage forms pass it (pre-existing; the journey closure guard covers those forms for data00f1 today). When this ticket moves the corpus, switch the guard to the shared tests/support/imports.py scan (`reaching`), with seeded controls for each form. Also fix the stale SEM00F `load_fixture` docstring in engine/data/data00f1/resolution.py:9. Harness: claude-code/claude-opus-5-5/coordinator.
