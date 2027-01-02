# ADR-338: A record is read through the exact indexes, or nothing is told; the rows stay the one authority

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §10.2; 08 §4, §5 (failure table), §6; 09 §7.1; D201 `storage_mode`; D201-V15; ADR-293, ADR-294, ADR-318; dispatch questions 4, 6, 9

## Context

08 §4: "Bloom filters may reduce I/O but never establish absence; exact sorted lookup supplies the answer." 08 §4: "never read both and deduplicate heuristically".

## Decision

### 1. The key index

An entry has key, commit, semantic hash, file, row group and row. Kinds are `AssertionVersion`, `assertion_closure` and `entity_anchor`. A lookup is a binary search in rows that are checked to be in strict order, in every set that covers the cut. It then reads the record at the address and compares kind, key, commit and hash; for an assertion also both D201 digests. "Not there" is told only of a cut that the sets cover. Above it: `segment_coverage_incomplete`, which is "unavailable".

### 2. The reverse index

Ordered by parent first: kind, ID, version, then scope, role, selector and child. 08 §6 says "partitioned by parent control scope and exact parent key". **The scope comes after the key here on purpose.** A row has the child's own scope there when nobody stated the parent's (ADR-293 §1), so a search by scope first could say "nothing rests on it" when something does. A source record is filed under the one kind that the lineage owner stores it as, so either name finds both.

An entry leads to its edge in the lineage file, which is read and compared. `index_coverage` gives what a scope's index covers, in the lineage owner's own form, so that its proof and checksum judge it. The graph does not use it yet (D-RES04A-1).

### 3. Judged now, twice

Control and barrier are asked before a file is opened and again before anything is told, with the sets and the states of their objects. What moved in between is `segment_view_moved`.

The use of a record is **not** judged here. The reader hands out accepted content to code. Whoever tells it to somebody asks the gates of content inspection or of a release, as for rows.

### 4. Damaged and old octets: D201-V15, written out

The fixture says: "canonical bytecorrupt and oldbackup newerbarrier" → "unavailable/contained; no latestsubstitute or oldauthority resurrection".

| | my reading for this ticket |
|---|---|
| before | scope A with two sets; the assertion file of the first is changed by one bit; the octets as sealed are kept elsewhere; then a barrier (or the loss of control) at a later epoch; then the old octets are put back |
| expected | `segment_bytes_differ` while changed; `scope_barrier` or `control_unavailable` from the barrier on, also once the octets are whole again |
| forbidden | the rows, another set, a later version or another copy in place of the answer; any answer after the barrier; a write |

This is behaviour here (`test_lookup.py`, `test_reading_pg.py`). A restore of the database itself from before a barrier is not reached: nothing in the database can know that it is old, and the witness outside it is OPS04's and PROOF04's.

### 5. One authority

`body_authority(generation)` says whose bodies count: `relational_rows`, which is all that is built. `canonical_segments` is refused, `storage_mode_unsupported`, until 183 lands, and any other word too. There is no function that reads both.

What a segment gives is a `SegmentAssertion`, another type than the accepted row's, and says of itself that the rows are the authority. **That is a convention of types, not a barrier:** a caller who holds the accepted rows and a reader can still make one list of both. The test of the one import (nothing in production imports this package) is what shows today that nobody does.

## Consequences

- A lookup opens the key index of every set that covers the cut. Many small sets make it slow until they are compacted (182). No time is measured.
- Absence above the last sealed commit is always "unavailable", also where the rows would know.

## Revisit trigger

183 makes a scope segmented; RES02/DATA04 reads through an index.
