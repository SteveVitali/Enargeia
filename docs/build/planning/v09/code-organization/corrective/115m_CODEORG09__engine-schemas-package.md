# CODEORG09 — engine.schemas: one registry and one validator

- **Sequence:** 115m · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg08
- **Branch:** stevenvitali/enargeia-v09-codeorg09
- **PR base:** stevenvitali/enargeia-v09-codeorg08 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG08
- **Run:** `implement-spec spec=docs/tickets/115m_CODEORG09__engine-schemas-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. inputs ≈ 110 KB source + ≈ 150 KB tests read selectively ≈ 70k tokens; edits ≈ 1,800 lines. Estimated complete run ≈ 210k tokens.

## Goal

Replace the ticket-split schema registry (`data00j0` + `data00f0`) with `engine/schemas`: pinned schema documents, one ordered selection table, one registry accessor, shape checks and the one JSON Schema validator; add the single checkout locator.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/data/data00j0/` and `engine/data/data00f0/{__init__,registry,selections,sources,validator}.py`; imports of these from `engine/data/data00f1`, `engine/semantics/sem00f`, `engine/admin/admin01a1/accounts.py`; `tests/engine/data/data00j0/` and the validator/registry tests of `tests/engine/data/data00f0/` (`test_validator.py`, `test_registry.py`, `test_companion.py` and validator parts of round files — read imports and fixtures; regrouping is CODEORG11).
- Slice reports: app-src APP-01/-03/-04/-05/-09/-11/-12/-20/-24/-27 and §6; app-tests §6 (identity assertions, patch targets). ADR-017–021, ADR-026–030.

## In scope — deliverables

1. `engine/schemas/`: `documents.py` (all pinned schema documents incl. D202; one constant per pin), `selections.py` (one ordered table: today's 114 then 66 rows, provenance values `DATA00J0`/`DATA00F0` kept in a field named for provenance), `registry.py` (`schema_registry()` builds the complete registered set once; `extend` keeps refusing re-registration), `shape.py` (public keyword vocabulary shared with the validator), `validator.py` (`schema_validator()`; `ValidationIssue`, `json_instance`, `InstanceError` unchanged; jsonschema private-API use isolated in one documented section; ContextVar renamed by meaning).
2. One locked-singleton helper with one documented test reset seam per singleton, replacing `_reset_for_tests` copies; `schema_validator().registry is schema_registry()` holds.
3. `engine/checkout.py`: `repository_root()` found by a marker, not by `parents[N]`; `documents.py` uses it (support mode stays checkout-only).
4. The data00f0 package keeps only the case harness until CODEORG10 (its `__init__` no longer re-exports validator symbols; removed edge in module-map.json); consumers (data00f1, sem00f, admin) import `engine.schemas`.
5. Tests: registry/validator/document tests → `tests/engine/schemas/`; tests that asserted the 114/66 split assert the same exact inventory as the two provenance slices of the one table against the same pinned packet companions.

## Out of scope

- Changing validation results, refusals, digests or selection bodies; the regex-dialect alignment (D-CODEORG01-2).
- Moving the case harness, corpus or review journey (CODEORG10).
- Regrouping round-named tests (CODEORG11).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG09 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Every validator result, issue location and refusal equal before/after on the full C202 case run and the meta-schema/ref-agreement checks (D-DATA00J0-2 evidence re-run).
- The 180 selections equal both packet companions; registry entries equal (by value) to the old J0/F0 entries.
- Patch targets in tests (`registry._BUILD`, validator internals) moved and shown to intercept.
- Checkout-only check: the moved entry points run from the checkout layout (named in the tests below); no standalone-wheel support is added.

## Acceptance criteria

- [ ] **AC1** — `engine/data/data00j0/` is gone; the validator, registry and documents live in `engine/schemas/`; `check_review.py landed --ticket CODEORG09` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — One registry accessor and one validator; identity of the singletons preserved; results byte-equal on the full case run. *(deterministic · layer: fixture-verified)*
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

- Owned decisions come from CODEORG01 (ADR-069, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-15 (minor, accept), APP-01 (major, accept), APP-02 (major, accept), APP-03 (major, adapt), APP-04 (major, accept), APP-05 (major, adapt), APP-09 (minor, accept), APP-11 (minor, accept), APP-12 (minor, accept), APP-20 (minor, adapt), APP-24 (minor, adapt), APP-27 (minor, accept), APP-TESTS-04 (major, adapt).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 … CODEORG14 → ADMIN01A2.
