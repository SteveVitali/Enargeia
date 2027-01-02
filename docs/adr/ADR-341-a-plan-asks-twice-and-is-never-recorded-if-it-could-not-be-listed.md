# ADR-341: A plan asks twice, and is never recorded if it could not be listed

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A (repair round 2)
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §0.5; 08 §5 step 1; ADR-335 §3; corrects ADR-340 by section (§5 below)

## Context

A focused re-review of repair round 1, by reading, closed the major finding and found four small defects that the repair brought in, three nits and five sentences that said too much. All are true.

## Decision

### 1. Nobody waits for long work (N1, N2)

A plan asked who may, and then kept the control row, the cancellation, the lease, the job and the ledger locked while it read the records, made six files and proved the set. A barrier, an accepting writer and a renewal of the lease had to wait for all of it.

Now `plan` does what `seal` did: it asks, gives every lock back, works, and asks again right before it records. **During the work it holds the lock of the scope's sets and no other.** For that the plan is made first and recorded last; an insert alone would hold the control row against an accepting writer, through its foreign key.

What came meanwhile is seen by the second question. Four cases on PostgreSQL say so, two for each: a barrier and a cancellation from another connection wait for nothing and stop the work.

The first question of a plan decides nothing that the second one would not. It is there so that the library does no work for somebody who may not store, and has no mutant.

### 2. The same way on for who takes each step (N3)

`plan(..., differing=plan.ref)` is what `write` does by itself after `StagedDiffers`: a new plan, counted as a fault of the store. It changes nothing unless that plan is still the last one. Who says it without having seen it uses up one of the eight.

### 3. Every plan can be listed (N4)

A new plan is refused, `segment_exceeds_bound`, if the scope has as many as `staged` lists (`Bounds.plans`, 10,000, of one tenant). The last plan can still be gone on with. So no file is ever at a location that the list cannot tell. A scope that comes to this needs larger bounds; an installation with smaller ones than the writer's gets a refusal and no shorter list.

### 4. The rest

| | |
|---|---|
| N5: `stage` does not ask whether the range was taken meanwhile | kept. The files that are left are in the plan, listed as `superseded`, and the seal refuses. Asking would also refuse who stages a set that another writer has just sealed, and who is to be given that set |
| N6: a case that did not test its guard | it asks now what was too much |
| N7: the lock of the sets had no case of its own | the second writer is now also tried while the first one reads the store and holds nothing else |
| R-m12: what many sets cost | stated in D-DATA06A-3. Fewer sets are the answer, and compaction is 182's |
| R-m13: thirteen guards | eleven have a case that fails without them, counting N6; one was no guard; one is a second net |

### 5. What ADR-340 says, and how it reads now

| | reads |
|---|---|
| Context, "thirteen smaller ones each" | fourteen in the review, thirteen in the audit |
| §1, canonical §10.1 | the words are in canonical **§0.5** |
| §2, "proves the whole set in the transaction that records the plan" | it proves what the **rows** show: keys, versions, references, closures, lineage and sizes. That the stored octets are the file, that the reader reads the same rows, and that the indexes lead to them is proved by the **seal** only |
| §6, "The seal asks for its time without keeping a lock" | so does the plan (§1) |
| §12, "The other eleven have cases" | ten had; eleven have now |

## Consequences

- A plan or a seal still has to end before the lease does. Nobody is kept from renewing it, and nothing here does.
- `plan_attempt` is two functions: `next_attempt` decides and makes, `record_attempt` records.

## Revisit trigger

The first job kind that writes sets, with its heartbeat; compaction (182).
