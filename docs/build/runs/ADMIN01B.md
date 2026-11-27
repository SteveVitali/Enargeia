# ADMIN01B — Shared HTTP command, admission, recovery and closed-kind dispatcher

Spec: docs/tickets/116_ADMIN01B__shared-http-command-admission-recovery-and-closed-kind-dispatcher.md (incl. the 2026-11-17 root notes, B42/B43 routing and the 2026-11-27T19:05:24Z dispatch note)
Base: b6e6f326 (stevenvitali/enargeia-v09-admin01b local tip = ADMIN01A2 repair head e0826ce2 + dispatch record)
Branch: admin01b-work (worktree /Users/stevenvitali/Enargeia-wt/admin01b); coordinator pushes as stevenvitali/enargeia-v09-admin01b
Config: full implement-spec, autonomous, all rigor toggles on. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-11-27T19:16:51Z
Closed: 2026-11-27T21:19:50Z
ci: pending (coordinator records at push)

## Deferrals read

Full DEFERRALS.md read at entry. Rows routed here or touched: D-REPAIR01D-F039 (owner ADMIN01B),
D-ADMIN01A1-1 (B contributes the command/receipt surfaces; stays OPEN for OPS01/FUND06/OPS02/PROOF04),
D-AMEND01-2 (grants only for a table this ticket's runtime role reads or writes), D-FUND02-2 (triggered if
the TypeScript client computes `request_fingerprint`), D-FUND04-4 and D-FUND03-1 (consumers; unchanged),
LEDGER F-018 (no access to job/outbox/evaluation_unit/origin_reference/effect_witness_binding/
reconciliation_unit), F-045 (no local Docker).

## Requirements

Owned: REQ-P2-ADMIN-0003 (one shared transport), REQ-P2-ADMIN-0005 (explicit route successors),
REQ-P2-ADMIN-0016 (durable uncertainty interaction), REQ-P2-ADMIN-0017 (version impact review).
Sole operation handlers: e201_ops_1, e201_ops_2, e201_authoring_create, e201_authoring_read,
e201_precondition_read.

## Acceptance criteria

- AC1 (engineered): exact owned typed interface and sole-writer behaviour, current-authority/version/head/effect/budget/failure invariants, usable task UI, honest disabled states.
- AC2 (fixture-verified): complete positive/adverse oracles through implemented entry points; tests fail when a decisive guard is removed.
- AC3 (staging-verified): mounted API/browser parity, keyboard, real service transactions, current-control adverse paths.
- AC4 (engineered): human/AT/source/readiness legs recorded as their named D rows.
- AC5 (agentic): green verification, removal-sensitive tests, ids stamped, D rows, ADRs, BUILD_INDEX/LEDGER, operating clauses.

## Plan

1. Django-free `engine.workbench.commands` (wire decoders over the sole codec, `http-command/1`,
   admission book, namespace ledger, receipt projection, closed dispatcher with BR-PROOF phase,
   provider interface, shared handlers) reusing `registration.current_scope` (generalised) and
   `require_operation`; Django adapter `views/commands.py`; five routes on the existing table.
2. Fail closed: no provider/owner in the shipped runtime (typed 503); positive paths against
   injected fixture providers only; no database writer, no grant (ADR-104 §3).
3. Frontend: command adapter on the one client (`WorkbenchClient.commands()`), browser
   fingerprint with refusal outside its domain, receipt/lookup/refusal/diff panels mounted on the
   meaning and operations modules; generated command wire.
4. F039: ADR-justified reload outcome plus forced pre-header-abort unit test.
5. Tests per matrix; seeded removal controls; docs (ADR-104, architecture, AGENTS, DEFERRALS).

## Test matrix

