# ADR-334: A set is one range of commits of one scope, one tenant and one retention policy

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §10.1, §10.2; 08 §4, §4.5, §5 step 4; D201 DDL `segment_member`, `assertion_version`; ADR-162, ADR-194, ADR-285; dispatch questions 5, 10

## Context

08 §4: "Pilot body storage has a segment export that is only a verified alternate representation until a registered migration changes the scope's storage mode." TX-A is the one writer of a commit.

## Decision

### 1. What it is made of

Commits `after+1` to `upto` of one control scope, read from the accepted rows by their landed reader (`read_accepted`), each group whole. A row that contradicts its body, its change or its lineage is refused and never copied. Entities and closures come from their tables and must belong to a commit that a group made.

### 2. Membership without a second TX-A

`segment_member` is not a table of the transaction kernel. The seal inserts its rows, `add`, **at the last commit of the range, which was accepted before**. Nothing of a commit, head, group, effect or outbox is written or changed. The only change in `engine.canonical_commits` is three entries in its table of reserved artifact kinds: `SegmentSetPlan`, `SegmentValidation`, `SegmentManifest`, owned by this package under a producer seal like those of the other owners.

What 08 §5 step 4 describes, members that TX-A appends with the commit itself, belongs to segmented mode, where the segment is the body. That is the migration's (183). When it lands, TX-A has to write them, and not this seal.

### 3. Who may be in one file

| | |
|---|---|
| another tenant's commit in the range | refused, `segment_range_of_another_tenant` |
| two retention policies, or versions of one | refused, `segment_retention_mixed`. `cohorts` says how to cut |
| a commit that no group made (the first one of an installation) | goes with its neighbours; a range of only such commits has no policy and is refused |

08 §4: do not "mix incompatible retention scopes to reduce file count". The policy is the one that each change stated for its scope. The ID is in `retention_ref` of the object and the copy, the version in the manifest, since the columns have one ID each.

### 4. What a file tells besides its records

| | |
|---|---|
| names of segments, objects, copies and locations | random, 128 bits; nothing of tenant, scope, key or hash |
| statistics, page index, Bloom filter, dictionary, the writer's schema | not written |
| number of rows, length of each column, version of the library | in the footer of every Parquet file |
| keys and hashes | in the indexes, because they are what an index is |

"File stats/keys/hashes can reveal data and retain the same current-use constraints" (08 §4). So the whole set, indexes included, is under the policy of its records, and only the code that holds the store can read any of it. No route serves a file, name, hash or count.

### 5. Bounds

10,000 commits, 1,000 groups, 5,000 assertions, 64 MiB of bodies, 200,000 edges, and 64 MiB for each file. The commits, groups, assertions and bodies are counted before a body is read; the edges while they are read; a file when it is made, before it is stored. More is `segment_exceeds_bound`; nothing is sampled or cut.

### 6. Partitioning

08 §4 partitions "primarily by control/retention cohort and module, then acceptance month and stable key buckets". Here it is scope and cohort. Module, month and buckets are not used: no volume asks for them yet (D-DATA06A-2).

## Consequences

- A scope in which two tenants have commits cannot be stored in segments beyond the first commit of the second one.
- A policy that changes often gives many small sets, until they are compacted (182).

## Revisit trigger

Segmented mode is built (183); a scope is shared by tenants; volumes are measured.
