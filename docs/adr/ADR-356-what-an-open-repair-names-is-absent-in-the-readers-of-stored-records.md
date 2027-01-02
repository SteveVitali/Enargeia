# ADR-356: What an open repair names is absent in the readers of stored records, and which ways stay open

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0021, REQ-P2-ADMIN-0014
- **Spec:** canonical §13, §11.1; 09 §7.3; ADR-302, ADR-310 §2; D-RES04B-1, D-RES04B-2, D-DATA02E-4, D-OPS01-9

## Context

Accepted questions, accepted lineage, kept runs, accepted content and the candidate runs ask open repairs what they hold. The commit receipts, the native handles and the native batches did not. They read no causal graph, so the question of ADR-310 §2 is theirs: is the record named, or its whole scope held?

## Decision

1. **One place asks:** `engine/workbench/held_records.py`. It reads what is held once, in the snapshot in which the records are read. Without an owner of repairs, or where the stored repairs contradict themselves, every read is refused (503).
2. **A commit group** is withheld when a repair names its receipt, its effect, or anything it accepted: an assertion, an artifact, a native identity or an observation. It is then absent from inspection, history and dependencies, is in no list and is no cursor. A page is filled past what is held, so no count and no short page says that something is missing; after 1,000 groups looked at, the list is refused. Lineage that names a held record is the unknown page that exists already.
3. **A native handle** is withheld by its own name, and **a native batch** by its name or that of one of its observations. A batch without one of its observations would be another batch, so it is absent whole.
4. **The receipt of a command stays.** Whoever sent the change and sends it again gets its receipt: it says what happened to their command, and a repair does not undo that (D-RES04A-7 is about such receipts, and is not ours).
5. **What is composed.** The readers that took `ReleaseHolds` before have it from the same `StoredHolds` (D-RES04B-2); nothing composes any of them in the shipped runtime, which is DATA08's.

**Ways that stay open, and who has them:** F6 `ProvenanceAuthority.release` withholds by its own barriers (the consumer owners of D-OPS03-3); the acceptance decisions and coverage of native intake, which are read from the process and name their batch; the act and the replay of a normalization (RES04C); the repair reads themselves, which name what is held (ADR-354 §4, D-RES04E-3); and every way that has not landed: query results, bundles, publications, exports and delivered copies, each at its landing and at the latest DATA08.

6. **Damaged content** (D-DATA02E-4). Nobody here can take it. A containment needs a classified cause, a plan and a barrier. No landed owner makes a plan from damaged bytes, and a read that installed a barrier would let a reader stop a scope. The reads refuse and say so. With a planner, whoever has the purpose `repairs` can ask for the repair with its plan (`res_c09_4`). The row stays open for the planner (RES04C).
7. **The barrier of a control scope** (D-OPS01-9) names what would be owed, by ADR-297. The obligations of a run are tracked on the run. A barrier document has `repair_refs`, but a run names the serving barrier of F6, and nothing says which scope barrier that is. So it stays empty, and the row stays partial. While the barrier of a control scope stands, the kernel admits no job in that scope, so no command of this ticket works there either.

## Consequences

- `CommitStore`, `NativeHandlesOwner` and `NativeAcceptanceOwner` are built with who answers; `None` refuses every such read.
- A page of commits asks two more statements a group.

## Alternatives considered

- *`blocks` instead of `names`.* It holds all that the repair never heard of: one repair would hide every receipt of the tenant.
- *A word in the list that something is withheld.* It would tell that a held group exists.

## Revisit trigger

A new reader of stored records, or an index that answers for many groups at once.
