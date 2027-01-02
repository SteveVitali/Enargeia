# ADR-308: Accepted content is told whole or not at all, and only as the exact body that was accepted

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA02E
- **Requirement ids:** none of its own; consumes REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010
- **Spec:** canonical v0.9.1 §8, §11.1, §11.3, §16.2; `docs/design/engine-phase2/10_admin_api.md` (correction inspector); D202 `ContentManifest`, `PartitionContent`, `SupportAttachment`; ADR-191, ADR-200, ADR-280, ADR-302

## Context

`inspect_content` (DATA02C) says whether the content of a commit is still what was accepted. It does not ask who may be told, and nobody served it. One manifest or partition holds many assertions, and each was accepted under a
use of its own that can end alone. The bodies are closed: no member says that something was left out. Their counts, first and last keys, byte counts, digests and order speak of every record in them.

## Decision

`engine.content_inspection` is the one reader of accepted content. It reads, and writes nothing.

### 1. Who may be told

The unit is the **change**: everything one commit group accepted. All of it may be told now, or nothing is. These are asked, each about every record of the change:

| asked | of | by |
|---|---|---|
| the `derive` uses that the change itself was accepted under | each scope the group wrote | `UsesNow.all_stand` |
| each assertion's own use | its scope | the same, once for all assertions with an equal use |
| the use of the assertion that an attachment supports | that assertion's scope | the same |
| whether an open repair holds it (`ReleaseHolds`) | every assertion, every attachment, every supported assertion | the same |

- One that may not be told makes the answer `absent`, as for content that never was, that is only staged, or that is another tenant's.
- Where nobody can say, the answer is `content_unknown`. "May not" wins over "nobody can say".
- It is judged twice: in the snapshot by the stored rows, before any body is read, and once more by `released`, with each scope's current witness.
- **A refusal about a stored body is released in the same way.** "Its body is gone" says that there was one, so it is told only to who may be told the content. Rows that say who may be told and disagree with each
  other are `content_unknown`, with no reason.
- A change that states no use in a scope it wrote is `content_unknown`.
- Membership plans, relation plans, closures and publication obligations have no landed owner who says who may be told of them. A change that holds one is refused (`content_use_unstated`).

Telling only the records that may be told was rejected: see the alternatives.

### 2. What is told

- A body is told only if its digest, made again by the codec from what is stored, is the one its reference names, and the body names itself so. The change is never told from the latest content or from a part.
- A body with a fraction reads back as binary numbers, which have no exact digest: `content_not_exact`. The cause is D-DATA02D-7, so none can be accepted today.
- The records that a body names are compared with the rows that were judged: equal counts for each category, every effect and attachment in a body, and the first and last key of every partition entry. One that nobody was asked
  about is `accepted_rows_differ`.
- One partition is compared with its manifest's entry by the content owner's own code (`verify_partition`), without reading the others.
- A partition whose body is no longer stored is counted as missing and the rest is told. Each partition that is there is still compared, and one that differs refuses the answer. The order and ranges between partitions are
  not compared then, and the answer says so.

### 3. What each member would say of a record that may not be told

In every case below the whole answer is refused, so nothing is said. The table is the reason.

| member | what it says of every record of the change |
|---|---|
| manifest: the six lists, or `partitions` with their references | the record itself, or that there is a partition for it |
| `total_counts`, `counts` | how many there are |
| `first_effect_key`, `last_effect_key` | the identity of two records of each partition |
| `byte_count`, `total_bytes`, `byte_offset`, the number of pages | its size |
| `digest`, `projection_sha256`, ETag | whether a guess of its body is right |
| `dependency_manifest_ref`, `impact_manifest_ref`, `policy` references | what it rests on |
| `missing_partition_count`, `available_partition_refs` | that a part of it is gone |
| `accepted_commit`, `base_snapshot`, `validation_receipt_refs` | that something was accepted, and when |

### 4. What a reader can still learn

- **Two answers side by side.** The commit receipt route (`engine/workbench/commits`) and the lineage of another record may name the group of a change whose content is `absent` here. A reader who asks both learns that the
  group accepted something that may not be told. The receipt route does not ask each record's use, nor an open repair (D-RES04B-1). This ticket does not close that; RES04E (165) does. The operator is asked about the rest (D-DATA02E-2).
- **Time.** A change that may not be told takes longer to refuse than one that never was: its rows are read. The answer itself is the same byte for byte.

### 5. Bounds and cost

| bound | value | beyond it |
|---|---|---|
| records of one change | 100,000 | `content_unknown` |
| different uses of one change | 1,000 | `content_unknown` |
| partitions, bytes, one partition | those of the validator (1,024; 64 MiB; 1 MiB) | `content_deferred_oversize` |

Every answer costs: the group, its manifest's name, its uses, its assertions (names and uses only, never their bodies) and its attachments. Then a partition or a page of an artifact reads the manifest and that one body. An
answer about the commit reads every partition, and so does each of its pages. An open repair is asked about each record once in each of the two passes.

## Consequences

- One ended use of a change of 100,000 assertions takes all three answers away for all of them. Each assertion can still be read on its own, under its own use.
- `engine.canonical_content` exports `verify_partition` and `kept_partitions`; `assemble` uses the same checks. `UsesNow` has `all_stand`, and `stands` is the same for one record.
- D-DATA02C-3 closes with ADR-309.

- **Nothing acts on content that is found gone or changed.** Canonical §11.1 asks for containment as well. A read has no authority for that; D-DATA02E-4 names the owner.

## Alternatives considered

- **Tell the records that may be told and leave out the rest.** E201 allows a `currently_authorized_projection` of an artifact's bytes. Rejected: two of the three answers are closed D202 bodies that cannot say so, a changed body
  cannot carry the stored digest, and the counts, keys and sizes would still speak of the rest (§3).
- **Judge only the records of the partition that is asked for.** Rejected: its manifest entry is compared, and its siblings' existence follows from its ordinal and from the links. One change would be told in parts that
  together say what is withheld.
- **Serve the content by the change's use alone.** Rejected: an assertion whose own use has ended is told nowhere else (ADR-280).

## Revisit trigger

The operator's answer to D-DATA02E-2; an owner for one of the four other categories; a contract member that says that something was left out.
