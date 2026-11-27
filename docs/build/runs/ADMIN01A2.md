# ADMIN01A2 — Accessible common inspection and mounted parity

Spec: docs/tickets/115b_ADMIN01A2__accessible-common-inspection-and-mounted-parity.md (incl. B42/B43 adoption, B45 and the 2026-11-27T17:13:50Z dispatch note)
Base: 0ccbb417 (stevenvitali/enargeia-v09-admin01a2 tip = CODEORG14 repair head 95d03e0a + dispatch record)
Branch: admin01a2-work (worktree /Users/stevenvitali/Enargeia-wt/admin01a2); coordinator pushes as stevenvitali/enargeia-v09-admin01a2
Config: full implement-spec, autonomous, all rigor toggles on. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-11-27T17:18:51Z
Closed: 2026-11-27T17:57:38Z
ci: pending (coordinator records at push)

## Deferrals read

Full DEFERRALS.md read at entry (264 lines). Rows routed here: D-ADMIN01A1-1 (A2 contributes the mounted
inspection leg; row stays OPEN for OPS01/FUND06/OPS02/PROOF04), D-ADMIN01A1-2 (A2 extends this same H105 row).
D-FUND03-1 names the mounted shell (H101/H105 legs stay OPEN). D-FUND02-2 is not triggered: no client code
computes or verifies an engine-cjson/1 digest. D-FUND02-1 (mounted ONT-REG parity) is FUND05's. APP-18
(serve the module list from one owner) is assigned to this ticket by the B45 dated note.

## Requirements

Owned: REQ-UX-0500, REQ-UX-0501, REQ-P2-ADMIN-0020. Contributions consumed from A1: REQ-P2-EPI-0001/0005,
REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001/0002/0004/0021 (contribution-A2 view).

- D1: common typed resource header, evidence badge, permission-aware action menu, effective status/age,
  history/version diff, typed editing/inspection primitives, table/graph equivalents, progress/ledger and
  obligation displays (E201 §§5/7, §17.7), mounted in the one A1 React tree with its realm-bound client,
  registry and state; usable empty-first-use pages; honest typed blocked receipt/job drawers; component APIs
  recorded for ADMIN01B.
- D2: loading, empty/no safe answer, unknown/missing evidence, stale, partial/omitted, conflict, blocked,
  outcome-unknown and completed/remaining-duty states from authoritative observations; version/base,
  exact observation time, support/contrary, omissions, authority, root/effect when present, obligations;
  draft kept through conflict, discarded at session/realm change; no new authority, write, retry, privilege
  or client cache; typed refusal mapped to a safe reason and owner.
- D3: E201 §7 + H6 accessibility at the mounted entry points (labels, non-colour cues, busy regions,
  transition-only announcements, focus, error links/modal restore, 44×44 / 3px, reduced motion, paging and
  alternative record views, native tables, graph/table action parity within 3/20/200/500, 200% and 320 px,
  default 50 / max 200 rows, lazy heavy modules, no drag/canvas-only inspection).
- D4: re-measure shell and selected route payloads and local feedback; preserve failed/unknown attempts;
  keep the 153,600-byte and 100 ms design targets distinct from backend completion and staged/production.
- APP-18: the workbench module list is served from one owner (engine.workbench.routes.MODULES).

## Acceptance criteria

1. Shared typed components + shell mounts implement every applicable state; A1 single authority, client,
   bindings and identities preserved; only supported actions or an exact safe prerequisite; APIs for B. (engineered)
2. Mounted browser exercises component/keyboard/failure/partial/unknown/stale/retry, resource and performance
   tests; removal-sensitive; no assumed truth/observation/completion/conformance. (fixture-verified)
3. Browser/API parity, keyboard evidence/history/control/error/recovery, current-control adverse checks and
   original roots in the approved environment; annotate D-ADMIN01A1-1; injected positives MET-ENGINEERED. (staging-verified)
4. Update D-ADMIN01A1-2 (H105) with this suite, the original independent keyboard/AT tasks, observations and
   G103/PROOF04 return; REQ-UX-0500 human and REQ-UX-0501 live legs separate. (engineered)
5. Universal phase gate. (agentic)

## Plan

Mount one reusable library inside A1's tree over the one registration the workbench can read
(the only authoritative observation available: every listed operation is `unsupported` /
`handler_unavailable`). Pure modules (`display-state`, `bounds`) carry the state mapping and
the 50/200 and 3/20/200/500 bounds with node:test tests; React components (`state-notice`,
`resource`, `paged-table`, `bounded-graph`, `draft-form`) carry presentation; two mounts
(`capability-inspector`, `activity-drawer`) compose them; `workbench-inspection.ts` is the one
public module for ADMIN01B. The shell keeps current/previous observations of its poll and
remounts the inspection on every authority change or refusal. APP-18: serve
`routes.MODULES` as JSON in the shell page; the client parses it. Test server gains `widen`
and `advance_epoch`. No server authority, read, write, grant, cache or new route.

