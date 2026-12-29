# SEM03B — Bounded broker execution and trusted draft production

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (agent-skills ca89962; validator pin per briefs/durable-tools)
Started: 2026-12-29T12:00:00Z (approximate: after the 11:58:36Z dispatch; `make setup` finished at 12:03:31Z)
Closed: 2026-12-29T12:53:23Z

## Spec / Base / Branch / Config

Spec: docs/tickets/146_SEM03B__bounded-broker-execution-and-trusted-draft-production.md (incl. the
2026-12-29T11:58:36Z coordinator dispatch note) and briefs/sem03b.md.
Base: 8c1ead49 (the coordinator's SEM03B dispatch on the PROOF03A tip).
Branch: sem03b-work (worktree /Users/stevenvitali/Enargeia-wt/sem03b); PR: opened by the coordinator.
Config: full implement-spec, autonomous, without push or PR. Offline only: no network, source contact, held data,
model, provider or paid call, production mutation or grant.

## Inputs read

- Instructions: AGENTS.md (through the PROOF03A repair round 1 note), SETUP.md, worker-context.md, the MANIFEST
  rules and row 146, the ticket and its dispatch note.
- The SEM03B packet: contract.factored.json, owner-sections.md, requirements.json, interface-contracts.json and
  landing-boundary.md.
- Code read:
  - the SEM03A task-configuration registry, receipts and kernel ceiling;
  - the SEM01C intake (packets, receipts, use state);
  - `engine.execution` and `engine.scheduling` (KernelRuns/AcquisitionRunHandler as the bridge pattern);
  - ADMIN01B's dispatcher (`Invocation`, `with_handler`, `read_invocation`, `accepts_exhausted_root`);
  - PROOF03A's `MilestonePhases`;
  - the schema registry and validator;
  - the task-configuration workbench owner (the route pattern).

## Deferrals read

DEFERRALS was read in full: all 1856 lines, sequentially, by one read-only subagent. The rows it reported were then
reread directly. Two rows name SEM03B: D-SEM03A-6 (owner) and D-PROOF03A-3 (a) (one of several owners). Neither is
delivered whole, so neither is closed.

## Requirements

- **REQ-P2-SEM-0007** (sole owner):
  - Delivered, fixture-verified: model routing is an explicit versioned program. A task names one exact program
    version allowed by its policy. The broker never substitutes another gateway or a fallback, and it stops on a
    receipt requiring revalidation. Challengers and retries are bounded children of one root.
  - Owed (D-SEM03B-6): evaluating challenger programs, pruning losses, plan changes and provider substitution
    against independent truth. That belongs to the evaluator and PROOF04.
- **REQ-JOB-0002** (OPS04's; contribution only):
  - Delivered, fixture-verified: task-scoped agent assistance under evidence, tool, budget and abstention limits.
    There is no self-admission: the sink is `proposal_registry` only, `accepted_by` is null and canonical writes
    are refused.
  - Owed (D-SEM03B-4, D-SEM03B-6): the release chain (immutable tests, replay, independent approval, deployed
    artifact).

## Acceptance criteria

- **AC1 (fixture-verified): MET.**
  - The policy, method, tools, scope, budget and deadline are judged before any packet is read. The test counts
    zero packet reads on every refusal.
  - There is no URL tool. The sink tool `submit_proposal` is refused, and packet sections are data envelopes.
  - `canonical_write_authority` must be false.
  - A milestone task kind is 409 before the packet is read.
- **AC2 (fixture-verified): MET.**
  - Zero or missing caps dispatch nothing (proved on `Broker`; SEM03A refuses zero model caps at policy creation).
  - An unknown charge is blocked, and a paid call needs a bound within the cash reservation.
  - Attempts are kernel child jobs of the one root (PostgreSQL bridge test). A retry is another child of the same
    root.
  - Unknown outcomes hold the whole reservation, and remaining budget counts unknown attempts at their full
    reservation.
  - Challengers spend from the same task profile under the same root. Human work is not dispatched here (a
    `human_authored` method is never brokered); its one-root binding stays with D-SEM03B-6.
- **AC3 (fixture-verified): MET.** The trusted owner builds the O207 `DraftProductionV1` from the stored invocation,
  result, trace, usage and kernel job. It validates against O207 through an extended copy of the one registry. No
  route accepts a client draft. An unknown outcome produces no draft.
- **AC-UI (staging-verified): NOT MET, so met-engineered(D-SEM03B-2).** The direct HTTP leg is proved with the same
  handler:
  - the typed 503 without an owner; success, empty, unknown (503), stale (412), denied, conflict, outcome-unknown
    (partial) and immutable history;
  - the negatives: permission, tenant scope, schema, root, currentness, expected head and wrong kind.

  No panel is mounted (F-054), and staging is not authorized.
- **AC-AUTH (engineered): MET.** Every body interpreted here is a registered C202, D201 or C201 body read through
  `engine.schemas`, or the pinned O207 bytes (test oracle only). There is no summary in place of a body. A missing
  policy, program, packet or receipt blocks dispatch.
- **Universal:** see the evidence log and gap table.

## Plan

1. The library `engine.semantic_tasks`: vocabulary, records and seams, documents and decoders, the broker, the task
   store, the intake adapter and the kernel bridge.
2. The workbench owner `engine.workbench.semantic_tasks`: projection, owner, view and routes, plus the runtime wiring.
3. Tests: the library, the routes and the PostgreSQL bridge.
4. Mutants and fail-before.
5. Records.

## Test matrix

| behaviour | test file |
|---|---|
| admission before input, identity, head, scope, packet, references, kernel refusal, lost admission | test_invocation_admission.py (28) |
| caps, charge, paid, unknown spend, tools, sink, packet data, outputs, receipts, revalidation, no fallback | test_broker_attempts.py (32) |
| retry, remaining reservation, unknown outcome, cancel ready/running, head | test_retry_cancel_and_one_root.py (9) |
| DraftProductionV1 from actual records, accounting, trace, exact packet, no draft on unknown | test_trusted_production.py (9) |
| routes: 503, states, negatives, root binding, milestone 409, replay | workbench/semantic_tasks/test_task_routes.py (18) |
| one root on the kernel, retry child, unknown held, absent root | test_attempt_jobs_pg.py (4, guarded) |

## Evidence log

- `make setup`: exit 0. `engine.__file__` is the worktree.
- The Python half of `make lint` passes: ruff, format, mypy (557 files), the wire check, and the review checker
  (ruff, mypy strict, inventory, map and live all PASS). The frontend lint was not run, because no frontend file
  changed.
- Offline runs (`-m "not pg"`, one process each, after `pgrep`):
  - the new suites: 96 passed;
  - neighbours (architecture, use_policy, execution, scheduling, semantic_tasks, task_configuration,
    semantic_intake, evaluation_design, the workbench semantic_tasks, evaluation_design and task_configuration
    suites, review tests): 2180 passed and 1 failed. The failure was the disabled-kernel importer table, which now
    lists the new bridge, and that file then passed 9/9;
  - tests/engine/workbench plus architecture: 1917 passed.
  - final combined run (architecture, use_policy, execution, scheduling, semantic_tasks, task_configuration,
    semantic_intake, evaluation_design, the whole workbench, review tests): 3624 passed, 983 deselected, 0 skipped.
- PostgreSQL: `test_attempt_jobs_pg.py`, 4 passed, through the guarded runner (`--bound`; peak RSS 102 MiB; 35 GiB
  free). The first guarded run failed on a duplicate `worker_lease_pkey`: the job id was not scoped by the root
  ledger. That is fixed and is ADR-242 §5.
- Fail-before: the new tests on a `git archive` of 8c1ead49 fail at collection (`engine.semantic_tasks` is absent).
- Removal mutants: seven, each on its own `git archive` copy of HEAD under the session scratchpad. Each copy had
  `.venv` symlinked, `engine.__file__` asserted inside the copy, and was removed afterwards. **7/7 killed:**

  | mutant | failed |
  |---|---|
  | sink-tool refusal | 1 |
  | zero-cap meter | 4 |
  | method chosen before the packet | 14 |
  | cancel/retry head check | 2 |
  | profile packet binding | 1 |
  | canonical write refusal | 3 |
  | owner root binding | 1 |

## Fixes and changes outside the new modules

- `engine/task_configuration/__init__.py`: exports `MODEL_METHODS` and `TOOLS` (additive).
- `engine/workbench/{routes,runtime}.py` and `views/dispatch.py`: `SEMANTIC_TASKS_ROUTES`, `Runtime.semantic_tasks`
  (default `None`), the installed and connected checks, `OWNED_PURPOSES` and the dispatch branch.
- `tests/architecture/test_dependency_rules.py`, `docs/engineering/review/module-map.json` and
  `docs/engineering/architecture.md`: the new layer and its edges (workbench and test support may use it).
- `tests/engine/execution/test_disabled_kernel.py`: the importer table lists
  `engine/semantic_tasks/stepping.py`, and `Runtime.semantic_tasks` is asserted `None`. The intent is kept: every
  kernel importer is named by file. It is listed in ADR-242 and flagged here for the coordinator.
- No other existing assertion, fixture, digest or pinned byte changed.

## Gap table

| gap | disposition |
|---|---|
| Mounted panel (F-054) and AC-UI staging | D-SEM03B-2 |
| Durable task store | D-SEM03B-1 (with D-SEM03A-1) |
| Stored milestone association, phase cases through this handler | D-SEM03B-3 (D-PROOF03A-3 (a) note) |
| Deployed producer identity | D-SEM03B-4 |
| Dedicated G4 kind | D-SEM03B-5 |
| Sources, real providers, budgets, independent evaluation | D-SEM03B-6 |
| Executor side of model observations | D-SEM03A-6 note (ready to flip to PARTIAL as-of the PR) |
| Runtime grant | none (F-018; D-OPS02-1 note) |
| Dates from the clock | every date from `date -u` |
| PR checks | ci: pending (coordinator records at push) |
| AC layers | stated above |
| Living-record pins | none added |
| Protected records | DEFERRALS, PHASE LOG and the ADR set appended only |
| Gate words | none quoted or answered |
| BUILD_INDEX row 146 | added once the PR exists (PROOF03A precedent) |
| LEDGER CURRENT STATE | not edited (task instruction); PHASE LOG entry only |

## Evidence report

A semantic task runs only under its exact current policy and program, inside a reservation drawn from one recorded
root. Its method is chosen before anything untrusted is read. Its draft is produced by the trusted owner from what
the attempt actually recorded. Every unknown is held, never guessed. Synthetic fixtures and test doubles supply no
source, provider, runtime, human or production evidence.
