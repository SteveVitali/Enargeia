# ADR-335: A set is proved whole against everything before it, and sealed in one transaction

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §10.2; 08 §4, §5 step 3, D201 `x-semantic-rules` 14; D201 DDL; ADR-164, ADR-165; dispatch questions 3, 9

## Context

08 §4: "Duplicate logical `(id,version)` across the accepted union, dangling references and duplicate incompatible heads fail full external-sort validation before commit."

## Decision

### 1. What is proved

Over the sets before and the staged one together:

| | |
|---|---|
| the staged octets are the file | octet by octet against the file made again from rows that are read again |
| the reader reads the same records | every row, in order |
| each ID with its version is there once | over all key indexes of the scope |
| references | a parent in this scope was accepted no later than its child; one in another scope by the cut on which the child's commit stands |
| closures | of an assertion that is there, with the commit that it began with, closed once and later |
| lineage | every assertion rests on something; no circle |
| indexes | each entry is followed into the stored file, and there are as many as records |

Parents of other kinds (observations, mappings, manifests) are registered by others. TX-A checked them when it accepted, and they are not checked again.

Above a bound (ADR-334 §5; 1,000 sets and 200,000 keys before) it is refused. So a scope with more than 200,000 records needs the external sort of the design, which is not built (D-DATA06A-3).

### 2. Who, and what `validation_receipt_id` names

The sealing code, in the same transaction. Its record is the artifact `SegmentValidation`, whose ID is the set's: the checks, the counts, the job with its fence, the epoch, the use, the plan and every file. `validation_receipt_id` is that ID. `validator_digest` is the digest of the exact version of the code that the installer names, `index_manifest_digest` that of the `SegmentManifest`, which names the validation. It proves what this code found, and is no review by anybody else.

### 3. The seal

After the proof, and under locks, it asks again: control and barrier of the scope, the policy epoch, the job with its fence and cancellation (`require_effect_authority`), and the current use to `store` under the cohort's policy. Then six rows each of `object_representation`, `object_copy`, `canonical_segment` and `segment_member`, and both records, in one transaction. There is no state in which some of them are there.

The store is read inside this transaction, which holds only the lock of the scope's sets until then. Nothing that an accepting writer needs is locked while octets travel.

### 4. Sets of a scope

They follow each other from the first commit with no gap and no overlap, and each manifest names the one before. So "in no set" is never confused with "not there". Whoever reads them compares members, manifest, validation, objects and copies with one another; where one says something else the scope's sets are unavailable (`segment_records_differ`). Nothing is found by listing a store.

### 5. One order of locks

1. the scope's sets, by an advisory lock;
2. the control row of the scope, to share;
3. what the execution kernel locks: cancellation, lease, job, ledger.

The clock is read after each wait. All of it, and every read, is refused outside READ COMMITTED: with one snapshot for the transaction a newer barrier would not be seen.

## Consequences

- A seal reads the key indexes of all sets before it. The time grows with the scope.
- A damaged key index of an earlier set stops every later set of the scope. It fails closed, and nothing is repaired here (181, 182).
- Damage to another file of an earlier set is found when that file is read: a seal reads only the key indexes of the sets before.

## Revisit trigger

A scope comes near 200,000 records; compaction lands (182).