## Test matrix

| AC / surface | Test |
|---|---|
| AC1 states, bounds, APIs | unit `tests/unit/inspection/display-state.test.ts` (status→state, safe owner wording, stale bound, age words, outcome-unknown/completed/partial sentences), `bounds.test.ts` (page 50/200, last page, roots/nodes/edges/depth cuts, stricter producer limits, distinct cuts, symmetric edges, field changes), `tests/unit/shell/modules.test.ts` (served list parse, malformed → none) |
| AC1/AC2 mounted parity, keyboard, evidence, actions | browser `common-inspection.spec.ts` "overview inspects…": table rows == direct HTTP items (same principal/scope/version), Enter on Inspect focuses detail heading, header version/time/authority, evidence words, remaining duties, operations with reason + owner and no Run control, one live region, activity drawer blocked |
| AC2/AC3 refusal, non-disclosure, unknown, retry | "refusals replace…": 403 → blocked (no capability/count/table left; drawer same refusal; direct 403), 503 control → blocked (direct 503), connection lost → unknown, reload retry → current, empty registration → empty frame |
| AC2 paging, sort, record view, graph/table parity, no reads | "pages, sort order…": 50/84, Next focuses caption 51–84, 200 rows, descending sort, record view, no non-poll request, 23-capability module graph cuts 3 roots, depth 2 within 200/500, graph and table select the same capability and node |
| AC2 draft/conflict/errors/diff/session | "a draft survives…": error summary focus + field link + aria-invalid, ordinary conflict (observation 1→2) keeps draft, observed changes field diff, apply to current version, policy-epoch change discards draft and selection and earlier-authority observation, sign-out elsewhere → blocked, no input/table |
| AC2 stale | "a held observation turns stale…" (Playwright clock, held reads): stale notice with time and base, Apply disabled, one polite announcement |
| AC2/D3 accessibility | "reflows at 320 px and 200%…": axe 0 with detail/graph/changes/drawer open, 44×44 targets (panel and drawer), 3 px focus, no animations under reduced motion, no page-wide overflow at 320 px and at 720 px/200% text, labelled scroll region |
| D4 performance | "payloads and local feedback…": compressed shell/route bytes and activation-to-render samples recorded with conditions; shell ≤ 153,600 B asserted, feedback recorded (not asserted) |
| APP-18 | pytest `tests/engine/workbench/test_module_list.py`: every shell page serves `routes.MODULES` in order; no frontend source spells a module label or route |
| Inherited | full A1/CODEORG browser suite, unit suite, offline Python, lint (incl. check_review live), architecture tests |

## Progress

- 2026-11-27T17:18:51Z — worktree from 0ccbb417; make setup OK; recovery reads done; baseline `make lint` exit 0.
- 794f0883 — library, mounts, served module list, tests, ADR-102, docs.
- Fresh design review (subagent) → 02dc7922 repairs; controls rerun; closeout.

## Gap table

Re-read the full contract (deliverables, out of scope, tests, ACs, dated notes) at gap analysis.
Layout preflight (B45): new code is under `frontend/src/inspection/` named by responsibility, one
public module `workbench-inspection.ts`; no Python module added under `engine/`; `make lint`
(incl. `check_review.py live`) and `tests/architecture/` pass; architecture.md, conventions rule
29 and AGENTS.md carry dated notes (ADR-102).

