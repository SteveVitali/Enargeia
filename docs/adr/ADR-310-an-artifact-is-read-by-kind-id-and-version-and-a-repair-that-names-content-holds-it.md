# ADR-310: An artifact is read by kind, ID and version, and a repair that names content holds it

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA02E (repair round 1)
- **Requirement ids:** none of its own; consumes REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010
- **Spec:** E201 `e201_artifact_content` (`x-current-projection`), `ContentInspection`; `docs/design/engine-phase2/10_admin_api.md` ("10") lines 43, 45, 53, 147; canonical v0.9.1 §8, §13; corrects ADR-308 and ADR-309 by section; ADR-302

## Context

A review and an audit of ADR-308 and ADR-309 found claims that the packet or the code contradicts. Both records are pushed and stay as they are. Each section here names what it corrects.

## Decision

### 1. The bytes of an artifact (corrects ADR-309, Context, §1, §2, §5 row 1, and its first alternative)

ADR-309 says that E201 does not say what `{id}` of an artifact is. It does: "Resolve authenticated exact registered native kind/id/version, no filesystem or arbitrary URI", beside the parameters `id`, `kind` (required) and `version`.

- `{id}` is the artifact's own ID. `kind` and `version` are the parameters. A cursor is bound to all three.
- **Without `version`: 422 `invalid_semantics`, field `/query/version`, `artifact_version_required`.** 10 line 43: "Schema/duplicate JSON key/malformed request errors are 400; … 422 invalid semantic contract". E201 does not require `version`, so a request
  without it has the declared shape and is not malformed. What it does not do is name an exact artifact. The store is not asked, and it never means the latest.
- A partition's route has only `{id}`. There the name of ADR-309 §1 stays, as a recorded reading (D-DATA02E-1). A text that is no such name is 400 by its spelling, before the store is asked: it is no claim that something is absent.
- **What this costs:** the route table gives `{id}` only the characters `A–Z a–z 0–9 _ -` (`engine/security/browser.py`). An artifact whose stored ID has another one, as `receipt:g` has, has no route to its bytes. It has no link, and the answer says so. Widening
  the table changes every route and is its owner's decision (D-DATA02E-1).

### 2. A repair that names the content holds it (adds to ADR-308 §1)

ADR-308 asked `ReleaseHolds` about records only. A repair opened on the manifest itself held nothing. `HeldNow` has a second question, `names(node, scope_id)`: does an open repair hold everything, hold the whole scope, or have the node among its roots or its
held nodes? It is asked, in both passes, of every artifact that the group accepted (attachments apart, which are asked `blocks`) and of its receipt in each member's scope. One that is named hides the whole change, whichever route is asked.

- **Why not `blocks`.** It holds whatever the causal graph did not read, and the graph reads no manifest and no partition. So each open repair anywhere in the tenant would hide all content. That happened to a change without records, whose manifest was asked `blocks`. It is asked `names` now.
- **Why a scope.** A repair that holds a scope whole holds the records in it by `blocks`. A change without records there has only its manifest to be held by.
- **ADR-302 is not weakened.** `blocks` and all its callers answer as before, and every record in the content is still asked `blocks`. `names` is asked beside it. An owner that does not answer with a real bool has said nothing: `content_unknown`.
- **Left open:** content that a repair reaches, but that it neither names nor lists, while every record in it is clear. The graph would have to read content artifacts to know it (D-RES04B-1, RES04E).

### 3. Bounds, and a denied use first (corrects ADR-308 §5; adds to §4)

- **Uses are counted once.** Records are grouped by scope and use in the database, supported assertions too, and equal uses are judged once in a pass. 1,000 bounds the different uses, each in one scope; 100,000 the records, attachments included. ADR-308 §5 said so, and the code counted each attachment as a use.
- The artifacts of a change are bounded at 4,096. The validator admits 1,024 partitions.
- **A use that was read and does not stand wins** over a bound that was passed and over rows that disagree: 404, not 503.
- **What remains.** 503 beside 404 still says that a name is real, to the same tenant, where: a change is over a bound or its rows disagree, and no use that was read is denied; the kernel's own reading of the group fails, so no use is read; or an owner cannot answer. In all these nobody knows that the reader may not be told.

### 4. What is compared without a body (corrects ADR-308 §2)

- `verify_partition` and `kept_partitions` accepted manifests that `assemble` refuses. Both now refuse one that is not complete, has another `partition_count`, pins a partition twice, has ranges out of order, or has a `total_counts` that is not the sum of its entries. None of it needs a body.
- **Still not compared while a partition is missing:** what the missing one holds, and whether one of its keys is in another partition too. `the_whole_content_was_not_compared` says so.
- Each pinned partition must be among the artifacts that the group accepted, whether or not another is missing (`partition_of_another_commit`).
- The inspection's answer is compared with what was asked: the manifest, and for each pinned partition its scope and sequence. Another answer is `content_unknown`.

