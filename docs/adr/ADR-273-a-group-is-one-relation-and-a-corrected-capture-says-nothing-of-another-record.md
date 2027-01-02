# ADR-273: A group is one relation, and a corrected capture says nothing of another record

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** RES01B (152), repair round 3, branch `res01b-fix2` from 86f50cbf
- **Requirement ids:** REQ-P2-RES-0001, REQ-P2-RES-0002 (engineered and fixture layers)
- **Spec:** 09 §4.5 steps 3, 6, 8; canonical §8, §12.2; C202 semantic constraints 2, 23

## Context

The second re-review found five minor faults and four nits in ADR-272 and its code. ADR-272 is pushed, so this ADR holds
the changes. Where they differ, this one is right.

## Decision

### 1. A group is settled as soon as any of its pairs is stated

ADR-272 §2 says a pair another contract stated settles its group. The code saw this only when it reached that pair. If the
first contract could state only the second pair of a group, a second contract with the same grain stated the first pair
too: two relations where the grain says one. A group now starts settled when any of its pairs is already stated.

### 2. What a corrected capture still does in the whole frame

ADR-272 §8 said that it stops no other capture. One without a key still did, through the null rule. Each rule over the
whole frame was looked at:

| Rule | A corrected capture | Why |
|---|---|---|
| missing key | left out and named in `join_witness_superseded`, when its record has a current capture. **Changed** | null joins nothing, so it is no trace of any match |
| missing key, no current capture of the record | stays; the contract's null rule holds | nobody says which key the record has |
| cardinality and several matches | still counts by the key it states, also beside a current capture | a correction replaces a whole observation, often for another cell, so that key may still hold. A second match is not ruled out, and unknown cardinality blocks a join (C202 constraint 2) |
| different keys of one record | still named in `join_key_stated_differently` | a trace only; it stops nothing |
| group limits | counted | a limit bounds the work before anything is judged; the run is refused, never answered wrongly |
| whole frame (`gap`) | a withheld one leaves the frame incomplete, like any other | nothing about it is known to this run |
| no counterpart | named in `join_unmatched`; stops nothing | see below |

A corrected record whose old key matches nothing stops no pair, although its correction may state a matching key. The join
answers for the declared frame, and that frame shows no second match. The run does not say what lies outside it.

### 3. A pair has its own reason, and only the corrected record is called superseded

A pair without a current capture on both sides is refused `pair_witness_superseded`. Before, the current permit abstained
as `observation_superseded` when the licence was the corrected one. The corrected observation itself abstains as
`observation_superseded` on every key cell the join reads, at either end, whether or not an edge reads its stream. Nothing
is said of the correction (ADR-272 §7).

### 4. An ID outside the named batches is refused before any correction is looked up

A request with an ID that no named batch holds was refused `observation_superseded` if that ID corrected a requested
observation, and `observation_not_in_batch` if not. A caller could test a guess that way. Now every requested ID must be in
a named batch first. The other refusals of the admission were read for the same fault; none has it:

- `observation_superseded` with a pointer: both ends are requested and both are in batches the request names. It holds also
  when the use does not cover the correction, as before (an existing test pins this).
- `observation_in_two_batches`, `native_batch_differs`, `resource_epoch_differs`, `native_stream_differs`: they may concern a
  member nobody requested, but the pointer names only the batch, which the request named.
- `join_frame_incomplete`: says that a named batch has other members or that something is withheld, not which. A result
  must state that limitation (canonical §8).
- Batch, handle, job and recorded run are read for the request's own tenant; another tenant's is absent.

### 5. An edge's condition over both records stays unknown

An edge is judged on the frame of one record. A selector of the other record is unknown there, so the edge does not stand
and the pair is refused `abstained:edge_condition_unknown`, although the condition may be true of the pair. The landed
owners compile such an edge, so its relation can never be stated. ADR-272 §1 did not say this.

The behaviour stays: an unknown is never a yes (C202 constraint 23). Whether such a condition should be judged on the
pair's frame, or refused when the mapping is proposed, is not this kernel's to decide: D-RES01B-12. The approved contract's
own conditions are judged on the pair's frame and are the place for a condition over both records today.

### 6. An unreadable clock is not the same fault as a corrected capture

A current capture with an unknown time still stops its pair, beside a good capture of the same record. This is so whether
the bound is missing or unreadable, and it is not changed:

- The source closed a corrected capture (canonical §12.2). It stands by a current one whose time is unknown, so that
  capture is evidence about the pair and stays visible (09 §4.5 step 3).
- C202 constraint 2: "Cardinality/time unknown … blocks canonical join".

So ADR-272 §9's "makes only that clock unknown" means that the run and the values go on. A pair with that witness does not.

### 7. Corrections to ADR-272's text

- §1, last row of the table: it is about each record by itself. "No edge that reads this record's alias targets the
  relation": then the approved contract alone carries it at that end, whatever edges the other end has.
- §8: see §2 above for the missing key and for the unmatched record.

### 8. Changed assertions

| Test | Was | Now |
|---|---|---|
| `test_stated_pairs.py`, a pair whose every capture was corrected | the key cell's only reason is `observation_superseded` | that reason on the corrected captures, and `pair_witness_superseded` for the pair. That no relation is stated and that all captures are named is kept |
| `test_emission_and_joins.py`, an excluded missing key; `test_join_traces.py`, every observation without a key; `test_stated_pairs.py`, a key whose parse failed | a licence without its key abstains on `/fields/record_id` | on `/fields/related_permit_id`: the old cell was wrong, because it is a cell of the permit (§9). That each such licence is named with this reason is kept |

The pinned result of execution-AB has no abstention or diagnostic of a join, so no expected value of the fixture changes.

### 9. A trace names cells of its own records

Each trace of a join named one cell: the left selector of the first key pair. So a licence without its key was said to lack
the permit's cell, and with a key of two parts a permit that lacked the second part was told of the first, which it states.
Now:

| Trace | Cells |
|---|---|
| abstention for a missing key (`join_missing_key`, or `join_abstained_missing_key` on a record that lacks one) | exactly the key cells of its own side that the record lacks |
| any other abstention of the join: the whole join, or a refused pair | every key cell of the record's own side |
| diagnostic `join_missing_key` | the cells its records lack, the left side's first |
| any other diagnostic of a join | every key cell of each side that has a record in it, the left side's first |

A cell that both sides name alike is listed once. A diagnostic has one list for all its records: it does not say which record
has which cell. A refused pair still abstains on its left record only, and when a missing key abstains the whole join, a
right-hand record is named in a diagnostic only. Both are as before.

## Consequences

- One pair more is stated where only a corrected capture lacked a key; one relation less where two contracts share a grain.
- Execution-AB's result is unchanged.

## For the operator

ADR-272's eight points stay open. Point 7 now includes the table in §2: a corrected key that matches still counts. New:

9. May an edge's condition read both records of a pair, and if so, who judges it (§5, D-RES01B-12)?

## Alternatives considered

- **Leave every corrected capture out when its record has a current one.** Rejected: its key may still hold, and a pair
  would then be stated although a second match is not ruled out.
- **Judge edge conditions on the pair's frame.** Rejected here: no owner says that an edge is about a pair.

## Revisit trigger

An operator answer to points 4, 7 or 9, or an owner that states what an edge's condition may read.