| AC / requirement | tests |
|---|---|
| HTTP preimage vector; path/body/If-Match/operation/principal collisions | test_request_shapes.py (vector, collisions); fingerprint.test.ts (vector, D201 in-domain, refusals) |
| precondition: empty collection, resource head, 404 before target, path names, permission, uninstalled owner, lifetime, binding changes, capacity | test_admission.py, test_command_submission.py |
| submit: 202 receipt, replay after checks, conflict, 428/412, budget root, owner failure → unknown, other-tenant guard, malformed/duplicate keys, closed/uninstalled kinds, uninstalled owner on replay, revocation on replay | test_command_submission.py |
| lookup: found / authoritative_absent (+ exact retry) / unknown / expired / denied / conflict, zero effects | test_outcome_lookup.py, test_namespace_ledger.py |
| cross-tenant receipt 404, CSRF, cross-origin, no-store, session loss, engine key, query params, fail-closed 503 on every route | test_command_routes_fail_closed.py |
| closed dispatch domain, BR-PROOF phases, G4 presentation | test_closed_dispatch.py |
| client: outcome_unknown on lost/aborted/unreadable/5xx, no auto resend, exact retry only on valid absence, 401 ends session, malformed receipt | commands.test.ts |
| panels: requested vs observed, no invented job, lookup wording, inert text, blocked when unconnected, closed kinds | commands/rendering.test.ts |
| mounted parity, keyboard, lost response → lookup found, axe, 320 px/200%/wide-font reflow, 44 px | command-recovery.spec.ts |
| F039 pre-header abort | client-authority.test.ts |

## Progress

- e4878586 backend protocol and mounted view; 8d3bffc7 protocol tests and catalog command bootstrap;
  7989f193 frontend adapter, fingerprint, panels, F039 test; aabc3a0b browser spec, ledger tests,
  ADR-104, duplicate-key remount fix (found by the full browser suite); 7a64f5a0 route-successor
  invariant and records; c59ef763 fresh-review repairs (3 major, 8 minor); closeout commit follows.

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| In-scope 1: typed fetch/Problem adapter | engineered | fixture-verified | met | frontend/src/api/commands.ts; commands.test.ts |
| In-scope 1: current checks (identity, control, provider, scope, exact permission) | engineered | fixture-verified | met | registration.current_scope; test_command_routes_fail_closed.py; revocation tests |
| In-scope 1: strict command identity (`http-command/1`, namespace) | fixture-verified | fixture-verified | met | fingerprint.py, ledger.py; E201 vector in Python and TS |
| In-scope 1: empty-collection precondition | fixture-verified | fixture-verified | met | test_empty_collection_bootstrap_then_command_returns_a_durable_receipt |
| In-scope 1: original-key outcome lookup (six states, zero effects) | fixture-verified | fixture-verified | met | test_outcome_lookup.py, test_namespace_ledger.py |
| In-scope 1: durable receipt/job drawer | engineered | engineered (in-process) | met-engineered(D-ADMIN01B-2) | ReceiptPanel, GET /operations/{id}; durable store deferred |
| In-scope 1: per-page history/evidence/diff, accessible states | engineered | fixture-verified | met (receipt history: D-ADMIN01B-2) | admission-binding VersionDiff; A2 components; axe/keyboard in spec |
| In-scope 2: generic dispatcher may land disabled; no arbitrary kind/SSR/CLI bypass | engineered | fixture-verified | met | dispatcher.py; test_closed_dispatch.py; D-ADMIN01B-4 |
| AC1 | engineered | engineered | met | shipped runtime 503 on all five routes; panels blocked |
| AC2 | fixture-verified | fixture-verified | met | 132 command tests; 20/20 Python + 3/3 TS seeded removals killed |
| AC3 | staging-verified | fixture-verified | met-engineered(D-ADMIN01B-1) | command-recovery.spec.ts (injected provider) |
| AC4 human/AT/source/readiness | engineered | engineered | met-engineered(D-ADMIN01A1-2, D-ADMIN01B-4) | DEFERRALS |
| AC5 universal gate | agentic | agentic | met (CI pending at coordinator push) | this ledger; BUILD_INDEX; LEDGER |
| REQ-P2-ADMIN-0003 one shared transport | engineered+fixture (staging owed) | fixture-verified | met-engineered(D-ADMIN01B-1) | same handlers for browser and API; mixed creds refused; API key D-ADMIN01B-3 |
| REQ-P2-ADMIN-0005 route successors | engineered | fixture-verified | met | test_every_mutation_names_its_own_canonical_route_and_the_one_bootstrap |
| REQ-P2-ADMIN-0016 durable uncertainty | engineered+fixture | fixture-verified | met-engineered(D-ADMIN01B-1/-2) | requested-vs-observed receipt; outcome_unknown; abort ≠ cancel |
| REQ-P2-ADMIN-0017 version impact review | engineered+fixture | fixture-verified | met (owner versions: D-ADMIN01B-4) | binding diff + acknowledgement; expired precondition unsubmittable; 412 keeps draft |
| Root note: actor/tenant only from SecurityContext (F-015/D-FUND04-4) | engineered | fixture-verified | met | test_guard_scope_of_another_tenant_is_refused |
| Root note: fingerprint in TS → conformance or ADR (D-FUND02-2) | engineered | fixture-verified | met (ADR-104 §7; row OPEN) | fingerprint.test.ts |
| Root note: grants for tables written; F-018 | engineered | n-a (no table written) | met | ADR-104 §3 |
| Root note: no placeholder budget_root_id; typed 503 until owners | engineered | fixture-verified | met | budget-root tests; fail-closed tests |
| D-REPAIR01D-F039 | engineered | fixture-verified | met (DONE) | ADR-104 §6; client-authority.test.ts |
| Out of scope: no other producer's handlers, no DB writer grants | — | — | met | registry installs nothing; no SQL/grants in diff |
| B45 layout: responsibility names, dependency rules, check_review live | engineered | engineered | met | tests/architecture pass; check_review inventory/map/live PASS |
| Operating clauses: clock, CI read, layers, no living pins, append-only, harness | agentic | agentic | met (CI: coordinator) | dates from `date -u`; DEFERRALS diff append-only + one flip |

