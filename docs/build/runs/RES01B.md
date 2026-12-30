# RES01B — Admitted native normalization and semantic execution

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T13:57:25Z
Closed: 2026-12-30T14:58:43Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/152_RES01B__admitted-native-normalization-and-semantic-execution.md with its dispatch note,
plus briefs/res01b.md and briefs/worker-common.md.
Base: ddfd5a15. Branch: res01b-work in /Users/stevenvitali/Enargeia-wt/res01b (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-sem04e` while #96 is open.
Config: autonomous, no push and no PR; no model, provider, paid or network call; no grant. The environment was
synced with `uv sync --locked --offline`, because `make setup` needs the network.

## Inputs read

AGENTS.md; the ticket and dispatch note; the whole RES01B packet (companion, owning sections, schema.sql,
requirements-owner); the manifest's rules, own and dependency rows; the LEDGER head and last three log entries;
architecture.md and conventions.md; the interpreter, program, proposal, rule, eligibility, native acceptance, native
handle, commit and execution libraries this kernel calls.

## Deferrals read

The whole file, line by line, by a read-only helper; the worker then read the rows it names. Opened D-RES01B-1 to -7.
Closed D-SEM01B-6. D-SEM01C-4 and D-RES01A-3 are now PARTIAL. Notes on 13 other rows.

## Requirements

REQ-P2-RES-0001 and REQ-P2-RES-0002, stamped at the engineered and fixture layers only. requirements-owner.json names
staging, source, human and gate layers for both; those stay owed (D-RES01B-6 and the gate rows of the manifest).

## Acceptance criteria

- **AC1 (engineered): met.** ADR-270 §3 lists every member of the request with its rule, or its owner.
- **AC2 (fixture-verified): met.** D202 examples 32 and 33 (execution-AB) are executed and compared whole, under
  `oracle_rules`; two texts differ and are declared in `OWN_WORDS`. Examples 8 and 9 are schema-only: they decode, agree
  with each other, and the kernel refuses to run them. The five expected rejections of `native_successor_consumer` each
  refuse.
- **AC3 (staging-verified): met-engineered(D-RES01B-6).** The ticket owns no operation. RES01E mounts the service.
- **AC4 (staging-verified): met-engineered(D-RES01B-6).** Changed digest, stale head and fence, changed policy and
  control, cancellation, timeout, unknown outcome and the idempotent shortcut each refuse or replay at the library
  layer. A lost COMMIT is the caller's: it sends the same effect again.
- **AC5 (engineered): met.** See the gap table.
- **Universal gate:** see the evidence log. CI is the full-suite gate.

## Plan and test matrix

| part | tests |
|---|---|
| The exact oracle and its rejections | `test_exact_execution.py` |
| Request, activation, job, use, head, limits, locks, outages | `test_request_and_authority.py` |
| Batch, observation, handle, binding, scope per observation | `test_native_admission.py` |
| Edges, rules, evidence, extent, joins, frames | `test_emission_and_joins.py` |
| Same effect, conflict, unknown outcome, withdrawal | `test_recorded_effects.py` |
| Installed schema, landed kernel and handles, two callers | `test_normalization_pg.py` |

## Progress

- 68c269df: the kernel, untested. 41685912: tests, layer tables, the `operator_ref` fix.
- b0c640b5: self-review of emission. A rule that two edges reach states one assertion; a selector without an alias reads
  the program's own source; an observation and the one it supersedes are not both mapped.
- 01d020d1: ADR-270, deferrals, the execution kernel's importer pins.
- Later commits: a rule owner that raises is a typed refusal; the binding read lost a redundant join; tests for guards
  that survived their removal.

## Deviations and incidents

- **LEDGER CURRENT STATE is not edited.** worker-common.md asks for it and the dispatch note forbids it. The dispatch
  note was followed.
- **No BUILD_INDEX row is added.** The row needs the PR number and may never be rewritten. The coordinator added the last
  four tickets' rows at ready.
- **Two assertions of earlier tests changed** (ADR-270 §9): `test_library_boundary.py` of the interpreter and
  `test_disabled_kernel.py`. Each names this package as a permitted importer.
- **No fresh-context design review was made by this worker.** Its own re-read is recorded above. The coordinator's
  independent review follows.

## Evidence log

On the final production and test code, commit 7774d3fa, unless a line says otherwise. Later commits change records only.

- Offline: normalization, interpreter and `tests/architecture` 930 passed (312 of them
  the own suite); semantic_eligibility, semantic_programs, semantic_proposals, native_acceptance, native_handles and execution
  1209 passed.
- **PostgreSQL: not run.** Every try at `test_normalization_pg.py` was refused with 75 (31 to 33% of memory free, 35
  needed). Its 14 tests have never run, so nothing here shows that the kernel works over the installed schema, the
  landed job, handle and batch reads, or with two callers. Hosted CI, or a guarded run, must show it.
- `make lint`: **not complete.** It stops at the frontend step, because this worktree has no `node_modules` and
  installing them needs the network. The steps before it passed (ruff, format, mypy, the wire projection), and so did
  the review checker's own steps, run by hand (ruff, format, strict mypy, `inventory`, `map`, `live`). Prettier and
  ESLint did not run; this branch changes no frontend file. The checker's tests: 356 passed.
- Removal mutants, offline, on `git archive` copies: 167 written, each removing one condition, or one operand of it.
  143 were killed at once. 24 survived: 23 showed a missing test, which was added, and all 23 are killed on 7774d3fa. One
  showed redundant code, which was removed. The 143 ran on earlier commits of this branch (b0c640b5 onward); since then
  the package changed in three places (a typed refusal for the rule owner, the redundant code, one blank line).
- Mutants of the two interpreter changes, offline: with the old `operator_ref` line restored,
  `test_interpreted_programs.py` fails (the fail-before of that defect). Without the kind check of
  `RecordedRules.rule` no test failed at first; one was added, and both mutants are now killed.
- **Mutants that need PostgreSQL: none of the 5 has run** (the two reads in `owners.py`, the two conditions of
  `read_subject_binding`, and the lock of the scopes that are only read). The last one is also killed offline.
- Validator (CI-pinned) against ddfd5a15: no violation in tree or range mode.
- ci: pending (the coordinator records it at push).

Still to run: `one_pytest.py --guarded <worktree> -q -p no:cacheprovider tests/engine/normalization/test_normalization_pg.py`,
then the 5 mutants above.

## Gap table

| gap | disposition |
|---|---|
| Durable run effects | D-RES01B-1 |
| Facts no record states | D-RES01B-2 |
| Other modes, expected heads | D-RES01B-3 |
| Known valid extents | D-RES01B-4 |
| Who authorized a run's limits | D-RES01B-5 |
| Mounted, staging and composed legs | D-RES01B-6 |
| Model nodes, aggregating joins | D-RES01B-7 |
| Join diagnostics job | D-SEM01C-3, needs an owner from the coordinator |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, CI, layers, protected records (operating rules) | dates from `date -u`; CI pending; layers stated per AC; records only appended |
