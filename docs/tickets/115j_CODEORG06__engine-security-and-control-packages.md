# CODEORG06 — engine.security and engine.control

- **Sequence:** 115j · **Phase:** engineering-quality · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-codeorg05b
- **Branch:** stevenvitali/enargeia-v09-codeorg06
- **PR base:** stevenvitali/enargeia-v09-codeorg05b while its PR is open; main only after its operator merge is reconciled
- **Depends on:** CODEORG05B
- **Run:** `implement-spec spec=docs/tickets/115j_CODEORG06__engine-security-and-control-packages.md`
- **Gate status:** B45 authorizes the corrective refactors; draft pending fresh Phase-4 review and coordinator admission. No human approval required.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 ceiling 700,000 complete-run tokens; actual verified window binds; coordinator preflight measures exact inputs before dispatch. Re-estimated 2026-11-26 (ADR-070 §7; fixed reading re-measured after the recheck, ADR-071 §3): reads ≈ 574 KB = fixed reading 285 KB (AGENTS, full DEFERRALS, SETUP, worker-context, manifest rules, ledger head, the engineering guides, ADR-069/070/071, this contract, the implement-spec skill) + ticket inputs 289 KB (security source 89 KB plus identity section map 20 KB, consumer imports 13 KB, security tests read selectively ≈ 90 KB, identity-only workbench tests 30 KB, ADR-008/014/066 32 KB, slices 15 KB) ≈ 164k tokens at 3.5 bytes/token; edits ≈ 1,000 rewritten lines ≈ 12k; verification output ≈ 25k; closeout ≈ 15k; review/repair margin 15%. Estimated complete run ≈ 248k tokens. Estimate at the limit (≈ 250k) after the fixed reading was re-measured (ADR-071 §3): the coordinator's measured preflight admits it or splits it by a reviewed scoped extend before dispatch; no seam is pre-decided here.

PR-Identity: CODEORG06

## Goal

Move security from `engine/foundation/fund03` to `engine/security` with responsibility-named modules, give the current-control witness its own dependency-free home `engine/control.py`, isolate the Django adapter, keep the package root free of Django, and file security tests where their code lives.

## Load (read these — do not re-read others)