| Item | Required | Achieved | Status | Evidence |
|---|---|---|---|---|
| D1 components (header, evidence, action menu, status/age, diff, typed draft form, table/graph, progress/ledger, obligations) | engineered | engineered + fixture | met | `src/inspection/*`; ADR-102 §§1–2; browser "overview", "pages…", "draft…" |
| D1 mounted in A1's one tree, client, registry, state | engineered | fixture | met | `shell/shell.tsx` passes the poll's observations; no read issued by inspection ("pages…": 0 non-poll requests) |
| D1 empty-first-use pages; honest blocked receipt/job drawer | engineered | fixture | met | empty frame + guidance ("refusals…" hide); `activity-drawer.tsx` blocked with listed handler owners or service words, read state when not current |
| D1 component APIs for B | engineered | engineered | met | ADR-102 §2; AGENTS.md dated note |
| D2 all states from authoritative observations | engineered/fixture | fixture | met | loading/current/empty/no-safe-answer/unknown/stale/partial/conflict/blocked mounted and browser-driven; outcome-unknown and completed have no effect to show in this slice: pure sentences unit-tested (`stateText`) — mounted with their effect owners (ADMIN01B/OPS02) |
| D2 version/base, exact time, support/contrary, omissions, authority, root/effect when present, obligations | engineered | fixture | met | ResourceHeader version, `<time>` ISO, authority (policy epoch), "Not in this observation" row (contrary evidence, history, receipts, effects absent); no root/effect exists, none invented |
| D2 draft through ordinary conflict; discard at session/realm change | fixture | fixture | met | "draft…": observation 1→2 conflict keeps draft; policy-epoch and sign-out discard draft, selection and earlier observation |
| D2 no authority/root/write/retry/privilege/cache | engineered | engineered | met | no route, grant, write or reader added; held observations in component memory, dropped on remount |
| D2 typed refusal → safe reason and owner | fixture | fixture | met | `readDisplay`; "refusals…" 403/503/unknown |
| D3 labels, non-colour, busy, transition-only announcements, focus, error links, modal restore, 44×44, 3 px, reduced motion, paging/record view, native tables | fixture | fixture | met | "reflows…" (axe 0, targets, focus, animations), "draft…" (alert focus, field link), "overview" (one live region); modal restore is A1's palette test (unchanged, passing) |
| D3 interactive grid rules | where applicable | n/a | met (n/a) | no editable grid mounted; ADR-102 Consequences |
| D3 graph/table parity within 3/20/200/500 or stricter | fixture | fixture | met | `bounds.test.ts`; "pages…" 23-capability module, expand, outline/table selection |
| D3 200% and 320 px | fixture | fixture | met | "reflows…" |
| D3 50/200 rows; lazy heavy modules | fixture | fixture (deferred mount) | met-engineered(D-ADMIN01A2-2) | page bounds tested; graph/changes mounted on demand; code splitting is a seam for heavy editors (ADR-102 §7) |
| D3 seven temporal modes, native/association/identity, clock distinctions | where applicable | n/a | met (n/a) | no mounted resource carries a temporal mode or association; the query/resolution owners compose the library |
| D4 re-measure shell/route payloads and local feedback; preserve adverse attempts; distinguish targets | fixture | fixture | met | "payloads…" record (below); all samples kept, misses counted, not asserted against 100 ms |
| APP-18 module list one owner | engineered | fixture | met | `test_module_list.py`; `shell/modules.ts` parse only |
| Out of scope respected | — | — | met | no handler, command, receipt, job, budget_root_id, grant, second client/tree/registry, identity change |
| AC1 | engineered | engineered | met | above |
| AC2 | fixture-verified | fixture-verified | met | 7/7 browser, controls decisive (Evidence log) |
| AC3 | staging-verified | engineered (injected provider) | met-engineered(D-ADMIN01A1-1) | DEFERRALS dated note |
| AC4 | engineered | engineered | met | D-ADMIN01A1-2 dated note; D-ADMIN01A2-1 (REQ-UX-0501 staging/live) separate from the REQ-UX-0500 human leg |
| AC5 | agentic | provisional | met (provisional) | closeout below; CI and independent review by coordinator |
| Manifest operating rules (clock, CI, status, gates, production, tests, harness, history, deferrals, reporting, read boundary, context, extension) | — | — | met | dates from `date -u`; ci pending; layers per AC; no gate touched; no production mutation; no living-record pins; harness trailer; append-only records; no held data; no compaction |

## Evidence log

All runs local (macOS host, Node 26.13.0, Python 3.13 venv of this worktree, pinned headless
Chromium). Docker is hung on this host (F-045): no PostgreSQL test was run locally; this ticket
adds no database consumer and no `pg` test, and hosted CI runs the PG legs.

- Baseline at 0ccbb417: `make lint` exit 0; frontend unit 138/138; offline Python 2943 passed /
  533 deselected.
- Final tree (02dc7922 + closeout docs): `make lint` exit 0 (ruff, format, mypy, wire check, tsc,
  ESLint, Prettier, review checker incl. `live: PASS`); frontend unit 155/155 (+17); full
  Playwright suite 84/84 (77 inherited + 7 new); offline Python 2945 passed / 533 deselected
  (+2); `docs/engineering/review/test_check_review.py` 356 passed.
