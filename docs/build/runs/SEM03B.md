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

## Repair round 1 (sem03b-fix1 from f31df2ab; ADR-243)

Harness: claude-code/claude-opus-5-5/subagent. Brief: briefs/sem03b-fix1.md. Inputs: the review
(`briefs/reports/review-sem03b/report.md`, 2 MAJOR, 11 MINOR) and the audit
(`briefs/reports/audit-sem03b/report.md`, 1 HIGH, 7 MEDIUM, 4 LOW, probes). The probes were copied into
tests as regressions with their assertions inverted; nothing was run from the probe folders.

### Corrections (dated 2026-12-29T14:14:21Z; earlier text kept as written)

- The AC2 bullet "Challengers spend from the same task profile under the same root" and the
  REQ-P2-SEM-0007 bullet "Challengers and retries are bounded children of one root" overstated the first run:
  challenger programs are not implemented (each task names one program; retries are children of one root).
  Challengers stay with D-SEM03B-6.
- The AC2 bullet "An unknown charge is blocked" held only for an unknown price before dispatch. An answered call
  whose charge was unknown took nothing from the cash left and its task succeeded with a trusted draft
  (MAJOR-1/HIGH-1); fixed by ADR-243 §1.
- AC3's "from what the attempt actually recorded" did not hold for support: the method's evidence was trusted
  as cited (MAJOR-2); fixed by ADR-243 §2.
- The PHASE LOG entry `2026-12-29T12:53:23Z — done — SEM03B # 146 …` puts the kind before the ID, so the
  validator parses no ticket ID for it and skips the done ↔ BUILD_INDEX check (review MINOR-11). It also records
  a first-run close as `done` before the BUILD_INDEX row and PR exist; a `done` marks a landed row. It is kept as
  written: read it as the first run's close, not a landing. The coordinator picks the kind it records at
  landing. This round's entry is `— SEM03B repair —` in the canonical shape.

### Finding verdicts

