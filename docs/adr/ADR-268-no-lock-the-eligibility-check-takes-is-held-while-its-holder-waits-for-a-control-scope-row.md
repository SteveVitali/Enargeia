# ADR-268: No lock the eligibility check takes is held while its holder waits for a control scope row

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** SEM04E (151), repair round 2, branch `sem04e-fix2`
- **Requirement ids:** none stamped (contributor only)
- **Spec:** D201 `x-semantic-rules` /5 and the installed `temporal_extent` CHECK; C202 `semantic_constraints_not_proved_by_json_schema`; 07 §6.2 `activate`; G4 §3
- **Amends:** ADR-246 (run admission); ADR-247 (staging and settlement); ADR-223 §1 (store calls under the registry lock); ADR-267 §3 (lock order), §4 (order in time), §7 and §8 (extent bridge); ADR-265 §6 (lock text)

## Context

The re-review of 5a21c3d6 (1 major, 5 minor) found a hang. The check locks control scope rows and then asks
in-process owners, which take their own locks. `EvaluationRuns.admit_run` held its lock while the execution kernel
waited for a scope row. Each waited for the other. PostgreSQL sees only the wait for the row, so it aborts neither.

## Decision

### 1. The rule, and where it was broken

The check asks its owners while it holds scope rows. So a lock those owners take is never held while its holder
waits, without a bound, for a control scope row.

**`EvaluationRuns`** (`engine/evaluation_runs/registry.py`). The kernel is asked outside the registry's lock, in all
four places. The re-review named two of them. This round found the attempt's heartbeat, which `stage` called under
the lock, and `settle`, whose read of the outcome waits for no row but opens a connection.

| guarantee | how it holds now |
|---|---|
| One command registers one job (ADR-246) | The run ID and the effect key are functions of the command, and the kernel's registration is idempotent. A second call with the same command waits for the first admission to end, then is judged again and meets the present `identifier_exhausted` |
| A retry or a lost answer finds the job | Nothing is recorded when the answer is lost. The retry computes the same run and effect key, and the kernel answers with the same job |
| A charter superseded meanwhile is refused | `_judged_admission` holds every rule the registry judges itself. It runs before the kernel is asked and again, under the lock, before the run is recorded, with the same codes |
| A root exhausted meanwhile is refused | `register` judges the root again in its own transaction, as it did before |
| A job registered for a run that is then refused is named and runs no step | `refused_admissions` lists its run, job, code and operation. No run is recorded, so its handler stops at `run_absent` before any step. The entry leaves the list when the same command is admitted later |

Asking outside the lock needs two rules that the lock used to give:

- **A job may be claimed before its run is recorded.** `stage` waits for that run's admission to end. The wait releases
  the lock and is bounded (30 s, then `unavailable run_admission_pending`).
- **Two attempts may stage at once.** `stage` judges the run again before it keeps a result, and an attempt never
  replaces what a later one staged (`conflict attempt_superseded`). `settle` applies the kernel's answer, which is final
  once given, to the run as it then stands.

**`PolicyRegistry` over `DatabaseRecordStore`** (`engine/use_policy/durable_records.py`), found by this round's
search. A policy write holds the registry's lock while its store waits for the registry scope's row. The check
reaches that lock when it judges a mapping proposal: its evidence view is judged under current use, which reads the
policy snapshot. The registry's lock has to stay around store calls, because one connection serves them all
(ADR-223 §1). So the wait is bounded instead: a write waits at most 5 s for a lock (`LOCK_WAIT`) unless its connection
sets its own bound. Past it the write is refused with the present `StoreUnavailable(unknown=False)`: nothing is
stored, the registry keeps serving and the same write may be made again. A nested write gives the caller's setting
back. A lock held by a caller of a policy write, such as the admission desk's, is bounded by the same wait.

**The other owners behind the check** hold their locks only over their own maps: programs, manifests, emission rules,
semantic rules, mapping and join proposals, profiles, packages and task configurations. The bulk plan store asks
nobody under its lock.

**Seams with no landed implementation** are asked under a lock, or by the check itself while it holds rows. Moving
them out of a lock would not help the second case. The rule for them: answer without waiting for a control scope row,
or for a lock whose holder may wait for one.

- `RunArtifacts`, `RunObservations` and `LockEvidence` (evaluation runs); `ReviewerAuthorities`, `EvidenceAccess` and
  `CitedReferences` (evaluation design). Their docstrings state the rule.
