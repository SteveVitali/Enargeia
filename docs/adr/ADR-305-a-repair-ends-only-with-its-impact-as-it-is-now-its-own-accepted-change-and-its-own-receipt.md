# ADR-305: A repair ends only with its impact as it is now, its own accepted change and its own receipt

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04B (158), repair round 1, branch `res04b-fix1` from 7903e34f
- **Amends:** ADR-301 to ADR-304. Where they differ, this one is right.
- **Requirement ids:** REQ-TIME-0003, REQ-P2-ELE-0005, REQ-P2-ADMIN-0014
- **Spec:** 09 §7.2, §7.3, §7.5; canonical §11.4, §12, §13; D202 `x_repair_transitions`. "09" is `docs/design/engine-phase2/09_resolution_maintenance.md`; "canonical" is `docs/2_canonical_design_spec_v0.9.1.md`

## Context

A completed run holds nothing. A control-only repair that held everything could be completed without any proof of its impact, and so let go of records that nobody had looked at. Two runs could also end by one accepted change. An independent
review found 2 major and 9 minor points, and an audit 1 high, 8 medium and 12 low. All are answered here.

## Decision

### 1. The impact at the end

`propagating → completed` of any containment that holds something needs its impact, as does any repair by a change of meaning or by a comparison. The plan must say that its impact is complete, and `Impacts.now` (over `DependencyGraph.impact_now`) must say so at the **last commits**, not
at the plan's base. Whatever is reached then has to be a root of the plan, a node that it names as held, or a node in a scope that it holds. Otherwise the step is `impact_grew`.

*An acceptance between that read and the COMMIT.* The completion first locks, `FOR SHARE` and in ascending order, each scope in which the tenant has an accepted group. An acceptance locks and moves the rows of its scopes, so it waits for the
completion. If it committed after the completion's snapshot, the completion fails to serialize, and `transact` runs it again. One thing is not covered: the first group ever in a new scope of the tenant. It is ordered after the completion.

**No kind of repair can be completed today.** ADR-302 §4 said that a control-only repair that holds everything can. Now it needs the impact too, and no consumer domain answers (D-RES04A-3).

**A dead end.** A run that has its receipt and whose impact then grew cannot get the new plan version that it needs. D202 lets a decided run resume at `propagating` only. It stays open and holds (D-RES04B-11).

### 2. One change, one run

- At `ready`: refused if the key of the change was already accepted under the root (`change_already_accepted`), or if another run ever named it (`change_is_anothers`). That includes a cancelled run, so whoever takes over names its change under a new key.
- At `committed`: refused if another run has recorded the group (`group_is_anothers`).
- "Accepted" means the same key **and** fingerprint. If the key was accepted with other content, the run's change never was and never will be. The run may become `stale` or `failed`, get a new plan or be handed over, and holds until then.
- Completion looks for the named change whose group the run recorded.

Two writers under one root wait for each other at the root's ledger row, which the kernel locks. `transact` is SERIALIZABLE. A caller that mixes isolation levels in its own transactions has only the lock.

### 3. Receipts and answers of owners

- A control receipt names the exact barrier: kind, ID, version and digest. After a new barrier version its owner has to answer with that one.
- An answer whose members are missing or of another type is no answer.
- `permission_restoration` is no control cause. The storage wants a barrier for `control_only`, and a restoration has none: `restoration_names_no_barrier`. Unless a meaning changes or a comparison finds nothing different, it has no way to end (D-RES04B-10).
- `PropagationLayers` looks through all evidence for the current revision of an F6 run, and gives no answer while that run's impact is incomplete or when two runs differ. F6 shows which artifacts a layer worked on. It does not show that
  a layer covered the scope of an action: its `impact_scope` is that of its barrier. So **an action without a target is never answered** (D-RES04B-12). P08 counts as told only if every recipient duty of the run is fulfilled.

### 4. What a run keeps

| what | rule |
|---|---|
| checkpoint | stays until a step gives another; a new plan clears it unless the step gives one |
| run ID | refused at the request if its last possible transition ID would be too long (over 241 octets) |
| history | 1,000 places. Each step leaves room for what may have to follow: 1 behind `propagating`, 2 behind `committed` or an interruption, 3 behind any other. So a decided run that was interrupted can resume and complete |
| request | owner and next action are part of it: another one is `effect_conflict`. Revision 0 records them as a `RepairRequest` reference in its evidence; nothing is stored under that name |

### 5. Who takes over (corrects ADR-304 §4)