### 5. What the answers say beside the body (corrects ADR-309 §4, §5)

The ticket wants "full body metadata/evidence/current restrictions retained". E201 `ContentInspection` has few members for it.

| what | now |
|---|---|
| a publication of the commit that is still owed | omission `publication_owed`, the word of the commit's own inspection |
| effect receipts and history of the commit | links to `arch_c03_2` and `arch_c03_3`, which judge for themselves; the view opens the receipt |
| a group of several members: 10 line 147, "no single KnowledgeCut stands in for a group" | `accepted_commit` has one; omission `accepted_commit_names_one_of_several_members` |
| a record that no path can name, the manifest included | no link; one omission |
| the current restrictions: uses, their ends, their projections | **not served**: D-DATA02E-7 |
| schema, producer, retention and recording time of the stored row | **not served**: D-DATA02E-7 |
| the budget root of the commit | **not served**: D-DATA02E-7 |
| other obligations than publications | **not served**: no landed owner names them: D-DATA02E-7 |

- Of these notes only a missing partition and a manifest beyond the response make the content `partial`. The others take nothing from it.
- `content_use_unstated` is 503 `current_authority_unknown`, as ADR-309 §4 says, and its words say that nobody can say who may be told. It was answered as content that is not exact.

### 6. What the packet says of "withheld" (corrects ADR-309 §5 row 5, and "The packet does not settle them" in D-DATA02E-2)

The reading stays as built: withheld and absent are one answer. The packet has more on it than ADR-309 quoted.

| for | against |
|---|---|
| 10 line 43: "inaccessible versus absent object 404 with uniform safe projection" | 10 line 53: "Restricted evidence may show only a coarse reason" |
| 10 line 43: "Errors cannot expose forbidden names, counts, digests or candidate membership" | E201's state has `availability: restricted`, a word for exactly this |

For the 404 the first sentence nearly settles it. "May show" permits a reason and does not require one. For D-DATA02E-2 (3), 10 line 45: "A result can become unavailable after completion while the safe operation receipt remains visible under its independent retention basis".

### 7. The view (corrects ADR-309 §6)

The place of a page is one record's. Another identifier drops it, and "Show from the start" drops it after a page or a refusal. This is in the shared record panel. A U+FEFF at the start of a page is shown.

### 8. Time and the lock (adds to ADR-308 §5)

Measured on the developer host over records in memory, without a database or a real use owner, each assertion under its own use (`docs/build/reports/DATA02E-proof/read_times.py`, median of 3):

| partitions | assertions | MB | commit | last judgement | one partition | one page |
|---|---|---|---|---|---|---|
| 5 | 250 | 1.29 | 0.71 s | 0.030 s | 0.29 s | 0.31 s |
| 10 | 500 | 2.58 | 1.39 s | 0.060 s | 0.32 s | 0.35 s |
| 20 | 1,000 | 5.15 | 2.83 s | 0.119 s | 0.39 s | 0.41 s |

- The commit's time follows the bytes, about 0.55 s for each MB. **Extrapolated, not measured:** some 37 s at the validator's 64 MiB, and again for each of up to six pages of partitions.
- The last judgement asks up to 1,000 uses while the witness holds the scopes' rows `FOR SHARE`, so a policy change of those scopes waits for it. The bodies are read before that lock.
- A commit page costs two statements for each partition, and reads those before the first gap twice. The database opens every assertion's body to find its use.
- There is no time limit. One belongs to the owner that connects a store (D-DATA02E-6).

Smaller corrections: "the same byte for byte" (ADR-308 §4, ADR-309 §4) is without `request_id`, `instance` and `occurred_at`. E201 declares an `ETag` header that no workbench view sets; the state has the tag.

## Consequences

- `HeldNow` has a second member. Each owner of it answers both: `Held` and the test fixture do.
- `CHANGE_USES`, the path to a change's uses, has one owner (`engine.normalization`), for reconciliation and for this reader.
- `named_by` answers `None` for a text that names nothing and no longer raises, so the lineage routes answer 404 again where `path_name` would be too long.

## Alternatives considered

- **Keep the packed name for bytes, as a deviation.** Rejected: a client that follows E201 was told that content is absent which it may read.
- **400 for a missing version.** Rejected: the request has the shape that E201 declares. 400 is for one that has not.
- **Ask `blocks` of the manifest.** Rejected in §2.
- **Judge each page alone to hold the lock for less.** Rejected: one change would be told in parts (ADR-308 §3).

## Revisit trigger

REC.2's answer to D-DATA02E-1; RES04E's graph reading content artifacts (§2); the operator's answer to D-DATA02E-2.
