# ADR-352: A stated value that makes no key keeps its pass open

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A (repair round 2)
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** 09 §5.1, §9 (RES-C02); corrects ADR-350 §4, §7, §12 and §13

## Context

The re-review of ADR-350 closed every high, major and medium finding, and named nine minor ones. The first matters most: a number without a qualifier that its pass takes into the key made no key and was told as an absence. If the entity had a key in another pass, the run could be `no_candidates_in_searched_frame`.

## Decision

### 1. The rule

A value that is stated, and lacks a part that the pass takes into the key, leaves its entity **unseen in that pass**. Every partition of the pass is then `partial` with an unknown number, or `overflow` with one if it also left keys out. Another pass that has a key of the entity does not change that. D201 writes `null` for "has none" and for "nobody knows", so the code cannot say that nothing was there to compare.

### 2. Every way in which a stated value ends without a key

| what is stated | what the pass says |
|---|---|
| an identifier without an issuer or a namespace that the index does not hold (`native_only`, `unavailable`) | unseen |
| an identifier that the index holds, with a null or empty issuer, namespace, literal or declared qualifier | unseen (this round) |
| any other value of the predicate that the index does not hold, such as a link whose record is not registered | unseen |
| a state that is no true absence (unavailable, unknown, omitted by policy) | unseen |
| an assertion whose polarity is unknown | unseen |
| a row that is missing, or is not its assertion's | damage: refused, nothing is recorded (ADR-350 §3) |
| a denied value | no key: the entity is said not to have it |
| a true absence (`explicit_null`, `empty_string`, `source_omitted`, `not_in_schema`, `xml_nil`) | no key: nothing is stated |
| a value of another predicate, or of another version of the same one | not of this pass, which names one exact version; the entity is in `no-key` as one without a key |
| a value that may not be used, or is not open at the cut | in no count; the constant words say that such records may hold a key |

A key that was left out whole for a limit is a key, and its pairs are counted (`overflow`). In the two rows before the last, the entity is covered by another pass if that has a key of it, and is otherwise an `overflow`.

**What stays complete.** One entity with a number only and another with a link only each have a key, in different passes, so no pass compares them. The run is complete for the declared passes. Each row `no-key` has the number of entities without a key in `missing_feature_records`, and the view shows it. Whether the design wants that is asked in D-RES02A-4 (8).

### 3. The word for it

`Statement.unseen` says whether a partition that was searched met an unseen entity. The word is said whenever that is so, also if each row is an `overflow` and also while the run is open. One word covers all the ways of §2, since the closed document does not say which it was.

### 4. Two who record one name at once

The lock is of the effect key, so two tasks with one `task_id` and two effect keys, or two callers who declare or freeze one name, can both try to insert. The second is refused `candidate_record_taken`, a conflict (409), by the statement's own refusal. In a worker it is transient, as before. It is tested offline with a statement that raises what the database does; there is no PostgreSQL case, because a certain one needs two threads.

### 5. The other minor findings

| finding | answer |
|---|---|
| 2: two words promise too much | "may" in `SPENT` and `NO_OUTCOME`, and in `LEFT`, which promised the same |
| 5: mutants | `room.held` and the order of a frame's runs (L9) have one and a test. So has each new guard, but not the two lines of the next row |
| 6: `frame_stands_no_more` | The worker never commits the last partition without the run, so this is no case of its own, as ADR-350 §7 tells it. It guards against rows of somebody else, and a comment says so. It has no test and no mutant, and neither has the transient retry of §4 |
| 7: cost | True and not changed. The time of judging against the length of the lease is not measured, and D-RES02A-10 owes it with the size |
| 8: `architecture.md` | It now says "that has to look at it" |
| 9: a repeated freeze | It returns what is held and does not ask about its uses. Each task over it asks. The docstring says so |
| expected mypy error in `owner.py` | True by reading: the list in the other branch cannot hold `None`. It is two returns now |

## Consequences

- A policy that takes `epoch` or `program` into a key is never complete over a population in which one number lacks it. A second pass without the qualifier finds the pairs and does not close the first.
- The reviewer's expectation that such a run is complete, and our own test of it, are turned round.

## Alternatives considered

- **Only name the gap in the record**: the run would still say "complete".
- **A word for each way of §2**: needs a member for each in every recorded row.
- **A lock on the name too**: a second lock with an order of its own, for a case in which nothing false is stored.

## Revisit trigger

The operator's answer to D-RES02A-4 (8), or an identifier contract that tells "has no epoch" from "epoch not known".