- `References`, `NativeBatches` and the desk's control witness behind an evidence view (semantic intake). The landed
  native batch read takes no lock. The landed release witness does lock its scope row, on its own connection, so it
  must not be the witness of an evidence judgement. D-SEM04E-7 states the rule for these.

**Same shape, not reached by the check.** `semantic_tasks` (`invoke`, `retry`), `acquisition` and `discovery` register
kernel jobs under their own locks. No path of the check takes those locks today. D-SEM04E-7 records them with their
owners.

### 2. A point, and the predecessor

- **Point.** A point has both ends known, both equal and `closed_point` bounds. The handler compares the upper end's
  state for every shape. Before, a point whose end was unknown, or another instant, was accepted.
- **Predecessor.** The activation that a new one replaces joins the order in time: it was recorded, and took effect,
  no later than the promotion that cites it. Its store states when it recorded it (`recorded_at_unknown` otherwise).

### 3. Where the journey's own evidence falls

ADR-267 said that the pinned journey names no source. Its approval names none, but its evidence views name four
sources and two representations. An honest `placed` answer is therefore refused `scope_beyond`. The fixture's default
answer copies the approved scope and stands for no owner; its docstring now says so.
`test_scope_of_the_journeys_own_evidence.py` pins the refusal, and the acceptance once an approval names what the
evidence came from. What the pinned approval should have named is the operator's to say (D-SEM04E-5 (18)).

**Nobody states** which relation class, consequence class or population one assertion falls in. No landed record
carries them for an assertion, so `placed` cannot be answered from stored facts today (D-SEM04E-4).

### 4. What the locks are

- **Rows, then generations.** Every control scope row is locked first, ascending. Each scope's generation is asked
  after that, with every row held. Before, a generation was asked between two rows.
- **Strength.** A store takes `FOR SHARE` on what it reads, and `FOR UPDATE` on the slot row that the caller is about
  to write. `ActivationStores.active` is told which by `activating`. A shared lock there would let two activators each
  wait for the other's upgrade. A SERIALIZABLE transaction needs no row lock.
- **Savepoints.** Rolling back to a savepoint set before the check releases its locks, though the transaction is the
  same. `confirm` takes every row and store lock again and judges everything again, so it holds after such a rollback.
  A caller that rolled back and does not call `confirm` holds nothing.

### 5. Rulings and readings recorded

- D-SEM04E-5 gains two consequences of what the check already does. A promoter who no longer holds the release role
  ends the activation. So does an evaluation locked again after the promotion.
- D-SEM04E-6: (1) goes to SEM04A and an operator decision. (7) goes to the evaluation run owner, as D-EVAL02A-10.
  (6) stays for REC.1: SEM01B owns the profile that states the interval, and no packet names who judges it.

### 6. Existing assertions changed

Each keeps its intent.

| test | change |
|---|---|
| `test_assertion_scope_and_origin.py`, `point()` | A point now has its upper end known and equal. The old value was the reported defect |
| `test_port_arguments.py`, the question `active` | It also expects `activating` |
| `test_owner_answers.py`, the unconnected `active` | It passes `activating` |
| `test_control_and_confirmation.py`, the order of questions | The generation is no longer left out of the order |
| `tests/support/semantic_eligibility.py`, `succeeding` | The predecessor is recorded and effective before the promotion that cites it |

## Consequences

- A check and an admission, a heartbeat, a settlement or a policy write no longer wait for each other without end.
- A policy write that meets a long check is refused after 5 s and must be made again. Policy reads wait up to 5 s
  behind it.
- An admission may leave a named job whose run was refused. It uses its place in the budget root until the kernel
  ends it, as a lost answer already could.
- Whoever implements a seam above must follow its contract. No test can show that for an owner that does not exist.

## Alternatives considered

- **Lock the registry before the rows.** The check would have to take every owner's lock first, in one order shared by
  all their writers. It does not know them all.
- **Read the kernel's state without its row lock.** The kernel locks the row so that the policy epoch it judges stays
  true.
- **Refuse a policy write at once (`NOWAIT`).** Two ordinary writers of one scope take turns today, and one of them
  would fail.
- **Take the policy lock out of store calls.** ADR-223 §1 put it there because readers and writers share a connection.

## Revisit trigger

A durable owner behind the check (D-SEM02B-1, D-EVAL02A-1), a second connection for the policy store's reads, or any
path by which the check reaches a registry listed in D-SEM04E-7.