## Evidence log

- Baseline at b6e6f326: offline 2945 passed / 533 deselected.
- Final (head before closeout, plus a docstring-only wrap): `make lint` 0 (ruff, format, mypy
  strict engine/tools/tests-support, Prettier, generated wire check, tsc, ESLint, check_review
  inventory/map/live PASS); `pytest -m "not pg"` 3077 passed / 533 deselected; frontend unit
  179/179; `make test-browser` 90/90 (new `command-recovery.spec.ts` 4 tests, 12/12 with
  `--repeat-each=3`); `test_check_review.py` 356 passed. PostgreSQL tests not run locally (F-045,
  Docker hung); none added or changed; hosted CI runs them.
- Fail-before: the wide-font 320 px pass of `command-recovery.spec.ts` failed before the
  `.command-panel` select/label width fix (offender `SELECT: KnowledgeDefinition…`), passed after;
  the full browser suite caught a duplicate React key (the inspection rendered twice on the
  operations page, `common-inspection.spec.ts:499` strict-mode violation) before the key fix.
- Removal controls on isolated copies (import identity
  `/Users/stevenvitali/Enargeia-wt/admin01b-scratch/mutants/copy/engine/__init__.py`), each single
  guard removed, named test fails: admission verify, admission binding, one admission per key,
  concrete If-Match on replay, installed owner on replay, guard tenant, budget root, owner failure →
  unknown, owner refusal release, owner-result field check, ledger fingerprint conflict, tombstone,
  tombstone bound, lookup conflict, absence needs owner reconciliation, lookup kind permission,
  receipt principal/tenant scope, authored read denial = 404, authored read control first,
  complete-readiness provider: 20/20 killed. TypeScript (copied frontend): retry fingerprint check,
  lost-response → outcome_unknown, sparse-array refusal: 3/3 killed. A redundant submission-level
  conflict pre-check survived its removal (the ledger owns the check) and was deleted.
- Fresh-context review (separate subagent, diff + contract + packet): 3 major (lookup refusal
  dropped recovery; owner refusals became permanent unknown; one admission admitted two keys) and
  8 minor (authored-read existence, lookup kind permission, replay without If-Match, owner result
  typing, unbounded tombstones, submit path parameters, TS sparse/non-plain values and unhandled
  refusal, one global admission pool) — all repaired with tests (ADR-104 §10).
- Live/mounted: headless Chromium against the loopback test server with the fixture command
  provider: panel and direct HTTP read the same receipt (same session), lost response → lookup
  found with no resend, failed lookup keeps recovery, axe clean, 44 px targets, 320 px / 200% /
  wide-font reflow. Fixture evidence only (D-ADMIN01B-1).

## Evidence report

AC1 met (engineered); AC2 met (fixture-verified); AC3 met-engineered(D-ADMIN01B-1) at
fixture-verified; AC4 met-engineered(D-ADMIN01A1-2, D-ADMIN01B-4); AC5 met pending hosted CI.
Requirement ids stamped: REQ-P2-ADMIN-0003, -0005, -0016, -0017. Deferrals: opened D-ADMIN01B-1…5,
closed D-REPAIR01D-F039; notes on D-ADMIN01A1-1/-2, D-FUND02-2, D-AMEND01-2. Deviations: ADR-104
(in-process ledger, no grant; F039 reload outcome kept; restricted browser fingerprint; receipt
ETag in the body). ci: pending (coordinator records at push).

## Repair round (2026-11-27T21:52:23Z, ADR-105)

