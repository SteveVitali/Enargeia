# ADR-340: The uses cover the records, and nothing is stored that cannot be sealed

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A (repair round 1)
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §10.1, §10.2; 08 §4, §5 steps 1 and 3, §6; ADR-165 §6; corrects ADR-334 to ADR-339 by section (§11 below)

## Context

An independent review and an audit of the first run, both by reading, found one major defect and thirteen smaller ones each. Each was confirmed in the code first. None was wrong.

## Decision

### 1. The uses name everything that the records are of

Canonical §10.1: storage requires the actual F1 act, "each against its own current exact tuple". The first run asked only whether the use stands. A permit for one source, under the same retention policy, stored the records of another.

- `Authority.uses` is one use or more. Each is judged, and together they name **every resource and field policy** of the records in the range. Otherwise `use_not_covering`, forbidden. It is asked when the plan is made, before each file, and at the seal. A set that is sealed already is given back only to such a caller too.
- An assertion names its own parts (`current_policy_binding`). **An entity or a closure names none. It is covered by what the change of its commit was permitted to store in the scope**, as far as that change says it. One whose commit no group made has nothing that covers it and is refused.
- The rule is the one of the release owner. It moved down to `engine.canonical_commits` (`parts_of`, `require_parts_covered`), which both may import. What the release owner answers is the same.
- The order is that of ADR-165 §6: the denial, then the coverage, and the epoch last.

**Consequence:** if a record of a commit may no longer be stored, its range cannot be sealed, and neither can any later one of the scope. That fails closed. What is then done is a disposition (D-DATA06A-10).

### 2. What is refused, is refused before a byte is stored

`plan` makes the six files and proves the whole set in the transaction that records the plan. A file that the reader would not open, by its octets or once it is decoded, one key too many and one set too many are refused there, and the plan is not recorded. Too large is `segment_exceeds_bound`, never "damaged".

`groups`, `assertions`, `octets` and `edges` say how many commits go **together**. A range with one change is not asked for them: it has been accepted as it is, and the limits of reading it are those of the validator that accepted it (`SegmentSets.limits`). The octets count all that is read: bodies, changes, content, allocation and lineage manifests, and their partitions.

What can still not be sealed: a commit of which one file is above 256 MiB stored or 512 MiB decoded, more than 512 scopes that it stands on, and a scope above 1,000 sets or 200,000 keys (D-DATA06A-3).

### 3. Only other octets are a fault

A plan is replaced when what it stands on changed (epoch, base, store, producer, layout, library) or when other octets were at its locations. Each new plan says which one it replaces and why. Only the second cause counts, to 8. All plans together are bounded by 64, so that two installations that take turns come to an end. The version of PyArrow is part of what a plan stands on: another build writes other octets, and that is no fault of the store.

### 4. A plan can be set aside

`set_aside` replaces the last plan of a set that was never sealed, whatever it says, reads the records again and begins both counts anew. The new plan keeps the reference of the decision as it was given. **Who may decide is not known here**, and the reference is not looked up: that is the owner's of the first job kind (D-DATA06A-7). It is the way out of `segment_content_differs` and of both counts.

### 5. What is listed as `open`

Only the last plan of a set whose range begins where the last set ends, at the stored policy epoch. Every other one without a set is `superseded`. So a range that was taken otherwise, and an epoch that is over, leave orphans and not open work.

### 6. Before each file, and for how long

`stage` needs a connection with no transaction open, so the plan is committed. Right before each file a short transaction asks whether the plan is the last one recorded and the caller may store now: control, job with fence and cancellation, uses, epoch.

**The window that is left** is one `put`. What changes while a file travels is noticed before the next one, or at the seal. The file stays at its location, which the plan names. A `put` that arrives after its plan was replaced leaves an orphan that the list shows.

Each call of the store is given the time that the lease, or the deadline of the job, had left. An answer that comes later is none. Nobody here can end a call that does not come back: a store has to keep to the time itself (D-DATA06A-4). The seal asks for its time without keeping a lock, reads the octets, and asks again under its locks. A version that a store names is text that the column can hold, and a read by version is answered by that version.

### 7. What others learn

- Another tenant gets the same answers before a set is sealed and after, from `plan`, the reader, `cohorts` and `staged`. A commit of somebody else is told like one that is missing.
- One object that the database says is not to be read closes its whole set, and every cut that the set covers. A key that is there and one that is not are answered alike.
- **Not so** if the store lost a file and the database does not know: an index that is whole still says "not there", which is true, and a record of that file is refused.

### 8. The sets before, from the rows

The keys before a set come from the accepted rows, which are the authority, and each earlier set is compared with the digest of what its key index was sealed to say. So an index that was erased, lost or damaged stops reading and stops no later seal. Each seal reads the keys of the scope again, without bodies.

