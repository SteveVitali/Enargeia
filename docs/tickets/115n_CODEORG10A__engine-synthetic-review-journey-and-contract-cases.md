# CODEORG10A — engine.synthetic: review journey and contract cases

- **Sequence:** 115n · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg09
- **Branch:** stevenvitali/enargeia-v09-codeorg10a
- **PR base:** stevenvitali/enargeia-v09-codeorg09 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG09
- **Run:** `implement-spec spec=docs/tickets/115n_CODEORG10A__engine-synthetic-review-journey-and-contract-cases.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-071 §3, corrected by ADR-072 §5): reads ≈ 531 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 246 KB (review journey and case-harness source 136 KB read in full (embedded tables included), tests read selectively ≈ 45 KB, data00f1 import sites 5 KB, the named schemas/data00f1 consumers ≈ 20 KB, ADR-016/022/029/030 Decision sections ≈ 24 KB, ADR-072 ≈ 6 KB, slices 10 KB) ≈ 152k tokens at 3.5 bytes/token; edits ≈ 560 rewritten lines ≈ 7k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 229k tokens.

PR-Identity: CODEORG10A

## Goal

Gather the populated C202 review journey and the C202 contract-case conformance run into `engine/synthetic` under names that say what they are, with production forbidden to import it except the one ADR-070/071 exception, and remove the emptied `engine/semantics` package and `engine/data/data00f0`. First half of the former CODEORG10, split at its named seam (ADR-071 §3); the fixture corpus follows in CODEORG10B.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/semantics/sem00f/` and `engine/data/data00f0/{__init__,adapter,assignments,member_order}.py`; the import lines of `engine/data/data00f1/` that name them (not its bodies); their tests' imports, fixtures, module-path strings and guards (`sem00f/test_closure.py`, data00f0 `test_consumers.py`, child-process strings).
- The consumers this ticket rewrites outside those packages, as they stand after CODEORG09 (ADR-072 §1): `tests/engine/data/data00f1/{conftest,test_ownership}.py` and `tests/engine/schemas/test_consumers.py` in full; the imports, `sem00f`/`data00f0` use sites and guard sections of `tests/engine/data/data00f1/test_review.py` and `tests/engine/schemas/{test_e1_repairs,test_companion,test_validator}.py` (`test_e1_repairs.py` §9, the import guard, and §10, the pointer differential).
- `docs/adr/ADR-072-final-fixes-retargeted-guards-and-every-row-landing-control.md` (the `present` rows of this ticket).
- Slice reports: app-src APP-01/-03/-05/-09/-10/-20/-25 and §6; foundation-src FOUNDATION-SRC-21; app-tests APP-TESTS-06 and §6. Decision sections of ADR-016, ADR-022, ADR-029 and ADR-030; D-SEM00F-1/-2 (owners unchanged).

## In scope — deliverables