Scope: bounded repair of draft PR #59 at pushed head b053c716 after two independent passes
(contract review and adversarial audit). Worktree /Users/stevenvitali/Enargeia-wt/admin01b-fix,
branch admin01b-fix from origin/stevenvitali/enargeia-v09-admin01b. No status, CURRENT STATE or
PHASE LOG change; ADR-103/ADR-104 are pushed and unchanged, amended by ADR-105.

| finding | outcome | evidence |
|---|---|---|
| M1 known-key decided outside the lock (admission/guard/budget bypass) | repaired: `reserve(create=False)` then create only after the new-key checks (ADR-105 §1; ADR-104 §3/§5 linearizability corrected) | test_submission_race.py: 2 failed on the old submission (202, owner ran), pass after |
| M2 lost connection discarded the outcome-unknown command | repaired: `CommandClient` keeps the pending command per session; answers dropped at authority change; discarded at session change; full lookup identity shown (ADR-105 §2, amends ADR-103 §5) | browser: reviewers' probe failed on the pre-repair frontend (region gone, scratch copy), passes; session-end discard test; unit store tests |
| m3 receipt read before current authority; no kind recheck | repaired (ADR-105 §3) | test_command_guards.py: control-order and kind tests failed before |
| m4 no per-principal ledger quota | repaired: `LEDGER_PER_PRINCIPAL` 1,000 (the admission book already had 256) (ADR-105 §4) | test_namespace_ledger.py quota test |
| m5 preview claim, editable inputs, duplicate members | repaired: preview = prepared command; edit discards; strictJSON (ADR-105 §5) | browser preview test (duplicate refused, edit discards, two clicks → one POST) |
| m6 surviving mutants | killing tests added (ADR-105 §11) | removal controls below |
| m7 unpinned TS sources; no differential | repaired: SHA-256 pins; shared corpus recomputed by both runtimes (ADR-105 §7) | appending one byte to E201-journeys.json on the copy fails the TS test; test_fingerprint_corpus.py |
| m8 F039 assertion | repaired: 403 → `sessionCheck` → "Reload this page" (ADR-105 §8) | client-authority.test.ts |
| m9 D-ADMIN01B-5 attribution | recorded: dated DEFERRALS note (FUND03/security co-owner, precise rule); ADR-105 §9 | DEFERRALS 2026-11-27T21:52:23Z |
| nit: control characters in Idempotency-Key | repaired (RFC 9110 field values; ADR-105 §10) | test_command_guards.py: 4 failed before |
| nit: command 403 csrf → read client; codec guard naming | not done, reasons recorded (ADR-105 Consequences) | — |

Removal controls on isolated copies (scratch /Users/stevenvitali/Enargeia-wt/admin01b-fix-scratch/copy,
import identity `/Users/stevenvitali/Enargeia-wt/admin01b-fix-scratch/copy/engine/__init__.py`):
Python 10/10 killed (old two-section key decision; receipt control order; receipt kind recheck;
receipt principal; ledger quota; `create=False` creating; header control characters; guard
epoch/generation; CSRF skipped on the authoring POST and on the lookup POST, as middleware-level
exemptions because the route table refuses a non-CSRF class for a session POST). TypeScript 12/12
killed (authority change discards the pending command; pending ignores the session — killed by the
unit test, the browser test passes through `#set`'s stopped check; answers kept across authority
change; 5xx receipt admitted; non-Problem 5xx refused; send not single flight; retry ignores the
principal; lookup recorded across a change; JSON.parse collapse; edit keeps the preview; panel
keeps submit; panel and client guards both removed).

Repair-round verification (head before this record): `make lint` 0 (incl. Prettier, tsc, ESLint,
check_review inventory/map/live PASS); offline `pytest -m "not pg"` 3102 passed / 533 deselected
(tests/engine/workbench + tests/architecture 1045 before the corpus test); `test_check_review.py`
356 passed; frontend unit 186/186; `make test-browser` 93/93 twice; `command-recovery.spec.ts
--repeat-each 3` 21/21 (reflow incl. wide-font passes at preview, outcome-unknown and receipt
states); build-memory tree 0 violations (18 warnings, none naming a file of this round) and history
over origin/stevenvitali/enargeia-v09-admin01b..HEAD 0 violations. PostgreSQL tests not run
locally (F-045; none added or changed). Original checkout import identity:
/Users/stevenvitali/Enargeia/engine/__init__.py. ci: pending (coordinator records at push).
