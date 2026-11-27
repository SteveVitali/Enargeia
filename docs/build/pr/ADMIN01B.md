# ADMIN01B — Shared HTTP command, admission, recovery and closed-kind dispatcher

PR-Identity: ADMIN01B · PR #59 → main (operator merged #58)

## Summary

ADMIN01B (116): one shared command path for every mutating engine operation and its two
read-only companions, used identically by the browser workbench and API clients, failing closed
until the current-control, budget-root and job/effect owners connect. Spec:
`docs/tickets/116_ADMIN01B__shared-http-command-admission-recovery-and-closed-kind-dispatcher.md`
(2026-11-17 root notes, B42/B43, the 2026-11-27 dispatch note). Requirement IDs:
**REQ-P2-ADMIN-0003, REQ-P2-ADMIN-0005, REQ-P2-ADMIN-0016, REQ-P2-ADMIN-0017**. Sole handlers:
e201_ops_1, e201_ops_2, e201_authoring_create, e201_authoring_read, e201_precondition_read.
Decision records: ADR-104, ADR-105 (repair round). Closes D-REPAIR01D-F039.

## What changed

- `engine/workbench/commands/` (new, Django-free): closed request decoders over the sole codec
  and `CommandRefusal` → closed Problem (`wire`); `http-command/1` (`fingerprint`, reproduces the
  pinned E201 vector); admission ETag book, ≤ 300 s, bound to principal/realm/tenant/purpose/
  operation/path/schema digest/policy epoch/control generation/target head, `*` refused
  (`admission`); namespace ledger (identity before effect, replay/409/410, unknown on owner
  failure, never forgets unresolved, read-only lookup) (`ledger`); `Operation` receipt with the
  G4 presentation mapping (`status`); closed operation/kind registry with BR-PROOF phase
  selection (`dispatcher`); `CommandProvider` interface (`provider`); shared handlers
  (`service`, `submission`).
- `engine/workbench/views/commands.py`, `routes.COMMAND_ROUTES`, `urls.py`, `views/dispatch.py`:
  the five routes on the existing route table and browser transport classes.
- `engine/workbench/registration.py`: `current_scope` — the one current-check path for reads and
  commands (registration behaviour unchanged).
- `engine/workbench/capability_catalog.py`: `command_bootstrap()` (effective E201 command
  definitions and the five bindings); `tools/generate_workbench_wire.py` emits their guards and
  `commandWire`.
- Frontend: `src/api/commands.ts` (`WorkbenchClient.commands()`), `src/api/fingerprint.ts`,
  `src/commands/` (receipt, lookup, refusal, authoring and recovery panels with preview and
  admission-binding diff), `src/workbench-commands.ts`; mounted on the meaning and operations
  modules.
- Tests: `tests/engine/workbench/commands/` (9 files), `frontend/tests/unit/api/{commands,fingerprint}.test.ts`,
  `frontend/tests/unit/commands/rendering.test.ts`, the F039 case in `client-authority.test.ts`,
  `frontend/tests/browser/command-recovery.spec.ts`; test-server op `connect_commands`.
- Docs: ADR-104 (and ADR-105 for the repair round), architecture.md, AGENTS.md dated note, DEFERRALS (F039 DONE; D-ADMIN01B-1…5;
  notes on D-ADMIN01A1-1/-2, D-FUND02-2, D-AMEND01-2).

## Design decisions

See ADR-104: in-process ledger and admission book (no database writer, no grant; durable
successor D-ADMIN01B-2); closed dispatch with no completed-command shortcut past an uninstalled
owner; F039 reload outcome kept by ADR; browser fingerprint restricted to the workbench JSON
domain with refusal outside it.

## Verification

`make lint` 0; offline pytest 3077 passed / 533 deselected; frontend unit 179/179; Playwright
90/90 (new spec 12/12 over three repeats); review checker 356. Removal controls: 20/20 Python and
3/3 TypeScript single-guard removals fail their tests on isolated copies. A fresh-context review
found 3 major and 8 minor issues, all repaired with tests (ADR-104 §10). PostgreSQL tests were not
run locally (F-045; none added or changed); hosted CI runs them. Details:
`docs/build/runs/ADMIN01B.md` (Evidence log).

Repair round (ADR-105): `make lint` 0; offline pytest 3102 passed / 533 deselected; frontend unit
186/186; Playwright 93/93 twice, `command-recovery.spec.ts` 21/21 over three repeats; review
checker 356; removal controls 10/10 Python and 12/12 TypeScript on isolated copies; the reviewers'
lost-connection probe fails on the pre-repair frontend. Details: run ledger "Repair round".

## Repair round (2026-11-27, ADR-105)

Two independent passes over b053c716 found 2 major and 7 minor issues; all repaired or recorded:

- **Atomic key admission:** the ledger decides known vs new key in one critical section
  (`reserve(create=False)`, create only after the admission/guard/budget checks); a forced
  interleaving test returned 202 and ran the owner on the old code. ADR-104 §3/§5's
  linearizability claim is corrected.
- **Pending command:** `CommandClient` keeps the page's sent-but-unresolved command (key,
  If-Match, exact body, fingerprint, principal, target) bound to the session; a failed read or
  epoch change keeps the identity and drops answers read under the old authority, a session change
  discards it; the unknown state shows the full lookup identity (amends ADR-103 §5 for sent
  commands). The reviewers' lost-connection probe is a browser test.
- Receipt read checks current control first and rechecks the kind permission; per-principal ledger
  quota; the preview is the complete prepared request, discarded on edit, duplicate members
  refused; any 5xx after sending is outcome unknown; control characters refused in the command
  headers; pinned TS design sources and a cross-runtime fingerprint corpus; F039 asserts
  `sessionCheck`; D-ADMIN01B-5 attribution corrected (FUND03/security co-owner, dated note).
- Killing tests for the surviving mutants (CSRF on every unsafe route, another principal's receipt,
  guard epoch/generation under a current admission, 5xx, single flight, retry principal).

## Acceptance criteria

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 typed interface, sole writer, invariants, UI, disabled states | engineered | engineered | met | `engine/workbench/commands/`, panels; shipped runtime 503 on every route |
| AC2 positive/adverse oracles through entry points; removal-sensitive | fixture-verified | fixture-verified | met | 132 command tests; 20/20 Python + 3/3 TS seeded removals killed (run ledger) |
| AC3 mounted API/browser parity, real transactions, current control | staging-verified | fixture-verified | met-engineered(D-ADMIN01B-1) | command-recovery.spec.ts |
| AC4 human/AT/source/readiness legs | engineered | engineered | met-engineered(D-ADMIN01A1-2, D-ADMIN01B-4) | DEFERRALS |
| AC5 universal gate | agentic | — | see run ledger | — |

🤖 Generated with [Claude Code](https://claude.com/claude-code)