1. `engine/synthetic/__init__.py` (package docstring: the synthetic-fixture realm; production may not import it except the ADR-070 §1 / ADR-071 §1 exception; imports no subpackage eagerly), `engine/synthetic/review_journey/` (`load_journey`, `source.py`, `records.py`, `integrity.py`), `engine/synthetic/contract_cases/` (`__init__.py` with `check_contract_cases`, `CASE_ASSIGNMENTS`, `CASE_MEMBER_ORDER`; `conformance.py`, `assignments.py`, `member_order.py`). `__all__` in each package root, one import path per symbol (FOUNDATION-SRC-21).
2. Pointer/typed-comparison/loader copies already replaced (CODEORG03A); `parents[3]` roots replaced by `engine.checkout`; realm, pin and URI constants owned once; distinct names for `Problem` and `SchemaAssignment` per concept.
3. `engine/semantics/` and `engine/data/data00f0/` (the emptied package with its re-export edges) removed; `engine/data/data00f1/` (moved by CODEORG10B) imports the new paths. The dependency-rules test forbids any production package from importing `engine.synthetic`; its exception table stays empty (DATA03B adds the only planned row, with the five names of ADR-071 §1). The substring guards this ticket touches are replaced: they derive names from module objects and walk recursively.
4. The anti-forgery scaffolding is moved unchanged (APP-25 rejected its simplification); the module docstring of `contract_cases/conformance.py` states the invariant it implements, with the ADR ids last.
5. Tests → `tests/engine/synthetic/{review_journey,contract_cases}/` (the remaining data00f0 tests go to `contract_cases/`); child-process code built from `module.__name__`; new `tests/engine/synthetic/test_checkout.py` with the review-journey case.
6. The named consumers outside the moved packages (Load, ADR-072 §1) import the new paths, and their guards are **retargeted, not made vacuous** (never a stand-in such as `engine.REMOVED`, never an entry dropped):
   - `tests/engine/data/data00f1/test_ownership.py`: the `FORBIDDEN_IMPORTS` entry `engine.semantics` becomes `engine.synthetic.review_journey` (literal or `review_journey.__name__`). If its `engine.schemas` entry (CODEORG09's rename of `engine.data.data00j0`) still stands, it collides with the corpus's rewritten `engine.schemas` imports: narrow it to what the original entry forbade (a second registry: any `engine.schemas` submodule, the public package root allowed) and record the reconciliation in the run ledger.
   - `tests/engine/schemas/test_consumers.py`: the `"sem00f "` substring guard becomes an AST check that no `engine/schemas` module imports `engine.synthetic`, walking the package recursively.
   - `tests/engine/schemas/test_e1_repairs.py`: `sem00f_import_violations` targets `engine.synthetic.review_journey` in every form it covered (module, `from engine.synthetic import review_journey`, aliased, submodule, `importlib.import_module`, `__import__`, relative `import_module(".review_journey", "engine.synthetic")`), with no stale `semantics.sem00f`/`sem00f`/`engine.semantics` marker or target; its allowed-text case keeps an unrelated `engine.synthetic` name allowed.
   - `tests/engine/data/data00f1/{conftest,test_review}.py`, `tests/engine/schemas/{test_companion,test_validator}.py` and the §10 differential of `test_e1_repairs.py`: imports and fixture types only (`load_journey`, the review-journey and contract-case names; the `tests.engine.synthetic.contract_cases.conftest` helpers).
   `module-map.json` holds this ticket's `present` rows (the two guards above) and an `absent` row (the stale markers in `test_e1_repairs.py`); `landed` names a guard retargeted to nothing (ADR-072 §1).

## Out of scope

- The fixture corpus and generation inputs (`engine/data/data00f1`, `engine/data/__init__.py`): CODEORG10B.
- Simplifying the anti-forgery scaffolding (APP-25, rejected; only its docstring changes).
- Changing any fixture byte, pin or contract-case result.
- Regrouping round-named tests (CODEORG11A/11B).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG10A --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- The 83 contract cases, the journey recipe differential and the corpus `passed` result (the corpus still at its old path) all equal before/after.
- Each closure guard fails on a seeded production import of `engine.synthetic` (and on a seeded exception-table row naming a second importer or an extra name) and on a seeded copy, then passes.
- The retargeted consumer guards (deliverable 6) are removal-sensitive, each shown in a scratch copy to fail and then pass: data00f1 `test_ownership` fails on a seeded `import engine.synthetic.review_journey` and on a seeded `from engine.synthetic import review_journey` in the corpus package; schemas `test_consumers` fails on a seeded `engine.synthetic` import in an `engine/schemas` submodule; `sem00f_import_violations` catches every retargeted form and allows the unrelated text. Each of the three also fails when its target is set to a name that matches nothing (the vacuous retarget), and `check_review.py landed --ticket CODEORG10A` names that retarget.
- Checkout-only check: `engine.synthetic.review_journey.load_journey` runs from the checkout layout through `engine.checkout` (`tests/engine/synthetic/test_checkout.py`); no standalone-wheel support is added.

## Acceptance criteria

- [ ] **AC1** — `engine/semantics/` and `engine/data/data00f0/` are gone; `engine/synthetic/{review_journey,contract_cases}` exist with their package roots; `check_review.py landed --ticket CODEORG10A` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Contract-case and journey results and identity seals unchanged; guards rename-proof and removal-sensitive; the named consumers' guards (deliverable 6) retargeted at `engine.synthetic.review_journey`, not vacuous, with their seeded controls failing then passing; the synthetic-import exception table is empty. *(deterministic · layer: fixture-verified)*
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

- Owned decisions come from CODEORG01 (ADR-069, ADR-070, ADR-071, ADR-072, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-21 (minor, accept), APP-01 (major, accept), APP-02 (major, accept), APP-03 (major, adapt), APP-05 (major, adapt), APP-09 (minor, accept), APP-10 (minor, adapt), APP-20 (minor, adapt), APP-25 (minor, reject), APP-TESTS-04 (major, adapt). APP-25 lands as the `contract_cases/conformance.py` docstring; the `corpus/factory.py` docstring lands in CODEORG10B.
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T06:27:26Z — coordinator routing note

The `engine.schemas` entry in data00f1 `test_ownership` is reconciled by CODEORG09 (see its dated routing note). Deliverable 6 verifies it and does not reconcile it a second time. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T12:09:03Z — coordinator routing note (D-CODEORG03A-2)

engine/semantics/sem00f/journey.py:887 parses constant pointer indexes with `isdigit`, a pointer walk outside the codec. When this ticket moves the review journey, use engine.codec.json_pointer, or justify keeping the walk alongside the already-kept `journey._locate` in this ticket's ADR. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T16:18:28Z — coordinator routing note (CODEORG04 review)

tests/architecture/test_dependency_rules.py (around lines 1403-1415) asserts that the pending removed-edges set is non-empty. Once this ticket lands the last pending rows, that assertion fails by itself. Replace it here with an assertion that matches the post-landing state, for example that no removed edge recurs, and keep a seeded control. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T02:37:57Z — coordinator routing note (CODEORG09 review and audit)

engine/checkout.py's docstring says repository_root() is "the one way" to locate docs/ and frontend/dist, but sem00f/source.py, data00f1/sources.py and the admin modules still count parents[3]. Outside a checkout, engine.schemas refuses while those modules read `<site>/docs`. When this ticket moves the review journey and contract cases, adopt repository_root() for every repository-relative read it moves. Correct the docstring once all adopters have landed, or state which ticket remains (CODEORG10B, CODEORG12A). Harness: claude-code/claude-opus-5-5/coordinator.
