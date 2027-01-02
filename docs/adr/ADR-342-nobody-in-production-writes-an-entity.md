# ADR-342: Nobody in production writes an entity, so a real search has nothing to search

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** canonical §12.3, §12.7; 09 §5.1, §5.3; D201 DDL `entity_anchor`; dispatch question 1

## Context

A D202 `Candidate` joins two `EntitySubject`s. Both are rows of `engine_p2.entity_anchor`, and every accepted assertion about an entity has a foreign key to one. A search of the code finds only readers of that table. Without a writer a real installation has no entity, and a search must not say "no match" about that.

## Decision

1. **This ticket does not write an entity.** A candidate run is given entities; it makes none. Which source records are one entity is a membership decision (09 §5.3), and a candidate is none.
2. **The writer is provisionally RES03 (173)**, which owns membership, in the one canonical transaction (TX-A). D-DATA06A-9 already names it, and the same rule holds: each anchor stands at a commit that a group made. The coordinator confirms the owner (D-RES02A-1).
3. **Until then the population is empty, and the run says so.** Each pass that can be run has one row, `all`, `blocked`, with 0 eligible records and an unknown number of pairs not searched. The outcome is `incomplete_search`, `algorithm_complete` is false, and the state says `no_registered_entity_is_in_the_population`. It is never `no_candidates_in_searched_frame`.
4. D-RES01C-4 names this ticket for membership. 09 §5.3 and the chain give membership to RES03 (173), which is right; the row is routed there.

## Consequences

- Everything that finds a pair is shown on fixture entities only. The fixture writes the anchors itself and says so.
- The same words are given when a population is empty because nothing in it may be used: a reader cannot tell the two apart, which is intended (ADR-347).

## Alternatives considered

- *Write an anchor for each native record here.* It would decide that each record is an entity of its own, with an identity scope and a type that no owner approved, and RES03 would have to undo it.
- *Search native handles instead of entities.* `Candidate.left` and `right` are `EntitySubject` in D202.

## Revisit trigger

The first ticket that writes `entity_anchor`.
