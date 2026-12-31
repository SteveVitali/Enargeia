# RES04B — Durable repair lifecycle, obligations and control-only completion

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-31T21:30:32Z (dispatch)
Closed: 2026-12-31T22:27:14Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/158_RES04B__durable-repair-lifecycle-obligations-and-control-only-completion.md with its dispatch note, plus briefs/res04b.md and briefs/worker-common.md.
Base: b9f52336. Branch: res04b-work in /Users/stevenvitali/Enargeia-wt/res04b (one worker, two contexts). The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res04a`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant. `.venv` came from `uv sync --locked --offline`; `make setup` was not run (no npm, no Chromium: nothing here touches the frontend).

## Inputs read

AGENTS.md; the ticket and dispatch note; its packet; 09 §7.3 and §8; canonical §12 and §13; D202's contracts, fixtures and scenarios; the storage SQL; the packages it uses or extends (`execution`, `canonical_commits`,
`causal_lineage`, `provenance`, `normalization`, `reconciliation`) with their ADRs as far as they bear on it.

## Deferrals read

**Not the whole file**: the rows that the dispatch note names, with their later notes (deviation below). Opened D-RES04B-1 to -9. Closed none; D-DATA02A-7 is PARTIAL.

## Requirements

Owner of REQ-TIME-0003, REQ-P2-ELE-0005 and REQ-P2-ADMIN-0014, stamped at the engineered and fixture layers for the clauses that ADR-304 §7 names with their tests. The other clauses are D-RES04B-7.
Consumer only: REQ-P2-RES-0013, -0014, -0016.

## Acceptance criteria

- **AC1 (engineered): met.** One writer of the four tables, through the kernel's authority check, effect reservation and artifact store. No second codec, validator, scheduler, evaluator or operations owner.
- **AC2 (fixture-verified): met-engineered(D-RES04B-8).** The cases are written; **none has run on PostgreSQL**. Each case is behaviour or shape as ADR-304 §6 says. R30, R26 and examples 17, 18, 19, 30, 31, 34 passed over a
  scratch stand-in for the SQL. That is not fixture evidence of the database.
- **AC3 (staging-verified): not applicable to this ticket's own work.** It has no operation. RES04E mounts them.
- **AC4 (staging-verified): owed (D-RES04B-2, D-RES04B-8).** The lost answer, the replay, the stale revision, the lease, cancellation and another tenant have cases at the engineered layer only.
- **AC5: met.** Gap table below. Synthetic fixtures only.

## Plan

1. Table, containment record, obligations, plan. 2. SQL and writer. 3. Ports and adapters. 4. Release holds in the readers. 5. Tests, stand-in run, mutants. 6. Records.

## Test matrix

| Concern | Tests (`tests/engine/repair_runs/`) | Ran |
|---|---|---|
| All 240 pairs; words of SQL and contract | `test_transition_table.py` | yes |
| Plans, containment record, actions, bounds | `test_plans_and_actions.py` | yes |
| Steps, the runner, a lost COMMIT | `test_steps_and_runner.py` | yes |
| Readers under a hold (R18); F6 and graph adapters | `test_release_holds.py` | yes |
| Lifecycle, replay, group, replan, cancellation, R26, R30, damage (26 cases) | `test_repair_lifecycle_pg.py` | **not on PostgreSQL**; passed over the scratch stand-in |
| Two workers, constraints at COMMIT, pages, stored holds, reader control | `test_open_repairs_pg.py` | **no**; one of its cases passed over the stand-in |

## Deviations and incidents

- **No PostgreSQL test has run**, neither the new files nor the landed database cases of the three changed readers. Each guarded try was refused with 75 (20 to 32% of memory free, 35 needed).
- **The stand-in** was an in-memory double of the SQL in a scratch copy, not committed. It replaced the authority check, the group reading, the artifact store and all constraints. It proves the writer's order and
  rules, and nothing about SQL, locks, foreign keys or races.
- **DEFERRALS.md and LEDGER.md were not read in full**: too large for one context.
- **The dispatch note says that the schema has no table of allowed state pairs.** It has: `x_repair_transitions` (ADR-301). It also asks to prove row security on the repair tables. There is none (D-RES04B-3).
- **Changed landed assertions** are listed in ADR-301 §8.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**, as for RES04A: the dispatch forbids the first, and the row needs the PR number. So the PHASE LOG entry is `worker-close`, not `done`.
- **Found by running the writer over the stand-in or by its mutants, and fixed**: a control receipt could settle a change that nobody could tell from the evidence, because its plan's cause is then written as a policy one.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- Baseline on b9f52336, offline: 1516 passed.
- ruff check, ruff format --check and strict mypy (`engine`, `tests/support`, `tools`; 719 files): clean. Review checker `live`, `map`, `inventory`: 0 problems. `make lint` as a whole was not run (no npm).
- Offline, by the shared runner, on the final engine code: own suite, causal lineage, execution, provenance, reconciliation and normalization 1,815 passed, 185 deselected; canonical commits and content, current control,
  semantic acceptance and three workbench suites 801 passed, 794 deselected; architecture, egress boundary, disabled kernel and own suite 501 passed, 39 deselected. The deselected are database cases.
- Removal mutants without a database: 57 of 57 killed; two survived at first and got tests. They ran before the last change of `writer.py` (one condition), which none of them touches.
- Removal mutants of the SQL and the writer (40): over the stand-in 33 killed. **7 wait for a database**: 30, 33 and 35 to 39 of the list `pg` in `docs/build/reports/RES04B-proof/mutants.py`. None has run on PostgreSQL.
- Time added: about 1 s offline. The two database files share one installation and one copy each; not measured.
- **Validator: not run.** The host was in a quiet window at the close. Both modes wait, with the range from b9f52336.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| Release paths that do not ask the holds | D-RES04B-1 |
| Connection, routes, views | D-RES04B-2 (RES04E) |
| Row security and the job index | D-RES04B-3 |
| Control and comparison receipts | D-RES04B-4 |
| A decided run whose job was cancelled | D-RES04B-5 |
| Corrective reserve, deadline, incident | D-RES04B-6 |
| Clauses of the owned requirements | D-RES04B-7 |
| PostgreSQL evidence | D-RES04B-8 |
| Acceptance of a correction, whole plan, oracle rule 3 | D-RES04B-9 (RES04C) |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, layers, protected records | dates from `date -u`; layers stated per AC; records only appended |
