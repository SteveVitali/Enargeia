# CODEORG03A — engine.codec: canonical JSON, digests, refs, JSON pointer and pinned loading

- **Sequence:** 115g · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg02
- **Branch:** stevenvitali/enargeia-v09-codeorg03a
- **PR base:** stevenvitali/enargeia-v09-codeorg02 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG02
- **Run:** `implement-spec spec=docs/tickets/115g_CODEORG03A__engine-codec-package.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 498 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 213 KB (codec 76 KB, pointer/loader copies and consumers 40 KB, codec test imports and pointer tests 40 KB, ADR-007/022–025 Decision sections 47 KB, slices 10 KB) ≈ 142k tokens at 3.5 bytes/token; edits ≈ 500 rewritten lines ≈ 6k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 216k tokens.

PR-Identity: CODEORG03A

## Goal

Move the codec from `engine/foundation/fund02` to `engine/codec` with responsibility-named modules, and make it the single owner of the RFC 6901 JSON pointer, typed exact comparison and pinned-document loading that today exist in three to four copies. Test files move as they are; CODEORG03B regroups them.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/foundation/fund02/`; `engine/data/data00j0/pointer.py`; the pointer/typed-comparison/loader copies at `engine/data/data00f1/sources.py:87-194`, `engine/semantics/sem00f/source.py:92-195`, `engine/data/data00j0/sources.py:129-158`, `engine/admin/admin01a1/catalog.py:34-38`, `account_contract.py:48-52`, `engine/data/data00f0/validator.py:605,736`.
- Imports and fixtures of `tests/engine/foundation/fund02/` (not their bodies), `tests/support/codec_guard.py`; pointer tests in `tests/engine/data/{data00j0,data00f1}` and `tests/engine/semantics/sem00f`.
- Slice reports: foundation-src FOUNDATION-SRC-14/-21/-34 and §6; app-src APP-02; app-tests APP-TESTS-22. Decision sections of ADR-007 and ADR-022–025 (the ADRs the codec code cites).

## In scope — deliverables

1. `engine/codec/` with `canonical_json.py` (cjson), `digests.py` (profiles), `refs.py`, `literals.py` (values), `producer_codecs.py`, `conformance.py` (vectors; owner of `D201_CONTRACTS_PATH`/`D201_CONTRACTS_SHA256`) and new `pinned.py` (`load_pinned_json(data, sha256, name)` with a typed `PinnedSourceError`, from `conformance.load_source`) and `json_pointer.py`. Public API in `engine/codec/__init__.py` with `__all__`; one import path per symbol (FOUNDATION-SRC-21).
2. `json_pointer.py` is the union of today's copies and preserves every consumer's results **and exception types**. The behavioural differences stay as explicit parameters, each tested: data00j0's `value_problems(..., key_order=)`, data00f1/sem00f's `typed_problems(..., unordered=)`, leading-zero and `~` escape handling, float refusal. Each copy's own `PointerError` class stays the exception its consumers see: the codec defines the base `PointerError`, and a consumer whose callers catch its former class keeps that class as a subclass (or passes it as the raised type), so no `except` clause and no asserted type changes. A per-consumer differential test asserts equal results, equal exception type and equal message on the union of the old copies' cases.
3. Every consumer moves to the new paths in this ticket: data00j0, data00f0, data00f1, sem00f, admin01a1, fund04 (still at their old paths), the codec guard allowlist table, AGENTS (dated note). The local copies in data00f1/sem00f/data00j0 and the admin `load_source` callers use `engine.codec` (the ticket-import ban that forced the copies is replaced by the dependency rules); a deliberate independent test oracle, if kept, stays in tests with a differential test that says so.
4. `tests/engine/foundation/fund02/` moves to `tests/engine/codec/` unchanged except imports; new `tests/engine/codec/test_json_pointer.py` covers every behaviour of every former copy (leading zeros, `~` escapes, float refusal, `key_order`, `unordered`).

## Out of scope

- Changing any codec, profile, digest, ref or bound behaviour (D-FUND02-2, D-REPAIR01B-3 stay with their owners).
- Regrouping the round-named codec tests (CODEORG03B).
- Moving data/semantics/admin packages (CODEORG09/10/12A).
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG03A --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- All codec vectors (`conformance`), the 14 profiles and every bound test pass unchanged in intent.
- Wheel-owned check: `uv build --wheel`, install with `--no-deps` into a fresh venv outside the checkout, expose the locked dependencies (as `docs/engineering/review/baseline-support.json` records), and run the renamed equivalent of `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; the moved packages give the same results as the baseline.

## Acceptance criteria

- [ ] **AC1** — `engine/foundation/fund02/` no longer exists; `engine/codec/` has the modules above and `check_review.py landed --ticket CODEORG03A` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Exactly one JSON pointer/typed comparison and one pinned loader exist in `engine/`; every consumer's results and exception types are unchanged (differential tests); the codec sole-owner guard and dependency-rules test pass and fail on seeded copies. *(deterministic · layer: engineered)*
- [ ] **AC3** — Codec vectors, digests and the D201 conformance oracle are byte-identical before/after; wheel probe unchanged. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-01 (major, accept), FOUNDATION-SRC-14 (minor, accept), FOUNDATION-SRC-21 (minor, accept), APP-02 (major, accept), FOUNDATION-TESTS-01 (major, accept), APP-TESTS-22 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