- New spec repeated: `common-inspection.spec.ts --repeat-each 3` 21/21.
- Fail-before (isolated worktree, base sources 0ccbb417 for `frontend/src`, template and shell
  view, new tests): `test_module_list.py` 2 failed; browser "overview" and "payloads" 2 failed
  (no inspection region); new unit tests cannot import the absent modules.
- Removal controls (isolated worktree `/Users/stevenvitali/Enargeia-wt/admin01a2-mut` at
  02dc7922, `engine.__file__` = that copy; each edit restored by git):
  docs/build/reports/ADMIN01A2-proof/controls.json — 19 of 20 decisive. The one non-decisive
  single removal (`refusal-keeps-observation`: the refusal-path `forget()`) is one of three
  mutually covering layers (status gate, refusal forget, authority-change forget); removing all
  three (`refusal-gate-and-forget-removed`) fails the refusal test.
- Fresh-context design review (general-purpose subagent, read-only): 3 major + 7 minor
  findings, all repaired in 02dc7922 (drawer under refusal, stale disabling, earlier-authority
  test gap, duty owner inference, node table and keyed edge selection, bound accounting,
  double range announcement, draft placement, refocus, drawer target check); controls added
  for each repaired check (drawer, stale disable/announce, earlier authority, edge pairs,
  distinct cuts).
- Measurements (headless Chromium, loopback fixture server, widened fixture registration of
  84 capabilities; 3 runs at the final head): shell HTML 1,870 B raw / ~930 gzip, workbench.js
  312,552 / 96,570, workbench.css 5,042 / 1,774 → shell 99,273–99,276 B compressed (design
  target 153,600); registration body 122,393 / 5,018; activation-to-render local feedback
  samples 9.1–17.4 ms, 0 over the 100 ms local target (18 samples). Not backend completion, not a
  production percentile, not representative device/network (D-ADMIN01A2-1). ADR-102 §7's
  98.6 kB is the same measurement at 794f0883, before the review repairs.

## Evidence report

ADMIN01A2 mounts the common inspection library in A1's shell over the one registration poll.
AC1 met (engineered); AC2 met (fixture-verified, decisive controls); AC3
met-engineered(D-ADMIN01A1-1) — browser/API parity, refusal and current-control adverse checks
only with the injected fixture provider; AC4 met (D-ADMIN01A1-2 note; D-ADMIN01A2-1 separate
REQ-UX-0501 legs); AC5 provisional pending coordinator review and CI. Deviations: heavy views
deferred-mounted rather than code-split (ADR-102 §7, D-ADMIN01A2-2). Requirement IDs
REQ-UX-0500, REQ-UX-0501, REQ-P2-ADMIN-0020. Unverified here: PostgreSQL suites (none
changed), hosted CI, independent coordinator review, every human/staging/live leg.

## Repair round — 2026-11-27T18:45:35Z

Bounded repair worker (claude-code/claude-opus-5-5/subagent), worktree
/Users/stevenvitali/Enargeia-wt/admin01a2-fix, branch admin01a2-fix from origin 29946dbf. Inputs: the
coordinator's contract review and adversarial audit (11 items + nits) and hosted CI item 12 (Ubuntu
Chromium: the 320 px reflow test failed `scrollWidth <= innerWidth`). Decisions in ADR-103 (ADR-102 is
pushed and unchanged). CURRENT STATE and the PHASE LOG are not touched by this round.

