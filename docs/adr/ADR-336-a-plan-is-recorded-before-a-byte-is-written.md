# ADR-336: A plan is recorded before a byte is written, and the same work goes on with it

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** 08 §5 (Stage, Register, and the failure table); D201-V07; dispatch question 8

## Context

D201-V07 stops a writer after one of six files. The same work has to find exactly what it began.

## Decision

### 1. The plan

`SegmentSetPlan`, committed before the first write: range, base, policy, epoch, store, producer, what each content file will mean, and the random names of the six files, minted once. The ID of a set is a digest of tenant, scope, range and format: the same work has the same ID, whoever does it.

### 2. Going on

| found | done |
|---|---|
| no plan | a first attempt |
| a plan for the same epoch, base, store, layouts and code | the same attempt, the same names |
| a file is there, and is exactly what would be written | used |
| something else is there, or a file changed after it was written | left there; a new attempt with new names |
| a plan for another epoch, base, store or version of the code | left; a new attempt |
| a plan for the same range that expected other records | refused, `segment_content_differs`: accepted history does not change, so one of two readings was wrong |
| the set is sealed | returned, whoever sealed it; nothing is written |
| 8 attempts | refused; somebody has to look at the store |

Another version of PyArrow may write other octets for the same rows. Then the staged file is "something else" and a new attempt is made. A sealed file is compared with its recorded digest only, so it stays readable.

### 3. Nothing staged can be read

A reader starts from members. A plan is none. Until the seal the scope has the sets that it had before.

### 4. D201-V07, written out

The fixture says: "interrupt generation afterone ofsixIceberg table commits" → "no mixed release; same generation reconciles exact snapshot IDs; old eligible or unavailable".

| | my reading for this ticket |
|---|---|
| before | scope A with commits 1 and 2 accepted, no set; a store that keeps one file and then stops answering, once having kept the second one and once not |
| expected | the plan is recorded and nothing else; a reader is told `segment_coverage_incomplete`; another process finishes the same attempt with the same six names |
| forbidden | a row of a segment, object, copy or member; a second file for one name; new names; an answer "not there" |

This is behaviour here (`test_staging.py`, `test_sealing_pg.py`). The parts about Iceberg tables, snapshot IDs and a release are not reached: they are 183's, DATA07's and DATA08's.

## Consequences

- A store collects files of given-up attempts. They are listed (ADR-337) and not deleted.
- After a change of the epoch or code, all six files are written again.

## Revisit trigger

Iceberg tables are written (183).
