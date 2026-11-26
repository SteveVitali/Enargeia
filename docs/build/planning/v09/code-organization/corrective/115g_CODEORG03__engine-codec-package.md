# CODEORG03 — engine.codec: canonical JSON, digests, refs, JSON pointer and pinned loading

- **Sequence:** 115g · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg02
- **Branch:** stevenvitali/enargeia-v09-codeorg03
- **PR base:** stevenvitali/enargeia-v09-codeorg02 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG02
- **Run:** `implement-spec spec=docs/tickets/115g_CODEORG03__engine-codec-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. inputs ≈ 76 KB source + 143 KB tests + ≈ 40 KB copies/consumers ≈ 75k tokens; edits ≈ 2,500 lines (mostly moved tests). Estimated complete run ≈ 210k tokens.

## Goal

Move the codec from `engine/foundation/fund02` to `engine/codec` with responsibility-named modules, make it the single owner of the RFC 6901 JSON pointer, typed exact comparison and pinned-document loading that today exist in three to four copies, and regroup its review-round test files by behaviour.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/foundation/fund02/`; `engine/data/data00j0/pointer.py`; the pointer/typed-comparison/loader copies at `engine/data/data00f1/sources.py:87-194`, `engine/semantics/sem00f/source.py:92-195`, `engine/data/data00j0/sources.py:129-158`, `engine/admin/admin01a1/catalog.py:34-38`, `account_contract.py:48-52`, `engine/data/data00f0/validator.py:605,736`.
- All of `tests/engine/foundation/fund02/` and `tests/support/codec_guard.py`; pointer tests in `tests/engine/data/{data00j0,data00f1}` and `tests/engine/semantics/sem00f`.
- Slice reports: foundation-src FOUNDATION-SRC-14/-15/-34 and §6; app-src APP-02; foundation-tests FOUNDATION-TESTS-02/-08/-13/-16/-17/-21; app-tests APP-TESTS-22. ADR-007, ADR-022–025.

## In scope — deliverables

1. `engine/codec/` with `canonical_json.py` (cjson), `digests.py` (profiles), `refs.py`, `literals.py` (values), `producer_codecs.py`, `conformance.py` (vectors) and new `pinned.py` (`load_pinned_json(data, sha256, name)` with a typed `PinnedSourceError`, from `conformance.load_source`) and `json_pointer.py` (resolve, escape, exact/plain typed comparison; the union of today's behaviours, with the differences between the copies resolved explicitly and tested). Public API in `engine/codec/__init__.py`; one import path per symbol.
2. Every consumer moves to the new paths in this ticket: data00j0, data00f0, data00f1, sem00f, admin01a1, fund04 (still at their old paths), the codec guard allowlist table, AGENTS (dated note).
3. The local copies in data00f1/sem00f/data00j0 and the admin `load_source` callers use `engine.codec` (the ticket-import ban that forced the copies is replaced by the dependency rules); a deliberate independent test oracle, if kept, stays in tests with a differential test that says so.
4. `tests/engine/foundation/fund02/` → `tests/engine/codec/`, regrouped by behaviour: e.g. `test_canonical_json_bounds.py`, `test_adversarial_inputs.py`, `test_fixture_identity_subject.py`, `test_digest_allowlist.py`, `test_json_pointer.py`; `EVADING_SHAPES` parametrized once; the tautology at `test_recheck.py:135-142` replaced by an assertion that can fail; source-text greps replaced by AST checks; the sem00f/data parts of `test_e1_repairs.py` move to those areas' test directories; storage-seam test renamed by behaviour.

## Out of scope

- Changing any codec, profile, digest, ref or bound behaviour (D-FUND02-2, D-REPAIR01B-3 stay with their owners).
- Moving data/semantics/admin packages (CODEORG09/10/12).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG03 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- All codec vectors (`conformance`), the 14 profiles and every bound test pass unchanged in intent; a collected-assertion inventory of the four round-named files before the move maps each assertion to its new test.
- The JSON pointer suite covers every behaviour any former copy had (leading zeros, `~` escapes, float refusal, `key_order`, `unordered`), with the old-copy differential documented.
- Wheel-owned check: `uv build --wheel`, install with `--no-deps` into a fresh venv outside the checkout, expose the locked dependencies (as `docs/engineering/review/baseline-support.json` records), and run the renamed equivalent of `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; the moved packages give the same results as the baseline.

## Acceptance criteria

- [ ] **AC1** — `engine/foundation/fund02/` no longer exists; `engine/codec/` has the modules above and `check_review.py landed --ticket CODEORG03` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Exactly one JSON pointer/typed comparison and one pinned loader exist in `engine/`; the codec sole-owner guard and dependency-rules test pass and fail on seeded copies. *(deterministic · layer: engineered)*
- [ ] **AC3** — No codec test file is named after a review round; every original assertion is present (inventory map in the run ledger). *(deterministic · layer: engineered)*
- [ ] **AC4** — Codec vectors, digests and the D201 conformance oracle are byte-identical before/after; wheel probe unchanged. *(deterministic · layer: engineered)*
- [ ] **AC5** — verification green; every new automated check has a removal-sensitive control; B45 and this ticket's ACs stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; architecture.md current-layout section and AGENTS.md dated note updated for what moved; run ledger, PR body, `BUILD_INDEX.md` row and `LEDGER.md` advanced; dates from the clock, PR checks read at the pushed head, no living-record pins, protected records only appended, harness in the run-ledger header. *(agentic — the universal phase-gate AC; layer: engineered)*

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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-01 (major, accept), FOUNDATION-SRC-14 (minor, accept), FOUNDATION-SRC-34 (minor, accept), APP-02 (major, accept), FOUNDATION-TESTS-01 (major, accept), FOUNDATION-TESTS-02 (major, accept), FOUNDATION-TESTS-08 (minor, accept), FOUNDATION-TESTS-13 (minor, accept), FOUNDATION-TESTS-16 (minor, accept), FOUNDATION-TESTS-17 (minor, accept), FOUNDATION-TESTS-21 (minor, accept), APP-TESTS-22 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 … CODEORG14 → ADMIN01A2.