- Current recovery order (AGENTS → SETUP → worker-context → full `docs/tickets/DEFERRALS.md` → ledger head), the manifest's global rules and this ticket's chain row. Read this contract again at gap analysis.
- `docs/engineering/architecture.md`, `docs/engineering/conventions.md`, `docs/engineering/migration-plan.md`, `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md`, `docs/adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md`, and the rows of `docs/engineering/review/module-map.json` and `findings.json` whose `ticket`/`landing` names this ticket.
- All of `engine/foundation/fund03/` except `identity.py` bodies (read its imports, `_mint`/`SafeFailure` sites and section map); `engine/foundation/fund04/evaluate.py:30-40,640-670`; `engine/database/isolation.py` imports; `engine/admin/admin01a1/{settings,reader,accounts,routes,runtime,urls}.py` imports; `tests/engine/foundation/fund03/` (conftest, browser, authorization, catalog, services, threat coverage; identity tests' imports only); the admin tests that exercise only the identity authority (`test_acknowledgement_representation.py`, `test_owner_eligibility.py:327-610`, `test_mount.py:418-512`) and `fund03/test_repair01d_decisions.py:229-256`.
- Slice reports: foundation-src FOUNDATION-SRC-01/-05/-07/-09/-11/-21/-22/-27/-28/-29/-32 and §6; foundation-tests FOUNDATION-TESTS-08/-15/-21; app-tests APP-TESTS-03. ADR-008, ADR-014 and ADR-066 (the ADRs this code cites).

## In scope — deliverables

1. `engine/security/` per module-map.json: `permissions.py`, `limits.py`, `context.py`, `authorization.py`, `identity.py` (moved whole to `engine/security/identity.py`; CODEORG07 replaces it with the `identity/` package), `tokens.py`, `passwords.py`, `service_credentials.py`, `browser.py` (transport policy) and `middleware.py` (Django `BrowserSecurityMiddleware`, `DJANGO_SECURITY_SETTINGS` and the private Django CSRF API use, with the ADR-008 pin note).
2. A light package root (ADR-070 §3): `engine/security/__init__.py` imports only Django-free modules eagerly and exposes the identity names through a module-level `__getattr__` listed in `__all__`; it never imports `middleware` or `passwords`. One import path per symbol (FOUNDATION-SRC-21).
3. `engine/control.py` holds `CurrentControl` and `CONTROL_UNAVAILABLE` (the same objects as `UNAVAILABLE_UNTIL_OPS01`, which is renamed everywhere, including the identity default argument); `fund04` imports `engine.control`, not security.
4. `context_problem` exported; the mint seal stays one object in `engine.security.context`, imported only within `engine.security`.
5. Dotted strings updated: workbench settings and the security test conftest name `engine.security.middleware.BrowserSecurityMiddleware`.
6. The three runtime-function lists (`SERVICE_ROLES`, `CAPABILITIES`, `RUNTIME_FUNCTIONS`) checked equal by a test (or derived from one).
7. Tests → `tests/engine/security/` (identity tests moved as files; regrouping in CODEORG07); identity-only admin tests (`test_acknowledgement_representation.py` as a file, the other ranges as tests) and the reader `_current` test move to their owners' test directories; threat coverage driven by a registered `threat` marker over collected items instead of grepping `def test_` lines; packet loading in fixtures.

## Out of scope

- Splitting `identity.py` (CODEORG07).
- Moving HTTP status mapping out of `SafeFailure`/`Decision` (rejected half of FOUNDATION-SRC-07).
- Any change to permissions, refusal codes, transport decisions or Django settings values.
- Everything another CODEORG ticket owns (see `docs/engineering/migration-plan.md`); functional redesign; new codec/registry/validator/evaluator/fixture owners; dependency upgrades.

## Tests to write and run

- Before changing anything, record in the run ledger: `make lint`; `make test` (PostgreSQL via Docker, never skipped); the collected test inventory (`uv run pytest --collect-only -q | sort`, frontend runner counts); SHA-256 of every resource this ticket moves; `python docs/engineering/review/check_review.py map` (PASS). After: the same suites green; `python docs/engineering/review/check_review.py landed --ticket CODEORG06 --rev HEAD` PASS; collected tests equal the before list except the renames in a committed old→new test-id map with no test lost; moved resources byte-identical; every guard this ticket touches shown to fail on a seeded violation in a scratch copy (removal-sensitive) and then pass; every listed patch target shown to still intercept; from the original checkout with `UV_PROJECT_ENVIRONMENT` unset, `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original checkout's `engine/__init__.py`; CI read on the actual pushed SHA with `ci-boundary.sh --pr <n> --stack`, compared with the provider head and the run's `headSha`.
- Security, browser-transport and isolation suites pass unchanged in intent; `Decision.sealed`, `is_minted`, `services._AUTHENTICATED` and `CONTROL_UNAVAILABLE` identity checks pass.
- No Django on the installer and policy paths, checked in a **child process** (the suite configures Django globally since CODEORG02, so an in-process check cannot fail): `subprocess.run([sys.executable, "-c", ...])` imports `engine.database` and its four installers, `engine.foundation.fund04` (the policy evaluator, still at its old path), `engine.control` and `engine.codec`, then asserts `"django" not in sys.modules`; a seeded eager `import engine.security.middleware` in the package root makes it fail.
- Threat-coverage test fails on a seeded unmarked threat id.
- Wheel-owned check: `uv build --wheel`, install with `--no-deps` into a fresh venv outside the checkout, expose the locked dependencies (as `docs/engineering/review/baseline-support.json` records), and run the renamed equivalent of `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; the moved packages give the same results as the baseline.

## Acceptance criteria

- [ ] **AC1** — `engine/foundation/fund03/` is gone; `engine/security/` and `engine/control.py` exist; `check_review.py landed --ticket CODEORG06` passes; no use_policy→security edge remains. *(deterministic · layer: engineered)*
- [ ] **AC2** — Seals and sentinels are single objects; importing the installers or the policy evaluator does not load Django (child-process test with its seeded control). *(deterministic · layer: engineered)*
- [ ] **AC3** — All security, browser and workbench suites pass with no lost test; misfiled identity tests live under security. *(deterministic · layer: fixture-verified)*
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
- Findings landed here (all or part, per each finding's `decision` in `docs/engineering/review/findings.json`): FOUNDATION-SRC-01 (major, accept), FOUNDATION-SRC-05 (major, accept), FOUNDATION-SRC-07 (major, adapt), FOUNDATION-SRC-09 (major, accept), FOUNDATION-SRC-11 (minor, accept), FOUNDATION-SRC-21 (minor, accept), FOUNDATION-SRC-22 (minor, accept), FOUNDATION-SRC-27 (minor, adapt), FOUNDATION-SRC-28 (minor, accept), FOUNDATION-SRC-29 (minor, adapt), FOUNDATION-SRC-32 (minor, accept), FOUNDATION-TESTS-01 (major, accept), FOUNDATION-TESTS-08 (minor, accept), FOUNDATION-TESTS-15 (minor, accept), FOUNDATION-TESTS-21 (minor, accept), APP-TESTS-03 (major, accept).
- Forks from the previous corrective ticket's branch; the chain is CODEORG01 → CODEORG02 → CODEORG03A → CODEORG03B → CODEORG04 → CODEORG05A → CODEORG05B → CODEORG06 → CODEORG07 → CODEORG08 → CODEORG09 → CODEORG10A → CODEORG10B → CODEORG11A → CODEORG11B → CODEORG12A → CODEORG12B → CODEORG13A → CODEORG13B → CODEORG14 → ADMIN01A2.

## 2026-11-26T06:27:26Z — coordinator admission

Admitted to the chain. A grouped independent review at 5c9df418 covered the whole CODEORG01 deliverable and the Phase-4 review of the corrective contracts. After the repair round, a fresh recheck at ab1f8844 admitted the set with minor fixes. CODEORG10A/10B and the checker changes were added after that recheck, so a focused fresh recheck at 96bd26b6 admitted them with minor fixes. The coordinator verified the final minor fixes at b9e3a6df (controls fail when their checks are removed; the all-rows control covers 287 rows). This note supersedes the "draft pending fresh Phase-4 review and coordinator admission" wording in the Gate status line above. Dispatch still requires the predecessor's verified close and exact-head CI. Preflight the size against the actual window; stop and hand back rather than compact. Harness: claude-code/claude-opus-5-5/coordinator.