A set is compared with the schema that its own validation recorded. A later version of the D201 document leaves it readable. A change of the layouts does not: `segment_format_unsupported`, until somebody writes a reader for the old one.

### 9. What a validation says, and what a set left out

08 §4: "Segment validator receipts bind schema/codec/compiler, base vector, all segment/index digests, counts, complete key/reference/closure/lineage result and current guard inputs".

- `knowledge_vector`: what the last commit of a group in the range stands on. No commit before it stands on more.
- each check with its result and the number of things it went over.
- **heads**: no assertion ID has two versions that no closure ends, over the sets before and this one. `canonical_head` is one for each object by its primary key and is in no file.
- `left_out`: how many records of other kinds the range accepted, by kind, in the validation, the manifest and on `SegmentSet`. Native observations and batches have no commit, so they cannot be counted this way.

### 10. Against the design, or beside it

| | |
|---|---|
| canonical §10.2: partition "by current-control/retention cohort and module, then acceptance month/key buckets where needed" | **The module is settled, and is not built.** Only month and buckets are "where needed". Reason: one set is one range of one scope, and files for each module would need a plan, an index and a proof over more than six files before any volume asks for it. A deviation for the operator to allow; owner 183, provisional (D-DATA06A-2) |
| 08 §6: reverse segments with "cohort containment metadata" | A file is of one cohort. Its policy is in the manifest and on the object and the copy; an index names no cohort of its parents, which may be of another |
| canonical §10.4: "Each profile/version has one exact subject" | `semantic_digest` uses `selected-bytes/1`, whose subject is bytes of a result part. Kept, and a question for the operator: D-DATA06A-2 (8) |
| 08 §5 step 1: "reserve original root capacity", "record attempted length/counters" | The numbers are given back (`Traffic`: calls and octets, also of calls that failed and after a refusal). Reserving and charging belong to the owner of the first job kind (D-DATA06A-7) |
| `canonical_segment.schema_uri` | names D201 for all six kinds: D201 has the shapes of the records. The columns are this package's, by `LAYOUT_DIGEST` in the manifest; no schema of them is registered |
| 08 §5: damaged octets, "record incident" | nothing is recorded: a reader writes nothing. Told to 181 (D-DATA06A-5) |

### 11. What the earlier records say, and how it reads now

| | reads |
|---|---|
| ADR-334 §1 "A row that contradicts its body, its change or its lineage is refused" | true of assertions. **Entities and closures are taken as they stand**, if a group made their commit. No landed reader compares them with a change, and no production code writes them (D-DATA06A-9) |
| ADR-334 §3, `segment_range_of_another_tenant` | `segment_commits_missing` |
| ADR-334 §5 | §2 above. "64 MiB of bodies" counted only some of what is read |
| ADR-334 §6 "no volume asks for them yet" | §10: the module is no open question |
| ADR-335 §1, "over all key indexes of the scope"; consequences 1 to 3 | §8: over the rows |
| ADR-335 §3, the use | §1. "Nothing that an accepting writer needs is locked while octets travel" holds, for the early question is rolled back |
| ADR-335, "duplicate incompatible heads" quoted and not answered | §9 |
| ADR-336 §2, the last rows and "a new attempt is made" for another PyArrow | §§3 and 4 |
| ADR-336 §4, "old eligible" | had no test; `test_the_set_before_is_read_while_the_next_one_stops_after_one_file` |
| ADR-337 §1 | both calls take a time limit, and an answered version is checked |
| ADR-337 §2, files written "under the use and control that held when the plan was recorded" | §6 |
| ADR-337 §3 | §5 |
| ADR-338, a lookup's cost | each question reads the records of all sets of the scope twice, with their digests; the copies come in one statement |
| ADR-339, hostile sizes "256 MiB" | 512 MiB decoded, 256 MiB stored |
| ADR-339, "Each guard has a mutant" | each guard that was named then; thirteen had no test. §12 |

### 12. Guards without a test of their own

Two of the thirteen: **the base of the plan** (`segment_base_changed`) cannot differ when the range begins where the last set ends, for that end has one set; it is a second net. **The policy of each envelope** is gone: the envelope takes it from the same statement by the same function, so the comparison could not fail. The other eleven have cases. Beside them, the reader's own guard for **a row group that the file does not have** is gone: PyArrow refuses each of them by itself (asked of 27.0.0), which is told as damage and has a case. `index: a record of another kind`, of the first list, cannot be seen either: the entry of another kind never equals the record's.

The two statements for a parent in another scope have a case that asks them directly. No accepted assertion of the fixture rests on one.

## Consequences

- `SegmentStore.put` and `get`, `SegmentSets.stage`, `Authority` and `read_accepted`'s limits have changed shape. Nothing in production uses them.
- A plan costs what a seal costs without the store: the set is proved twice.

## Revisit trigger

181 disposes of a record in an unsealed range; 183 partitions; a store is chosen; the operator answers D-DATA06A-2.
