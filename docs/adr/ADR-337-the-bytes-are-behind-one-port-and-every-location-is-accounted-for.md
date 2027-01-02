# ADR-337: The bytes are behind one port, and every location is accounted for before it is used

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §10.1; 08 §4, §5 (Stage; orphan rows of the failure table); D201 DDL `object_representation`, `object_copy`; dispatch question 7

## Context

No object store has landed, and none may be bought or contacted.

## Decision

### 1. The port

`SegmentStore`: `put` keeps octets where nothing is yet, or says that the place is taken; `get` gives at most so many octets. Nothing else: no list, no delete, no overwrite, no address to hand out. An exception, or an answer of another type, means that nobody knows, and is `segment_store_unavailable`. A `get` asks for one octet more than expected, so a longer file is noticed without reading all of it.

There is no store in production code. The tests have one in memory, which loses, damages, truncates, replaces and stops. Whether a real one keeps what it acknowledged, and refuses to overwrite, is to be proved for that one (D-DATA06A-4).

### 2. What is stored before the database knows it

| | the database knows |
|---|---|
| before any file | each location, in the committed plan |
| after a file | nothing more, until the seal reads the octets again |
| | the files are written under the use and control that held when the plan was recorded. If those end before the seal, the seal is refused and the files stay where they are, as an open attempt |
| after the seal | object and copy, `verified`, at the time of that reading |

`object_copy.state` has `staged`, and it is not used: a staged file is in its plan, and no row says more than is known.

### 3. Orphans

`staged` lists every location that an attempt named, as `sealed`, `open` or `superseded`. Nothing is found by listing the store, and **nothing is deleted here**. The owner of dispositions (181) gets the list. If the octets are there is only known by asking.

### 4. Copies

The seal registers the one copy that it verified. Further copies, restricting, deleting and replacing them are 181's. A reader needs object and copy both `verified` and the store that the copy names; it never looks for another copy.

## Consequences

- Orphans stay until 181 lands.
- A row of a copy is a claim about the moment of sealing.

## Revisit trigger

A store is chosen; DATA06B (181) lands.