| finding | verdict | evidence (test) |
|---|---|---|
| MAJOR-1 / HIGH-1 unknown charge | FIXED | `test_unknown_charges.py` (5/5, 100/60, task hold, handler, store's own rule); PG `test_an_unknown_charge_is_held_by_both_owners` |
| MAJOR-2 / M7 trusted support | FIXED (rest D-SEM03B-7) | `test_trusted_support.py` (resolution, derived class, digest, contrary, join, review, scope, trace) |
| M2, MINOR-1/-2 receipts and exceptions | FIXED | `test_attempt_exceptions_and_receipts.py` |
| M3, MINOR-5 `submit_proposal` | FIXED | `test_the_sink_tool_is_refused_before_the_packet_is_read` (3 methods) |
| M4 milestone guard scope kind | FIXED | `test_a_milestone_scope_task_kind_needs_a_protocol`, `test_the_guard_judges_the_stored_policy_scope_first` |
| M5/M6, MINOR-8 cancel and limits | FIXED | `test_attempt_limits_and_discretion.py` (deterministic, tool-call and last-step cancel, deadline, wall seconds) |
| M8, MINOR-4 discretion | FIXED (assembly D-SEM03B-8) | `test_a_fixed_model_is_offered_no_tools_and_may_not_choose_one` |
| MINOR-3 lifecycle | FIXED | `test_the_lifecycle_is_an_exact_g4_state`, `test_a_retry_wait_task_cancels_at_once`, route cancel_requested test |
| MINOR-6 challengers | ROUTED | D-SEM03B-6 note; corrections above |
| MINOR-7 retries append | FIXED | `test_a_retry_appends_its_result_and_draft` |
| MINOR-9 test gaps | FIXED | M13 killed by `test_support_the_packet_does_not_hold_keeps_needs_evidence`; typed 503 posts the 3 commands; permission test uses a valid If-Match (403/404) |
| MINOR-10 SEM-C13 `{id}` | ROUTED | ADR-243 §11, D-SEM03B-9 |
| MINOR-11 PHASE LOG | FIXED | one canonical repair entry; correction above |
| LOW root/authority before packet | FIXED | `test_cited_refs_are_judged_before_the_packet_is_read`, `test_the_budget_root_is_judged_before_the_packet_is_read`, PG `test_the_root_is_answered_before_the_packet_is_read` |
| LOW lease key by root | FIXED | PG `test_the_attempt_lease_is_scoped_by_the_root` |
| LOW lost admission | FIXED | `test_a_lost_admission_is_reconciled_*`, `test_a_reconciled_refused_admission_stops_the_task` |
| LOW negatives | FIXED | `test_negative_or_untyped_usage_is_unreported`, `test_an_invalid_charge_bound_blocks_dispatch`, `test_a_negative_or_untyped_charge_is_an_unknown_spend` |
| D-SEM03A-6 | NOTE | ready for PARTIAL (coordinator flips) |

### Evidence log

- Offline (`-m "not pg"`, one process each, after `pgrep`): semantic_tasks + workbench/semantic_tasks 174 passed;
  workbench, execution, scheduling, architecture, task_configuration, semantic_tasks 2392 passed, 550 deselected.
- PostgreSQL (guarded runner, `--bound`, 36 GiB free): `test_attempt_jobs_pg.py` 7 passed (peak RSS 119 MiB).
- `make lint`: exit 0.
- Fail-before on a `git archive` of f31df2ab with the new tests and a copy-only import shim in the test support:
  every new regression fails (behavioural assertions: unknown charge `succeeded`, invented support `proposed`,
  receipt conflict raised, task stuck `running`, etc.); the PG three fail (kernel job `succeeded`, shared lease
  key, no `root_state`). Controls that pass on the base: the known-charge, adaptive-choice and handler-commit
  tests, the `-1` charge and the two already-held handler cases. Copy removed.
- Mutants (one `git archive` copy of HEAD at a time, `.venv` symlinked, `engine.__file__` in the copy, removed):
  - the reviewer's 20: 17 killed; M10, M15, M16 survive (equivalent, as the reviewer judged); M13 and M18 (now an
    offline handler test) are killed; M18 on PostgreSQL survives as equivalent (the broker reports
    `outcome_unknown` itself);
  - the auditor's report lists no mutants (its probes became the regressions above);
  - one removal mutant per fix: 39/39 killed (37 offline, 2 PostgreSQL). Five first survived (M01, the store's own
    hold, the stored policy scope, the check before output, the projection's `cancel_requested`) and are now
    killed by tests added in 6bd8d40c.

### Deviations

- None from the brief. Changed existing assertions (intent kept) are listed in ADR-243 and flagged to the
  coordinator.

## Repair round 2 (sem03b-fix2 from 1a57b42e; ADR-244)

Harness: claude-code/claude-opus-5-5/subagent. Brief: briefs/sem03b-fix2.md. Input: the focused re-review
(`briefs/reports/rereview-sem03b/report.md`, CHANGES REQUIRED: 2 MAJOR, 5 MINOR; probes
`probes/test_rr_probes.py`, `probes/test_rr_lease_pg.py`; mutants `tools/mutants.py`). The probes R1-R4, R10, L1
and L2 were copied into the tests as regressions with their assertions inverted; nothing was run from the probe
folder. No model, provider, paid or network call.

### Corrections (dated 2026-12-29T15:55:18Z; earlier text kept as written)

- Repair round 1's verdicts "MAJOR-1 / HIGH-1 unknown charge FIXED" and "MAJOR-2 / M7 trusted support FIXED"
  were each half true: the store recorded a trusted draft before the kernel's `finish` (MAJOR-A), and nested
  claim and edge evidence was never resolved (MAJOR-B). Both are fixed below. The D-OPS02-13 note of
  2026-12-29T14:14:21Z and ADR-243's Consequences sentence on support are corrected (DEFERRALS note, ADR-244).

### Finding verdicts

| finding | verdict | evidence (test) |
|---|---|---|
| MAJOR-A store vs kernel (heartbeat, root cancel, record after finish) | FIXED | `test_kernel_agreement.py` (staged until `succeeded`, refused finish in 5 kernel states, held not retried, unanswerable kernel, cancel while staged, heartbeat before every step, refused/failing heartbeat, model call after a lost lease, handler wraps the worker heartbeat); PG `test_a_long_attempt_heartbeats_and_succeeds` (L1 +), `test_a_step_past_the_lease_is_held_by_both` (L1), `test_a_root_cancel_mid_attempt_is_seen_at_the_next_step` (L2), `test_a_finish_refused_after_the_attempt_records_nothing` |
| MAJOR-B nested evidence (R1-R3) | FIXED (rest D-SEM03B-7) | `test_nested_evidence.py` (default fixture, journey edge, derived edge class both roles, edge scope, claim support/contrary, claim class, claim scope, `scope_within` table) |
| minor-1 recheck exception (R10) | FIXED | `test_an_exception_in_the_recheck_is_recorded_and_follows_g4`, `test_a_recheck_failure_can_be_cancelled`, `test_a_configuration_failure_in_the_recheck_is_recorded` |
| minor-2 lost admission action | FIXED | `test_a_lost_admission_offers_the_retry_that_reconciles_it` (route) |
| minor-3 whole-item matching (R4) | FIXED (locator-to-capture binding: D-SEM03B-7) | `test_nested_evidence.py` (schema not a catalog capture's representation, schema capture through schema, schema version, receipt every member, SHA-256 only, contrary/support locators by role, through the broker) |
| minor-4 PG roots quarantined | FIXED | `test_attempt_jobs_pg.py` `_worker` uses `PayloadHandlers`; `accept` root asserted `ready` |
| minor-5 pricing seam raising | RECORDED | ADR-244 §7 (conservative, intended) |

### Evidence log

- Offline (`-m "not pg"`, one process at a time after `pgrep`): semantic_tasks + workbench/semantic_tasks 224
  passed (final head); semantic_tasks, workbench, execution, scheduling, architecture 2305 passed, 554 deselected
  (before the last added test).
- PostgreSQL (guarded runner, `--bound`, 26 GiB free): `test_attempt_jobs_pg.py` 11 passed (peak RSS 131 MiB).
- Fail-before on a `git archive` of 1a57b42e with the new tests and support (a copy-only shim stands in for
  `LeaseLost`, `packet_evidence` and `scope_within`): all 49 new offline regressions fail; of the PG file the 4 new
  tests fail and the 7 existing pass (with the new `accept` root and payload routing). The later
  `test_a_control_settles_before_it_judges_the_head` fails there too. Copies removed.
- `make lint`: exit 0.
- Mutants (one `git archive` copy of the head at a time, `.venv` symlinked, `engine.__file__` in the copy; offline
  with plain pytest `-x` over semantic_tasks + workbench/semantic_tasks, PostgreSQL through the guarded runner;
  copy removed):
  - the re-reviewer's 18 (M4-M6, M11 and M18 re-anchored on the changed code): 18/18 killed;
  - one removal mutant per fix of this round (A1-A22: heartbeat in the guard and the handler, the kernel
    question, success-only recording, in-flight states, settling on reads and controls, nested resolution and
    scope, `scope_within` lists and scalars, representation binding, opposed locators, schema version, SHA-256,
    receipt in every member, recheck exceptions, the projection's retry, the `LeaseLost` wrap, the PG root kind):
    22/22 killed. A21 (controls never settle) first survived; `test_a_control_settles_before_it_judges_the_head`
    now kills it.
  - total 40/40. Script and output: scratchpad `sem03b-fix2-tools/` (not committed).
- Validator (pinned script): tree mode no violations (19 warnings, none in files this round added);
  `--range 1a57b42e..HEAD` no violations (2 record dates, 230 changed protected lines judged).

### Deviations

- None from the brief. Changed existing assertions (intent kept) are listed in ADR-244 and flagged to the
  coordinator. L1 uses a 1 s lease and short real waits, because the kernel takes no clock (its lease runs on
  the database's time); nothing waits 60 s.

## Repair round 3 (sem03b-fix3 from b0bc1a1d; ADR-245)

Harness: claude-code/claude-opus-5-5/subagent. Brief: briefs/sem03b-fix3.md. Input: the second focused re-review
(`briefs/reports/rereview2-sem03b/report.md`, READY WITH MINORS: 3 MINOR, 2 nits; probes P3, P4 in
`probes/test_zz_rr2_pg.py`, Q1 in `probes/test_zz_rr2_probes.py`; mutants `tools/mutants2.py`). P3, P4 and Q1 were
copied into the tests (Q1 inverted, with `locator_ids` filled); nothing was run from the probe folder. No model,
provider, paid or network call.

### Corrections (dated 2026-12-29T18:04:50Z; earlier text kept as written)

- Repair round 2's MINOR-3 verdict ("a packet `contrary` item is never support") held only when `locator_ids`
  did not list the locator too (re-review 2 MINOR-2); fixed below. Its MAJOR-A verdict held for attempts that
  ran, not for an attempt no worker claimed (re-review 2 MINOR-1); fixed below. The D-OPS02-13 note of
  2026-12-29T15:55:18Z is narrowed by a dated note.

### Finding verdicts

| finding | verdict | evidence (test) |
|---|---|---|
| MINOR-1 store follows the kernel before a claim (P3, P4) | FIXED | `test_kernel_agreement.py` (`test_a_job_the_kernel_ended_before_any_claim_ends_the_attempt`, 5 kernel states × read/list; `test_a_retry_wait_task_under_a_closed_root_shows_the_kernels_reason` ×3; `test_an_unanswerable_root_keeps_retry_offered`); route `test_a_retry_wait_task_under_a_closed_root_offers_no_retry`; PG `test_a_root_cancelled_before_any_claim_ends_the_task_as_the_kernel_did` (P3), `test_a_retry_wait_task_under_a_cancelled_root_offers_no_retry` (P4); D-OPS02-13 note |
| MINOR-2 opposed locator via `locator_ids` (Q1) | FIXED (locator-to-capture binding still D-SEM03B-7) | `test_an_opposed_locator_also_in_locator_ids_is_never_this_roles` (both directions) |
| MINOR-3 nested role (N8) | FIXED | `test_nested_contrary_is_judged_as_contrary`, `test_nested_support_is_judged_as_support` (claims and edges, through the broker) |
| nit: DB connection under the store lock | FIXED | `test_the_kernel_is_asked_outside_the_store_lock` (read, list, control); `test_a_staged_answer_is_applied_only_if_nothing_changed`, `test_an_unclaimed_answer_is_applied_only_if_nothing_changed` |
| nit: heartbeat slack | FIXED | PG `test_a_long_attempt_heartbeats_and_succeeds`: 2 s lease, 4 × 0.8 s waits (1.2 s slack per renewal) |

### Evidence log

- Offline (`-m "not pg"`, one process at a time after `pgrep`): semantic_tasks + workbench/semantic_tasks 248
  passed, 13 deselected (final head); architecture + workbench/semantic_tasks 381 passed.
- PostgreSQL (guarded runner, `--bound`, 30-32 GiB free): `test_attempt_jobs_pg.py` 13 passed (peak RSS 122 MiB,
  final head).
- Fail-before on a `git archive` of b0bc1a1d with the new tests and test support (guarded runner): 18 offline
  regressions fail (P3 offline ×10, closed root ×3, unanswerable root (no `root_closed` there), the lock probe
  `[False, False, False]`, Q1 ×2, the route); both new PG tests fail (P3 `'ready' == 'cancelled'`, P4 no
  `root_closed`); the 11 existing PG tests pass. The four nested-role tests pass there (the shipped role was
  already correct: they kill N8). The two later "nothing changed" tests were added after the fail-before run and
  are mutant-killers (R10, R11). Copy removed.
- `make lint`: exit 0.
- Mutants (one `git archive` copy of the head at a time, `.venv` symlinked, `engine.__file__` in the copy; offline
  with plain pytest `-x` over semantic_tasks + workbench/semantic_tasks, PostgreSQL through the guarded runner;
  copy removed):
  - the re-reviewer's 19 (N3, N5 re-anchored on the split settle): 18/19 killed, N8 included. N9 (`if member !=
    opposed` → `if True`) survived as an equivalent mutant once the opposed list is subtracted; the filter was
    then removed (one union, then the subtraction), and R8 kills the subtraction's removal;
  - one removal mutant per fix (R1-R12: admitted attempts asked, the unclaimed answer applied, cancelled/dead
    letter as no-effect, the root asked, its answer kept, shown only in `retry_wait`, the projection's reason,
    the opposed subtraction, the kernel asked outside the lock, both "nothing changed" checks, the PG root
    cancellation read): 12/12 killed;
  - total 30/31 (one equivalent). Script and output: scratchpad `sem03b-fix3-mut/tools/` (not committed).
- Validator (pinned script): tree mode no violations (19 warnings, none in files this round added);
  `--range b0bc1a1d..235e130e` no violations (0 warnings, 2 record dates, 185 changed protected lines judged).

### Deviations

- None from the brief. Changed existing assertions (intent kept) are listed in ADR-245 and flagged to the
  coordinator: the heartbeat test's lease and waits, and `FixtureJobs` answering `ready` for an unclaimed job.
  Admission (`register`) still runs under the store lock (ADR-245 §4); the nit named `_settle` only.
