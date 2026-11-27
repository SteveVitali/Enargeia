# CODEORG14 — Browser test architecture

- **Sequence:** 115r · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg13b
- **Branch:** stevenvitali/enargeia-v09-codeorg14
- **PR base:** stevenvitali/enargeia-v09-codeorg13b while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG13B
- **Run:** `implement-spec spec=docs/tickets/115r_CODEORG14__browser-test-architecture.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 453 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 168 KB (browser specs and helpers 105 KB, test server 8 KB, ADR-063–068 40 KB, slices 15 KB) ≈ 129k tokens at 3.5 bytes/token; edits ≈ 1,800 rewritten lines ≈ 22k; verification output ≈ 30k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 225k tokens.

PR-Identity: CODEORG14

## Goal

Turn the one 905-line Playwright journey into focused feature specs over a signed-in-owner fixture, give registration observation and CDP plumbing one owner each, type the test-server protocol, and close D-REPAIR01D-2.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `frontend/tests/browser/` (after CODEORG13A: `shell.spec.ts`, `response-body.spec.ts`, the six support helpers) and `tests/support/workbench_server.py`.
- Slice report app-tests APP-TESTS-08/-09/-10/-13/-18/-21 and §6; ADR-063–068 (cited by these specs); `docs/tickets/DEFERRALS.md` D-REPAIR01D-2 (items 1–5).

## In scope — deliverables

1. Specs by feature, each starting from a `test.extend` signed-in-owner fixture: `account-lifecycle.spec.ts`; `registration-status.spec.ts` (the seven presentation cases moved from the helper into the spec); `poll-refresh-races.spec.ts` (incl. the previous-document race); `session-end.spec.ts` (session end and step-up); `layout-accessibility.spec.ts` (layout, accessibility and bundle budget); `no-js-fallback.spec.ts`; the cross-browser holder journeys kept as small end-to-end tests in `holder-journeys.spec.ts`. `shell.spec.ts` is gone. Every assertion and its ordering preconditions (ADR-065/067 quiescence) preserved.
2. `support/registration.ts` (the registration-GET predicate, read tracker, hidden-document control as an explicit state machine, reload selection; it absorbs `registration-quiescence.ts` and `reload-registration.ts`), `support/cdp.ts` (session/frame/drain/loader-ID binding), `support/response-body/` split into streamed and paused strategies (replacing `response-body.ts`); helper files named after their exports; `accountFlows` and route constants.
3. A typed TS union for the server protocol mirrored by a Python enum in `tests/support/workbench_server.py`.
4. D-REPAIR01D-2, all five gaps: (1) acceptance restricted to an observed page-side EOF or an explicit single-value-JSON caller contract; (2) the test server sends `Content-Length` (or the framing limit is recorded with its reason); (3) removal-sensitive controls for `canceled`, `cancelled.has`, the object/array restriction, the encoding check, the loaderId binding and tracker clearing; (4) loaderIds paired by request id, not list position; (5) **done, not declined**: the streamed strategy cross-checks the captured byte count against the response's `Content-Length` and fails on a mismatch, with its own seeded-truncation control. A new ADR amends ADR-068's overstated sentence.

## Out of scope

- Any product code change.
- Weakening any timing, quiescence or body-capture assertion.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG14 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Assertion inventory: every `expect` of the old journey mapped to a new test (run ledger).
- Browser suite passes locally and in hosted CI; repeat the registration/race specs ≥ 20 times under a 4-CPU limit like ADR-068's reproduction.
- Each D-REPAIR01D-2 seeded defect (including a truncated streamed body under a correct `Content-Length`) fails its control.

## Acceptance criteria

- [ ] **AC1** — The journey is split into the feature specs above over one signed-in-owner fixture; registration, CDP and response-body helpers each have one owner; `check_review.py landed --ticket CODEORG14` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Every journey assertion survives (inventory map); the browser suite passes locally, in hosted CI and in ≥ 20 constrained repeats. *(deterministic · layer: fixture-verified)*
- [ ] **AC3** — D-REPAIR01D-2's five gaps are closed with removal-sensitive controls and the ADR-068 amendment; the row is flipped to DONE. *(deterministic · layer: engineered)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): APP-TESTS-08 (major, accept), APP-TESTS-09 (major, accept), APP-TESTS-10 (major, accept), APP-TESTS-13 (minor, accept), APP-TESTS-18 (minor, accept), APP-TESTS-21 (minor, accept), INT-02 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-27T10:55:45Z — coordinator routing note (CODEORG13B review)

(1) frontend/eslint.config.js:31-42: CODEORG13B's no-restricted-syntax rule against un-awaited subtests applies to all of tests/**/*.ts, so it would reject Playwright's `test.describe(...)` in browser specs (seeded: fails lint). When this ticket reorganizes the browser tests, scope the rule to tests/unit/** (or exempt Playwright's API), with a seeded control showing a browser-spec `test.describe` passes and an un-awaited unit `t.test()` still fails. (2) The rule's comment and ADR-099 §8 say the node:test runner "does not await" an un-awaited subtest. On Node 26.13 the parent does wait; the real hazard is that code after the call runs before the subtest finishes, so `void` is not strictly safe. Correct the wording in this ticket's ADR and reconcile it with the AGENTS note. (3) Optional: the unit tests keep "X-CSRF-Token" and "application/problem+json" as literals although capabilityRead.csrf/.problem exist. Convert them or justify. Harness: claude-code/claude-opus-5-5/coordinator.