| # | Finding | Outcome | Evidence |
|---|---|---|---|
| 1 | pressed outline out-specified `:focus-visible` | fixed: underline pressed cue; inset outline only `:not(:focus-visible)` | browser "overview…" asserts focus-visible, 3px solid, 3px offset, underline on the focused pressed Inspect; control `pressed-outline-beats-focus` decisive |
| 2 | graph outline once per path (exponential) | fixed: each node/relation once; tables unchanged | unit "the outline renders each node and relation once, bounded at the caps" (49-relation chain and 200 nodes/500 relations); control `graph-outline-per-path` (the 29946dbf component) decisive |
| 3 | NaN/Infinity/negative/fractional limits bypass caps | fixed: refused, defaults apply, reported in omissions | unit "a requested limit that is not a whole number…"; control decisive |
| 4 | `reasonText` object lookup; module-list keys; edge keys | fixed: `Map`; `servedModules` refuses repeated/non-route keys; relation = direction + label, JSON key | unit reason, modules and "A→B and B→A…" tests; 4 controls decisive |
| 5 | shell failure `forget()` vs "keep draft through ordinary conflict" | decided (ADR-103 §5): every failed read is an authority change (A1 client `invalidateRegistration` signals one on each failure) → discard; ordinary conflict = changed observation under unchanged authority keeps the draft | browser "a lost connection is an authority change…"; combined control `failed-read-keeps-state` decisive; single `failure-callback-forget-only` not decisive (covered by A1's signal; recorded) |
| 6 | injection regression guard | added | unit "observed values render as text in every component" (markup and `javascript:` in header, evidence, diff, graph, notice, action menu); control `observed-text-as-markup` (dangerouslySetInnerHTML) decisive |
| 7 | malformed module list fails silently | fixed: `null` list → unknown state in the navigation; comment corrected | browser "a malformed served module list…"; unit Shell render; control `module-null-not-shown` decisive |
| 8 | `Status` cycle; API record | fixed: `ReadStatus`/`refusalStatus` in `api/read-status.ts`, re-exported; ADR-103 §§8–10 record ResourceHeader (authority, omissions) and defer the typed expression editor (D-ADMIN01A2-3 → SEM02A/SEM01C) | tsc/eslint; `make lint` |
| 9 | "Remaining duties" over-reads | relabelled "Evidence not yet recorded as done"; no inferred owner | browser "overview…"; control `evidence-panel-reads-duties` decisive |
| 10 | gap rows | added below | — |
| 11 | ADR-102 §7 figure; D-rows in consequences | ADR-103 §13 and Consequences | — |
| 12 | Ubuntu reflow overflow | cause: the header's "Not in this observation" `dd` text overflowed its narrow grid column; fixed with inherited `overflow-wrap: anywhere` on `#inspection`/`#activity` and a one-column header below 480 px; the test adds a wide-font pass (Verdana/DejaVu Sans, +0.02em, constructed sheet under CSP) and lists every element and text run past the viewport | before the CSS fix the wide-font pass failed locally ("text in dd right 336.6: Contrary evidence, stored history…"); after it passes, also at +0.12em; control `inspection-wrap-removed` decisive; hosted Linux CI confirmation is the coordinator's |
| nits | relation row `selected`; `aria-describedby` for disabled reason; ref read in render; submit re-check; `pageOf` size 0 | all fixed/documented (size 0/NaN → default 50, tested) | unit describedby test (control decisive); code |

Added gap rows (item 10):

| Item | Status | Evidence |
|---|---|---|
| Realm/session reset mid-request | covered (A1 + inspection) | A1 `session-end.spec.ts` "cadence read meeting a reset", `poll-refresh-races.spec.ts`; the inspection remounts on every authority change ("a draft survives…": policy epoch and sign-out elsewhere) |
| Cross-tenant / history / count non-disclosure | covered for the one readable registration; history n/a | Python `tests/engine/workbench/test_registration_read_disclosure.py` (A1); browser "refusals replace…" (no capability, count, table or caption after 403); no history read is connected (ADR-102 §5), earlier-authority observations are discarded ("a draft survives…") |
| Version/ref mismatch | covered | A1 `registration-status.spec.ts` "a changed registration version or empty epoch is unknown until restored"; such a failed read discards the inspection (ADR-103 §5, "a lost connection is an authority change…") |
| DOM vs direct-HTTP guard parity | covered | "overview…" (table rows == direct read, same principal/scope/version); "refusals replace…" (403 and 503 in the DOM and direct) |
| Inspection under 2/10/30 s polling, larger Retry-After, stopped reads | covered by A1's poll; the inspection has no reader | unit `polling/schedule.test.ts` "poll intervals respect elapsed state, hidden tabs and longer server delay" and "poll schedules actual reads, respects Retry-After across visibility, stops on terminal"; "pages…" shows 0 non-poll requests; "refusals replace…" shows a refused (terminal) read stops until reload |

Verification at the repair head (local macOS, Node 26.13.0, pinned headless Chromium; Docker hung,
F-045: no PostgreSQL test run locally, no database code changed):

- `make lint` exit 0 (incl. `check_review.py live: PASS`); frontend unit 162/162 (+7 vs 155);
  offline pytest `tests/engine/workbench tests/architecture` 896 passed.
- `make test-browser` twice: 86/86 and 86/86 (84 + 2 new); `common-inspection.spec.ts --repeat-each 3` 27/27.
- Removal controls on the isolated copy /Users/stevenvitali/Enargeia-wt/admin01a2-fix-mut at 00944ea9
  (`engine.__file__` = that copy): 13 of 14 decisive,
  docs/build/reports/ADMIN01A2-proof/controls-repair.json.
- Measured (3 runs, same conditions as before): shell 99,645–99,651 B compressed (design target
  153,600 B); local feedback 3.2–17.1 ms, 0 of 18 over 100 ms. Not backend completion or production.
