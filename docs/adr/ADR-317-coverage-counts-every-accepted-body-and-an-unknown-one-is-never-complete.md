# ADR-317: Coverage counts every accepted body, and an unknown one is never complete

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA03A
- **Requirement ids:** none of its own; contributor
- **Spec:** canonical v0.9.1 §10.2, §11.3; 08 §4, §7.2; D201 `x-semantic-rules` 20 and 29; 09 §7.1; ADR-316

## Decision

### 1. What is counted

Every accepted assertion of the tenant at a knowledge vector, found from `assertion_version` and never from an index. Each is exactly one of `held`, `native_only`, `unavailable` and `not_projected` (no row, a row of another version, or a row that is not its body's).

Coverage is by predicate revision, with the operators that **every** body of the predicate takes. `complete_for(predicate, operator)` is:

- `True` where each body takes the operator, or there is none;
- `False` where one does not: one value that is not held takes equality away from its predicate, and from no other;
- `None` where the bodies could not all be read. 08 §7.2 wants "typed unsupported/unavailable coverage and never a misleading complete population". Then there are no counts either, and the reason is a code.

This is what a query compiler asks (RES02A on). No query is built here.

### 2. When it cannot be said

Unknown: a vector that nobody may read at, a body that is not its digest's, a missing change, more than the bounds, or rows that moved while they were read. A vector that names no cut for a scope in which the tenant has accepted groups is refused, `vector_scope_missing`: its bodies would be left out and nothing would say so.

### 3. Bounds and cost

5,000 assertions, 1,000 groups, 64 MiB of bodies, 256 scopes, 1,000 predicates, 200,000 edges. The first three are counted by one statement before a body is sent. Beyond a bound everything is refused, `projection_exceeds_bound`; nothing is cut off.

| act | statements |
|---|---|
| list, inspect or history of the indexes | 3, whatever the tenant holds: the last cuts, the newest generation, the latest 200 operations. An inspection reads the clock too |
| coverage | 3 and those of the vector's check |
| rebuild | the same, a second reading of the rows if one was written again, about 15 for each row that is written again, one whole reading of each commit group (`read_accepted`), one for the edges, and about 20 to record four components |

None of the statements over `assertion_version` has an index by tenant or scope: each reads the whole table (D-RES01C-3). The list's operations are ordered over all index operations of the tenant before the latest 200 are kept.

### 4. What is told of it

Nothing over HTTP. A count tells how many accepted assertions there are, and so would a flag that changes when one is withheld. Every index answer says the same constant words instead (ADR-320 §2). The counts are in the stored manifests and receipts, which no route serves.

## Consequences

- A tenant beyond the bounds cannot be rebuilt or covered by this path. The sealed segments (163) are for that.

## Alternatives considered

- **Count the index rows.** What is missing would vanish. D201 rule 29: "Query capability status must account for every eligible body".
- **Coverage by value kind.** One predicate has one kind, but each body's own state decides.

## Revisit trigger

The first query compiler that asks; a tenant near a bound.
