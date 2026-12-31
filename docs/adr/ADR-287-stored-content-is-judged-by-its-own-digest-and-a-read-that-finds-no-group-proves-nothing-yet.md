# ADR-287: Stored content is judged by its own digest, and a read that finds no group proves nothing yet

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** DATA02D (155), repair round 2, branch `data02d-fix2` from fb6ff69f
- **Amends:** ADR-286 §§3, 4, 7 and 9, and the name of a file it cites. Where they differ, this one is right.
- **Requirement ids:** none of its own (contributor to REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010)
- **Spec:** the re-review of repair round 1 (5 minor, 7 nit) of fb6ff69f

## Context

The re-review found no major fault. It found stored content whose own digest was never compared, two raw errors where a refusal belongs,
guards without a test, and statements in ADR-286 that say too much.

## Decision

### 1. What a read compares (extends ADR-286 §4)

| what | refusal, all `unavailable` |
|---|---|
| the content manifest's stored body has the digest that the change names | `content_digest_differs` |
| the allocation names exactly the content's effects | `allocation_differs` (before: a raw `KeyError`) |
| the extent's `timezone_basis` and `native_literal` are empty, since the index holds no known bound | `accepted_index_differs` |

- The act reads its content the same way before it writes, so it refuses such content too.
- The digest is computed again only under the profile `logical-artifact/1`. A body registered under another profile is not judged, neither
  the content's nor a retention artifact's (D-DATA02D-9).
- **Not compared:** `lineage_ref`, which repeats the change and not the body, and `unknown_reason`, which may name what the registry lacked
  when the row was written. A changed text in either is not seen. ADR-286 §4 says that a row which says more than its body does not
  pass. That holds for the values, states and extents of an index row, not for these two columns.
- The allocation's own digest is not computed again.

### 2. The first step of `commit_change` (extends ADR-286 §7)

- A `first` that swallowed a database error leaves its transaction aborted. That is `transaction_left` too, no longer a raw driver error.
- With `first`, two more statements run per attempt, one before and one after it; without `first`, none. The one before takes the
  transaction's snapshot. A later `first` that must lock a table before the snapshot is taken cannot rely on being first.

### 3. After a lost answer (corrects ADR-286 §3)

"The group was accepted or it does not exist" is true only once the first COMMIT has ended. `read_accepted` takes no lock. A group that it finds
settles the question. `None` proves nothing while the server may still be at that COMMIT, so the caller asks again later.

### 4. Corrections of text

- ADR-286 calls the packet's file "08" `08_canonical_data_pipeline.md`. No such file exists. It is `docs/design/engine-phase2/08_data_platform.md`.
  The sentences quoted from it are there.
- ADR-286 §9 said that the proposal of every database test is decoded, assembled and judged offline. Two were not: the later change on
  the heads of the first, and the change at the real gate's epoch, which the gate judged but the assertion handler did not. Both now are.
- ADR-286 §9 said that reads have tests. None read back a value that the index holds. Now one does for each value column.

## Consequences

- A read costs one short statement more. A manifest body that was changed under its digest makes its group unreadable.
- Content or a retention policy with a fraction has no digest that can be computed here, so a group kept under such a policy cannot be read
  (D-DATA02D-7).

## Alternatives considered

- **Give `resolve` the digest profile.** Rejected for this round: it changes a landed type of `engine.canonical_commits` for one caller.
- **Lock the scopes in `read_accepted`.** Rejected: a reader would then wait for writers, and need the right to lock.

## Revisit trigger

A second digest profile for content; a landed owner that records the retention digest.