ADR-304 said that a replacement must have another root. The design says only "new corrective job". It is another **run**, of another **job**; the root may be the same. It has the same trigger, `trigger_ref` and cause, stands contained, is not over and holds
as much, closed domains included. It has every action that the old run declared, also those that only a planner called `not_applicable`. One that was owed may not be called `not_applicable`, and keeps its evidence, so that a failure stays known.

A free cancellation, of a run that holds and owes nothing, may rest on the planner's word alone: actions that the plan called `not_applicable` were never confirmed by the owner of their layer.

### 6. What is believed of the rows

- **`StoredHolds`**: a run is over only if its row and its body both say so. The plan is compared with its digest and with its reference in the run. A difference raises, and then nothing is told. *Cost*: each pass digests the plan of each open run. That is
  0.4 ms for a plan of 6 kB and 38 ms for one of 888 kB (this Mac), so at most 1.2 s for 32 plans of the largest size. It also reads the state from the body of every run of the tenant that is over.
- **Receipts**: the kind of the receipt that the deciding transition names tells control (`ControlReceipt`) from comparison (`ComparisonReceipt`). `control_receipt_ref` and `completion_kind` have to agree with it.
- **Actions**: the stored ones are exactly those of the current plan, with its targets and scope. A new plan has to carry every action, so none exists that only an earlier plan declared, and none has to be told apart.
- `record_action` writes the run's row too. A completion that read the actions before that fails to serialize instead of missing one that was opened again.
- `transact` refuses work that ended, left or broke its transaction (`transaction_left`). COMMIT of an aborted transaction answers without an error, so a swallowed one would have been told as done.
- A plan is bounded before it is copied, and its octets are counted before it is judged.

### 7. What became of an effect

09 §7.5 and canonical §11.4 append to `operation_effect_outcome`. A repair effect gets one row when it ends, and a replay writes none:

| outcome | `outcome_ref` |
|---|---|
| `completed` | the completion receipt: the group receipt, control receipt or comparison |
| `cancelled` | the sealed transition that cancelled the run |
| `superseded` | the sealed transition that installed the new plan |

### 8. Corrections of ADR-301 to ADR-304

- **ADR-302 Consequences**: an open repair withholds what its plan does not call clear. That is everything only if its impact is unproven or its containment is whole.
- **ADR-302 §1, §5**: `closed_domains` blocks nothing in a reader yet, because no reader names a domain when it asks.
- **ADR-302 §3**: more paths do not ask: the read of a native handle (`engine/native_handles/reads.py`), the inspection of native batches (`engine/workbench/native_acceptance/`), and the act and replay of a normalization. The last answers only with a reference.
  To refuse it would stop all normalization of a tenant while any repair is open, so it is not a small change. Its owner is RES04C (D-RES04B-1).
- **ADR-301 Alternatives, ADR-304 Spec**: "A coordinator has no independent write authority" is canonical §11.4.
- **Barriers**: an artifact-set barrier covers the roots and the held nodes that it names. What the plan does not know, or what was accepted since, only the hold withholds, and only from the readers that ask it.
- **ADR-304 §8**, "every guard has a test", was wrong: 14 of the auditor's 18 mutants survived, and 5 of the reviewer's points were guards without a test. Each was given one; the run ledger says which mutants have run.

### 9. Tests

The lifecycle cases now run twice: over rows in memory (`tests/support/repair_rows.py`) and on PostgreSQL. Its docstring says what it does not judge: SQL,
most constraints, the kernel's authority, acceptance, locks and races. Races, serialization and a swallowed database error have cases on PostgreSQL only.

Landed assertions that changed, with their intent kept:

| test | change |
|---|---|
| the cancellations with a replacement | the heir is another job's |
| `test_an_impact_that_nobody_proves…` | everything held and no meaning changed: `ready` as before, and the end is now refused |
| `test_a_group_of_the_same_key_with_another_content…` | the refusal stays; the run then has a way out |
| the F6 layer cases | their actions name a target |
| cases that complete a repair by control | their plan says that its impact is complete, and the fixture owner answers |

## Consequences

- With the owners that have landed, no repair ends and no F6 run settles a whole-scope action. Repairs stay open and hold.
- Two accepted corrections of one source need two effect keys, also after a handover.
- A completion makes each acceptance of its tenant wait until its COMMIT.

## Alternatives considered

- **Reading the impact again at the plan's base.** Refused: it can never see what was accepted since.
- **Answering an action without targets from the barrier's scope.** Refused: the scope of a barrier says what is withheld, not what a layer worked on.
- **A new plan for a decided run.** Refused here: the table of pairs is the design's (D-RES04B-11).

## Revisit trigger

The operator answers D-RES04B-5 or -11, a consumer domain answers for its impact, or F6 states the coverage of a layer.
