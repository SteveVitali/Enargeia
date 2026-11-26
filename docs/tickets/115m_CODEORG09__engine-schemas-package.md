# CODEORG09 — engine.schemas: one registry, one validator, pinned documents

- **Sequence:** 115m · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg08
- **Branch:** stevenvitali/enargeia-v09-codeorg09
- **PR base:** stevenvitali/enargeia-v09-codeorg08 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG08
- **Run:** `implement-spec spec=docs/tickets/115m_CODEORG09__engine-schemas-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 586 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 301 KB (data00j0 51 KB, data00f0 registry/selections/sources/validator 90 KB, consumer imports 5 KB, tests read selectively ≈ 100 KB, ADR-017/019/021/026–030 Decision sections ≈ 35 KB, slices 20 KB) ≈ 167k tokens at 3.5 bytes/token; edits ≈ 900 rewritten lines ≈ 11k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 251k tokens. Estimate at the limit (≈ 250k) after the fixed reading was re-measured (ADR-071 §3): the coordinator's measured preflight admits it or splits it by a reviewed scoped extend before dispatch; no seam is pre-decided here.

PR-Identity: CODEORG09

## Goal

Replace the ticket-split schema registry (`data00j0` + `data00f0`) with `engine/schemas`: pinned schema documents, one ordered selection table, one registry accessor, shape checks and the one JSON Schema validator; add the single checkout locator; give the D201 contracts digest its one owner.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/data/data00j0/` and `engine/data/data00f0/{__init__,registry,selections,sources,validator}.py`; imports of these from `engine/data/data00f1`, `engine/semantics/sem00f`, `engine/admin/admin01a1/accounts.py`; `engine/database/storage/artifacts.py` (the D201 constant only); `tests/engine/data/data00j0/` and the validator/registry tests of `tests/engine/data/data00f0/` (`test_validator.py`, `test_registry.py`, `test_companion.py` and validator parts of round files — read imports and fixtures; regrouping is CODEORG11A).
- Slice reports: app-src APP-01/-03/-04/-05/-09/-11/-12/-20/-24 and §6; foundation-src FOUNDATION-SRC-15/-21; app-tests §6 (identity assertions, patch targets). Decision sections of ADR-017, ADR-019, ADR-021 and ADR-026–030 (the ADRs this code cites).

## In scope — deliverables

1. `engine/schemas/`: `documents.py` (all pinned schema documents incl. D202; one constant per pin), `selections.py` (one ordered table: today's 114 then 66 rows, provenance values `DATA00J0`/`DATA00F0` kept in a field named for provenance), `registry.py` (`schema_registry()` builds the complete registered set once; `extend` keeps refusing re-registration), `shape.py` (public keyword vocabulary shared with the validator), `validator.py` (`schema_validator()`; `ValidationIssue`, `json_instance`, `InstanceError` unchanged; jsonschema private-API use isolated in one documented section; ContextVar renamed by meaning). `__all__` in the package root, one import path per symbol (FOUNDATION-SRC-21).
2. One locked-singleton helper with one documented test reset seam per singleton, replacing `_reset_for_tests` copies; `schema_validator().registry is schema_registry()` holds.
3. `engine/checkout.py`: `repository_root()` found by a marker, not by `parents[N]`; `documents.py` uses it (support mode stays checkout-only).
4. The D201 contracts digest has one owner, `engine.codec.conformance.D201_CONTRACTS_SHA256` (ADR-070 §6): `engine.schemas.documents` and `engine.database.storage.artifacts` import it instead of repeating the literal; the SQL-embedded copy stays (pinned SQL text).
5. The data00f0 package keeps only the case harness until CODEORG10A: its `__init__` stops re-exporting validator, registry, selection and document symbols, and every consumer (data00f1, sem00f, admin, tests) imports `engine.schemas`. The package, its `__init__` and its remaining re-export edges are CODEORG10A's to delete (module-map rows `engine.data.data00f0` and the `removed_edges` name CODEORG10A); `engine/data/__init__.py` stays until CODEORG10B.
6. Tests: registry/validator/document tests → `tests/engine/schemas/` (`test_validator.py` moved; the data00f0 `test_registry.py` and `test_companion.py` merged into the data00j0 files of the same name); tests that asserted the 114/66 split assert the same exact inventory as the two provenance slices of the one table against the same pinned packet companions.

## Out of scope

- Changing validation results, refusals, digests or selection bodies; the regex-dialect alignment (D-CODEORG01-2).
- Moving the case harness, corpus or review journey, or deleting `engine/data` (CODEORG10A/10B).
- Regrouping round-named tests (CODEORG11A).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG09 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Every validator result, issue location and refusal equal before/after on the full C202 case run and the meta-schema/ref-agreement checks (D-DATA00J0-2 evidence re-run).
- The 180 selections equal both packet companions; registry entries equal (by value) to the old J0/F0 entries.
- Patch targets in tests (`registry._BUILD`, validator internals) moved and shown to intercept.
- Checkout-only check: `schema_registry()` and `schema_validator()` load their documents from the checkout layout through `engine.checkout.repository_root()` (new `tests/engine/schemas/test_checkout.py`, which also shows a seeded wrong marker fails); no standalone-wheel support is added.

## Acceptance criteria

- [ ] **AC1** — `engine/data/data00j0/` is gone; the validator, registry and documents live in `engine/schemas/`; `check_review.py landed --ticket CODEORG09` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — One registry accessor, one validator and one D201 digest constant; identity of the singletons preserved; results byte-equal on the full case run. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — No `parents[N]` lookup remains in `engine/schemas`; full suites pass with no lost test. *(deterministic · layer: engineered)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-15 (minor, accept), FOUNDATION-SRC-21 (minor, accept), APP-01 (major, accept), APP-02 (major, accept), APP-03 (major, adapt), APP-04 (major, accept), APP-05 (major, adapt), APP-09 (minor, accept), APP-11 (minor, accept), APP-12 (minor, accept), APP-20 (minor, adapt), APP-24 (minor, adapt), APP-TESTS-04 (major, adapt).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T06:27:26Z — coordinator routing: data00f1 ownership guard

This ticket owns the `tests/engine/data/data00f1/test_ownership.py` reconciliation. Renaming `engine.data.data00j0` into `engine.schemas` rewrites the `FORBIDDEN_IMPORTS` entry `engine.data.data00j0` to an `engine.schemas` name. In the same ticket, deliverable 5 makes data00f1 import `engine.schemas`, so the unchanged guard would fail this ticket's own full suite. Narrow the entry to what it originally forbade, a second registry: forbid every `engine.schemas` submodule and allow the public package root. Show it is removal-sensitive (a seeded submodule import fails; the root import passes), and record the reconciliation in this ticket's ADR or run ledger. CODEORG10A deliverable 6 then only verifies that this guard still stands. Harness: claude-code/claude-opus-5-5/coordinator.

