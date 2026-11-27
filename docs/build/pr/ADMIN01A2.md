# ADMIN01A2 — Accessible common inspection and mounted parity

PR-Identity: ADMIN01A2 · PR #58 → main (operator merged #57)

## Summary

ADMIN01A2 (115b): the common inspection library mounted in the workbench shell, and the module
list served from one owner. Spec: `docs/tickets/115b_ADMIN01A2__accessible-common-inspection-and-mounted-parity.md`
(B42/B43 adoption, B45 and the 2026-11-27 dispatch note). Requirement IDs: **REQ-UX-0500,
REQ-UX-0501, REQ-P2-ADMIN-0020**; contributes to REQ-P2-EPI-0005, REQ-P2-ELE-0007,
REQ-P2-ADMIN-0001/0021; finding APP-18. Decision record: ADR-102.

## What changed

- `frontend/src/inspection/` (new): typed display states and their safe refusal owners
  (`display-state`), bounds — 50/200 rows, 3 levels/20 roots/200 nodes/500 edges with every
  cut reported (`bounds`), `StateNotice`/`ProgressLedger`/`ObligationPanel`,
  `ResourceHeader`/`EvidenceSummary`/`ActionMenu`/`VersionDiff`, `PagedTable` (native table,
  sort, record view, labelled scroll region), `BoundedGraph` (keyboard outline + node and
  relation tables), `DraftForm` (draft kept through ordinary conflict, focused error summary
  with field links, disabled while stale); mounts `CapabilityInspector` and `ActivityDrawer`.
  Public module `src/workbench-inspection.ts` (component APIs for ADMIN01B in ADR-102 §2).
- `frontend/src/shell/shell.tsx`: keeps current/previous observations of its one poll; remounts
  the inspection on every authority change, refusal and page exit (selection, draft and held
  observations discarded); replaces the placeholder panels. `shell/unavailable-panels.tsx` removed.
- APP-18: `engine/workbench/views/shell.py` + `templates/workbench.html` serve
  `routes.MODULES` as `#workbench-modules` (`json_script`); `shell/modules.ts` only parses it.
- Tests: `frontend/tests/browser/common-inspection.spec.ts` (7), `frontend/tests/unit/inspection/`
  and `tests/unit/shell/` (17 new unit tests), `tests/engine/workbench/test_module_list.py` (2);
  test server commands `widen` and `advance_epoch` (mirrored in `ServerCommand`).
- Docs: ADR-102, architecture.md / conventions.md rule 29 / AGENTS.md dated note, DEFERRALS.

## Verification

(see the run ledger `docs/build/runs/ADMIN01A2.md#evidence-log`; summary below)

- `make lint` exit 0; frontend unit 155/155; Playwright 84/84 (77 inherited + 7 new), new spec
  21/21 with `--repeat-each 3`; offline Python 2945 passed / 533 deselected; review-checker tests 356.
- PostgreSQL legs not run locally (Docker hung, F-045); no database code or `pg` test changed.
- Fail-before at base: new Python tests 2 failed, browser 2 failed. Removal controls 19/20
  decisive, the remaining single layer covered by a combined control
  (`docs/build/reports/ADMIN01A2-proof/controls.json`).
- Measured (headless Chromium, loopback fixture): shell 99.3 kB compressed vs 153,600 B design
  target; local feedback 9.1–17.4 ms vs 100 ms local target. Not production evidence.
- A fresh-context design review found 3 major and 7 minor issues; all were repaired (02dc7922).

## Acceptance criteria → evidence

| AC | Required → achieved | Evidence |
|---|---|---|
| AC1 typed components, states, A1 bindings, supported actions only, APIs for B | engineered → engineered | `src/inspection/*`, ADR-102 §§1–6; unit state/bounds tests; no `Run` control for any unsupported operation |
| AC2 mounted browser: keyboard, failure, partial, unknown, stale, retry, resource, performance | fixture-verified → fixture-verified | `common-inspection.spec.ts` (7/7, repeated); seeded removal controls decisive |
| AC3 browser/API parity, current-control adverse checks, original roots in approved env | staging-verified → **met-engineered(D-ADMIN01A1-1)** | same principal/scope/version table == direct read; 403/503/unknown/session-loss parity with injected fixture provider; actual OPS01/FUND06/OPS02/PROOF04 owed |
| AC4 H105 row update, REQ-UX-0500 human vs REQ-UX-0501 live legs separate | engineered → engineered | DEFERRALS dated note on D-ADMIN01A1-2; new D-ADMIN01A2-1 (REQ-UX-0501 staging/live), D-ADMIN01A2-2 (code splitting seam) |
| AC5 phase gate | agentic | this PR, run ledger, BUILD_INDEX, LEDGER, CI read by the coordinator |

No source truth, H105 observation, service completion, accessibility conformance, production
performance or composed proof is claimed. Injected positive current control is engineered
evidence only.

## Repair round (ADR-103)

After a contract review, an adversarial audit and hosted CI (one Ubuntu reflow failure) on 29946dbf:

- Focused pressed buttons keep the 3 px focus ring (pressed cue is an underline; inset outline only
  when not `:focus-visible`).
- The graph outline renders each node and relation once (it rendered once per path: exponential
  within 200 nodes / 500 edges); invalid producer limits are refused and reported; a relation is its
  direction and label (A→B ≠ B→A) with a collision-free key.
- `reasonText` uses a `Map` (`__proto__` is an unknown code); `servedModules` refuses repeated and
  non-route keys, and a missing/malformed module list is an `unknown` state in the navigation (APP-18).
- `ReadStatus`/`refusalStatus` moved to `src/api/read-status.ts` (no inspection ↔ shell cycle).
- Decided: every failed registration read discards selection, draft and held observations, since
  A1's client signals an authority change on each; the draft survives only an ordinary conflict.
- Evidence panel says "Evidence not yet recorded as done" and names no owner the registration
  does not name; disabled reasons linked by `aria-describedby`; draft submit re-checks staleness.
- Reflow on Linux fonts: a `dd` in the resource header overflowed at 320 px. Inspection text now wraps
  anywhere and the header is one column below 480 px; the reflow test adds a wide-font pass
  (reproduces the CI failure locally before the fix) and reports every overflowing element and text run.
- Tests: unit render suite (escaping of markup/`javascript:` in every component, graph output bounds at
  the caps, module-list notice, `aria-describedby`), bounds/module-list cases, browser lost-connection
  and malformed module list, focus-visible on a pressed button. Removal controls 13/14 decisive
  (`docs/build/reports/ADMIN01A2-proof/controls-repair.json`); the remaining single layer is covered by
  the combined control. New D-row D-ADMIN01A2-3 (typed expression editor → SEM02A/SEM01C).
- Verification: `make lint` 0; unit 162/162; Playwright 86/86 twice and the spec 27/27 (`--repeat-each 3`);
  offline pytest (workbench + architecture) 896; shell 99.65 kB compressed; PG legs not run locally (F-045).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
