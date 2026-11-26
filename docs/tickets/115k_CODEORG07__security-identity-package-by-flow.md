# CODEORG07 — engine.security.identity by flow

- **Sequence:** 115k · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg06
- **Branch:** stevenvitali/enargeia-v09-codeorg07
- **PR base:** stevenvitali/enargeia-v09-codeorg06 while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG06
- **Run:** `implement-spec spec=docs/tickets/115k_CODEORG07__security-identity-package-by-flow.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 508 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 223 KB (identity 74 KB, context/tokens/passwords 25 KB, identity tests 83 KB, workbench patch sites 10 KB, ADR-008 (identity sections)/066 21 KB, slices 10 KB) ≈ 145k tokens at 3.5 bytes/token; edits ≈ 2,500 rewritten lines ≈ 30k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 247k tokens. Estimate near the limit: if the preflight measures more, split at the seam production split | identity test regrouping.

PR-Identity: CODEORG07

## Goal

Replace the 1,653-line `engine/security/identity.py` with an `engine/security/identity/` package whose modules follow the account flows, behind the same `IdentityAuthority` façade, one store interface and one lock, and regroup the identity tests by flow.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/security/identity.py`, `context.py`, `tokens.py`, `passwords.py`; all identity tests under `tests/engine/security/` and the workbench tests that patch identity internals (`test_owner_eligibility.py:42,78`, `browser_fixture.py:18`).
- Slice report foundation-src FOUNDATION-SRC-06/-30 and §6; foundation-tests FOUNDATION-TESTS-02 (repair01d)/-07/-17. ADR-008 (identity sections), ADR-066. D-FUND03-2 (durable store later; do not pre-empt it).

## In scope — deliverables

1. `engine/security/identity/`: `__init__.py` (declares `__all__` with `IdentityAuthority`, `Delivery`, `Grant`, `SafeFailure`, … and resolves them lazily through a module-level `__getattr__`, PEP 562, importing nothing that imports `engine.security.passwords`; the public API and its import path are unchanged, ADR-071 §4), `authority.py` (the `IdentityAuthority` façade composed from the flow modules), `store.py` (the store interface and the in-process store: private rows, the lock, rate windows, record readers; the threat model of the `vars()`/`type() is` re-validation stated once; it imports no flow module, no `passwords`, no `middleware` and no Django, and keeps password hashes as values), and one module per flow: `signup.py` (signup and mailbox verification incl. public-wire adapters), `sessions.py` (login, authenticate, logout, revoke), `api_keys.py`, `account_actions.py` (incl. suspend), `recovery.py` (reset and compromise recovery), `email_change.py`, `generations.py` (generation advance), `challenges.py`. Implementation by mixins or flow functions over the shared store; method names, private attribute names and lock semantics unchanged. The store interface is what ADMIN02 implements in `engine/database/` (ADR-070 §4), so importing it must not load Django (ADR-071 §4); this ticket adds no durable store.
2. A documented read-only inspection seam for tests (store snapshot) replacing string-named private-store reads where practical; remaining fault-injection patches name their new targets and are shown to intercept.
3. Identity tests regrouped by flow under `tests/engine/security/identity/` (at least `test_sessions.py`; the others named by flow); `test_identity.py` and `test_repair01d_decisions.py` dissolved into the flows they test (redemption interval tested once); fault ladders parametrized with ids; `stores`, `MAILBOX`/`PASSWORD` helpers in `tests/engine/security/identity/support.py`; no test module under `tests/engine/security/` imports another test module (including the workbench `test_mount` import in `test_acknowledgement_representation.py`; module-map `absent` row).

## Out of scope

- The durable store (D-FUND03-2, ADMIN02).
- Fixing unbounded rate-limit growth (D-CODEORG01-3).
- Any behaviour, message, code or timing change.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG07 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- The whole identity, authorization and workbench account suites pass unchanged in intent; a collected-assertion inventory maps every pre-split identity assertion to its new test.
- Concurrency tests (single-use under concurrent sessions, generation advance) pass repeatedly (≥ 20 runs of the concurrency subset).
- CODEORG06's child-process no-Django test also imports `engine.security.identity` and `engine.security.identity.store` and asserts `"django" not in sys.modules`; a seeded eager `from .authority import IdentityAuthority` in `identity/__init__.py` (or a `passwords` import in `store.py`) makes it fail (removal-sensitive), then it passes.

## Acceptance criteria

- [ ] **AC1** — `engine/security/identity/` exists with the flow modules and `engine/security/identity.py` is gone; no module mixes storage rows with wire shaping; `IdentityAuthority`'s public API and import path are unchanged; `engine.security.identity.store` imports without Django (child-process test); `check_review.py landed --ticket CODEORG07` passes. *(deterministic · layer: engineered)*
- [ ] **AC2** — Every identity assertion survives (inventory map); patch targets still intercept. *(deterministic · layer: fixture-verified)*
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

- Owned decisions come from CODEORG01 (ADR-069, ADR-070, ADR-071, conventions.md); a deviation needs a new ADR. Re-confirm every path:line anchor at build time (anchors are at `df428f29`).
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-06 (major, accept), FOUNDATION-SRC-30 (minor, adapt), FOUNDATION-SRC-34 (minor, accept), FOUNDATION-TESTS-02 (major, accept), FOUNDATION-TESTS-07 (major, adapt), FOUNDATION-TESTS-17 (minor, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-26T20:11:31Z — coordinator routing note (CODEORG06 review)

tests/engine/security/test_single_objects.py (lines 34-42) scans only the engine modules already loaded in the test process, so its seal check depends on load order. A seeded `from engine.security.context import _MINT` in an unloaded module passed when the test ran alone; the internal-import rule caught it separately. When this ticket splits identity and works in the security tests, make the scan import every engine module first (pkgutil.walk_packages over engine), and keep a seeded leak control that fails when the test runs alone. Harness: claude-code/claude-opus-5-5/coordinator.
