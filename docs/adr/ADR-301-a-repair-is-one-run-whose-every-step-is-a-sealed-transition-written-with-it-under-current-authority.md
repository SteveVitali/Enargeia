# ADR-301: A repair is one run whose every step is a sealed transition, written with it under current authority

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04B (158)
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016 (consumer only), REQ-P2-ADMIN-0014, REQ-P2-ELE-0005
- **Spec:** `docs/design/engine-phase2/09_resolution_maintenance.md` ("09") §7.3; `docs/2_canonical_design_spec_v0.9.1.md` ("canonical") §13; `D202-contracts.json` `RepairRun`, `RepairTransition`,
  `x_repair_transitions`; `engine_storage.sql` `repair_run`, `repair_transition`

## Context

Four tables were installed and nobody wrote them. The dispatch note says that "the schema has no table of allowed state pairs". It has one: `docs/design/engine-phase2/D202-contracts.json#/x_repair_transitions`, with guards and
resume targets. This record uses it as the source.

## Decision

### 1. One writer

`engine.repair_runs` is the only package that writes `repair_run`, `repair_transition`, `repair_action` and `repair_outbox`. The artifact kinds `RepairPlan`, `RepairContainment` and `RepairTransition` are reserved to its
producer seal. It is a library: no route, worker or grant, and nothing constructs it in the shipped runtime.

Each write runs in the caller's open transaction, under a savepoint, in this order:

1. `require_effect_authority` of the acting job: control, lease, fence, cancellation generation, deadline, root.
2. The run's row lock, joined to the run's job by tenant and scope, and the check that the acting job has the run's root.
3. The answer of a step recorded before, or compare-and-set at exactly the revision that the caller read.
4. What the step rests on, asked of its owners (ADR-303, ADR-304).
5. The sealed transition, the run, its actions and outboxes, then a read of what was written.

`transact` gives one step a SERIALIZABLE transaction of its own.

### 2. The table

`transitions.PAIRS` holds every allowed pair with its source. Every other pair is refused by a name of its own; a test goes through all 240.

| from | to | source | needs |
|---|---|---|---|
| (none) | requested | `initial` | the plan with its containment |
| requested | contained | `normal` | a barrier that stands, or a containment that says none is needed |
| contained, planning, planned | the next one | `normal` | evidence |
| staging | ready | `normal` | the impact, where something rests on it (ADR-302 §4) |
| ready | committed | `normal` | the group that accepted the named change |
| ready | propagating | `normal` | a control or comparison receipt |
| committed | propagating | `normal` | evidence |
| propagating | completed | `normal` | ADR-304 §1 |
| requested to ready | each interrupted state | `precommit_interrupts` | an owner and a next action |
| committed, propagating | blocked_authority, blocked_evidence, deferred_budget, failed | `postcommit_interrupts` | an owner and a next action |
| each interrupted state but cancelled | contained | `resume_targets` | undecided; a barrier; after `stale` a new plan |
| the same | propagating | `resume_targets` | decided; a barrier |

**Ours, marked `reading` in the table:**

- The source names resume targets and not the states they start from. Each interrupted state but `cancelled` resumes.
- A control-only or unchanged repair that has its receipt follows the postcommit words. The source gives it the resume target `propagating` and does not say which interrupts it has.
- An interrupted run that is undecided may be cancelled. Without this, a repair whose job has ended could never be handed over.
- A `stale` run may resume to `propagating`, when the change that it named turns out to have been accepted.

### 3. Decided

A run is *decided* by an accepted group, a control receipt or a comparison receipt. The body has no member for the last two before completion. The transition from `ready` to `propagating` has the receipt first in its evidence,
and the column `control_receipt_ref` has it for a control-only one. Every read compares the two.

What a step rests on by its kind stands first in its evidence: the change, the receipt, the barrier, the new plan, or the last transition of a replacement.

### 4. Replays and lost answers

A replay is judged like a first call: authority, scope and root first. Then the last transition must be exactly this step: evidence, actor, owner, next action, checkpoint, receipt, plan and effect. Owners of receipts are not asked
again, because nothing is written. A step before the last one is `repair_revision_stale`. The same `request` is answered by the run as it is now.

A COMMIT that does not answer is `RepairOutcomeUnknown`. It says that the effect was not looked up. `find_repair` looks it up by root and effect key, also a key that was superseded since.

### 5. Who may read or change a run

A run has no tenant column. Its job has. Each statement asks for the tenant and the scope of the caller's context, through `j1_contract.job`. Anybody else's run is `repair_absent`.

**Row security does not hold here, and this ticket cannot prove that it does.** Neither the four tables nor `j1_contract.job` has any, and the SQL is byte-pinned. The statements are the only wall. D-RES04B-3 owes the second one.

### 6. Bounds

1,024 references of a transition or an action; 1,000 actions; 256 outboxes; 1,000 transitions, the last place kept for the end; 100 rows of a page; 900,000 octets of a record. Each is checked before the work.

### 7. Every member

| `RepairRun` | judged or written |
|---|---|
| `run_id`, `effect_key`, `owner`, `next_action` | the caller's, bounded; `next_action` required when interrupted |
| `plan_ref`, `supersedes_effect_key`, `request_fingerprint` | from the plan and `repair-effect/1`; equal to the last transition |
| `root_job_id`, `root_budget_id` | from the acting job's root; never changed |
| `attempt` | 1; one more at each resume; 1 again under a new plan |
| `state`, `state_revision`, `last_transition_ref`, `last_transition_at` | from the transition |
| `containment`, `barrier_ref` | from the containment and the barrier's owner |
| `frontier_ref` | the caller's checkpoint; stored, never resolved |
| `processed_effect_count`, `remaining_effect_count` | counted from the actions at each transition; no caller states one |
| `commit`, `commit_vector`, `commit_group_receipt_ref`, `outbox_refs` | from the accepted group; `commit` only of a single member |
| `completion_kind`, `completion_receipt_ref` | from what decided the run |

| `RepairTransition` | judged or written |
|---|---|
| `run_id`, `revision`, `from_state`, `to_state`, `expected_prior_revision` | the run and the step; a history with a gap is refused |
| `job_id`, `fence`, `cancellation_generation` | what the kernel answered |
| `root_budget_id`, `plan_ref`, `effect_key`, `request_fingerprint`, `supersedes_effect_key` | the run's |
| `evidence_refs` | at least one reference; never resolved, but for what the step rests on |
| `actual_at` | the database clock |
| `actor_ref` | the caller's word, compared in a replay |

An outbox row has no version and no digest. `outbox_refs` name it at version "1" with the digest of the group receipt that lists it.

### 8. Expected values that changed

These existing assertions changed, with their intent kept: the lists of who holds a producer seal and who imports it (`test_producer_seals.py`), the readers' constructors in tests, which now name the holds (ADR-302), and the names
allowed in the disabled-kernel test.

## Consequences

- A run can be rebuilt at any revision from its transitions. Action states are not: only their counts are in the run's body.
- A step costs a savepoint, about ten statements and one read back.

## Alternatives considered

- **Replaying any earlier step.** Refused: the answer would be the run as it is now, which that step did not make.
- **An exception to the root for a coordinator.** Refused: canonical §12 gives it "no independent write authority".

## Revisit trigger

RES04E mounts these calls, or the storage owner adds row security to the repair tables.
