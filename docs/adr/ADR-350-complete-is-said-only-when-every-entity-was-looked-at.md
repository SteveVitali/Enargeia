# ADR-350: "Complete" is said only when every eligible entity was looked at, and nothing is unknown

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A (repair round 1)
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** canonical v0.9.1 §12.3; 09 §5.1, §9 (RES-C02); 08 §1, §7.2; D202 `x_required_semantic_checks/3`; corrects ADR-343 to ADR-349 by section (§14 below)

## Context

An independent review (four major findings) and an adversarial audit (two high, nine medium) read the first head. All of their findings that could be checked against the code are true. Hosted CI then ran the first head, and found a third kind of fault (§13). Most have one root: a run could say `algorithm_complete` although an entity was never looked at, or although something was unknown.

## Decision

### 1. The one rule

`algorithm_complete`, `candidates` and `no_candidates_in_searched_frame` are said only when every eligible entity of the frame was looked at by every declared pass that has to look at it, and nothing is unknown. Everything else is open, and the account says what is open.

### 2. A side that has nobody (audit H1)

If a side of the relation has nobody, every pass has one row, `blocked`, with an unknown number, and the side is named. The words are the same for "nobody is registered" and "nothing about them may be used", so they tell nothing of a withheld record. There are no `keys-NN` rows then.

### 3. The index, at the freeze and later (H2, M1, L5; review minor 4)

Eligibility is read from the accepted rows (`assertion_version`), not from the index. Two things can be wrong with an index row:

- **The index does not hold a value of this kind, and says so.** That is permanent. The entity counts as unseen in that pass. It may have any key, so **every** partition of the pass is `partial` with `null`, and not only `no-key`.
- **The row is missing, or is not its assertion's.** That is damage. `freeze_population` refuses (`accepted_index_differs`, unavailable). In a run nothing is recorded as final: the attempt fails as transient. Once the index is repaired (`canonical_projections.build` at the same vector writes the row again and finds the same generation), the same task goes on.

Nothing indexes the accepted rows by entity, so a freeze reads those of the tenant. That is the cost of not trusting the index here (D-RES01C-3).

### 4. Entities without a key (review M2)

09 §5.1: "Empty or common keys are heavy hitters requiring another supported partition or explicit overflow, not silently dropped records."

- A native state that is no true absence (unavailable, unknown, omitted by policy) makes the entity unseen, as in §3. True absences are `explicit_null`, `empty_string`, `source_omitted`, `not_in_schema` and `xml_nil`.
- An entity without a key here, but with one in another pass that runs, is covered by that pass.
- An entity without a key in any pass that runs is looked at by nobody. Its `no-key` rows are an `overflow` of all the pairs that it would be in. If it would be in none, they are `partial` with 0.

So one such entity keeps a search open. Whether that is what the sentence wants is asked in D-RES02A-4 (8).

### 5. A limit that is used up (review M1)

Three sentences speak to this. Canonical §12.3: "Exhaustion returns continuation/deferred, never complete first-N or global no-match." 09 §5.1: "If a budget is exhausted, stop the affected task with a durable continuation/deferred outcome; do not return first-N as a complete candidate set." 09 §9: "overflow/deferred is prominent and resumable within original budget."

| what ended it | pairs found | outcome | how it goes on |
|---|---|---|---|
| the time of an attempt | some | `deferred_budget` | the same task again |
| the task's own pairs or octets | some | `deferred_budget` | a new task with a larger limit, over the same population and policy |
| a bound of the policy, or the size of one document | some | `incomplete_search` | another policy; D-RES02A-7 |
| any of them | none | `incomplete_search` (check 3) | as above |

With the pairs used up, no original budget is left for the same task. Whether it should be able to go on all the same is asked in D-RES02A-4 (6). Each block and each run keeps whether a limit of the task was used up (`spent`), which D202's closed account has no member for.

### 6. How much there was to search (review M3)

The number of eligible entities of each side and of eligible pairs is counted at the freeze, fixed in the frame, and told first in the state of every run: `eligible entities: 5, eligible pairs: 10`. `CandidateRun` is closed and has no member for it. Registered entities without a usable assertion are not counted. 08 §7.2 takes a population from "`entity_anchor` filtered by registered type and frame" and joins the assertions afterwards; the difference is asked in D-RES02A-4 (3).

### 7. The last transaction asks what every other asks (audit M2)

Uses, repairs, the policy and the generation. The last partition and the run are recorded in one transaction, after those questions. If every partition was recorded before, and the frame does not stand any more, no run is recorded.

### 8. A run keeps what it was (M3, M4; review minors 1, 3)

- Each block has the number of the run that recorded it. A run without an outcome is told with the partitions up to its own number, and never as complete, `candidates` or `deferred_budget`.
- `task_already_searched` is refused only when a recorded run has the row of every partition. If all partitions are there and no run was recorded, the next command records the account.
- Its text says that a recorded run has the row of every partition, and not that each was searched.

### 9. A run that nobody took (M5)

A run without a live lease and past its deadline is open no more. It blocks neither its task nor its effect key. The kernel keeps its job as it is: a queued job past its deadline has no transition (D-OPS02-2).

### 10. Progress (M6, M7)

An attempt searches one partition at least, whatever its time limit. The lease is renewed before each 250 assertions that are read. Assertions and octets are bounded for both sides together.

### 11. What an account may not say (review minor 2)

`run_problems` also refuses: an open run whose rows are all whole; `deferred_budget` with nowhere to go on; a continuation of a row that is not left, or that names another task; a row whose numbers contradict each other or its status; pairs of a pass that do not match its account. `frame_problems` refuses what only the frame can show: another task, frame or generation, other partitions, more entities or pairs than there are, a pass that cannot be run but was, a searched side without anybody, a pair that is not of the frame. The writer and each reader ask both.

### 12. The other findings

| finding | answer |
|---|---|
| M8: the list works before its limit | The page is chosen first; only its runs are composed, and runs over one population share what was read |
| M9: a stated bound in an unbounded valid scope | Refused `valid_scope_unsupported` |
| L1: a policy owner that raises | Nobody can say: the attempt fails as transient. Only `False` ends the run |
| L2: another task's search refuses this one | The lock is of the effect key, not of the tenant |
| L3: a pair that is there already | It takes no room in the limit of pairs |
| L4: a withheld number counts as missing | Kept. The constant words say that such records are in no count and may hold a key |
| L6: `eligible_records` of a row that was not searched | Kept. D202 has no null there; the number is the population that the row is a part of |
| L7: reads wider than said | The read of effect keys is the tenant's. The scan for eligibility is bounded by type and tenant, not by 5,000 |
| L8: a name used twice | The held record if it is the same, otherwise `blocking_policy_differs` or `population_differs` |
| L9: the last run by its time | By its number |
| L10: one damaged run closes the list | It is left out and the list says `unknown` |
| L11: contrary evidence gives a key | Kept. A candidate is no match; the judgement is RES02B's |
| L12: a replay of the command | It asks what a read asks, and is refused alike |
| Review minor 5: 5,000 assertions | D-RES02A-10 |
| Review minor 6: cross-reference | Named `native_cross_reference_same_target`, and the state says what it finds |
| Review minor 7: comparison of versions | D-RES02A-11 |
| Review minor 8: owners | D-RES02A-2, D-RES02A-7 |
| Review minor 9: cost of each partition | The uses are read once for an attempt and judged before each partition |
| Review minor 10 | As L10 |

`effect_key_taken` tells a caller only that their own tenant used the key.

### 13. Tests and mutants

AC4's negatives are written: a stale fence, a lost lease, a cancelled job, an unknown COMMIT of the run, a changed digest, a missing generation, a population above its bound, another task under one command, and another root. A change of a digest is tested on the reader and not in a database. ADR-349's "Each guard has a mutant" was not true: the reviewer named ten guards without one, and four mutants that no test would have killed. Each guard named there, and each one of this round, now has one. **Whether the tests kill them is not known before they run.**

**No search had ever worked on a database.** The statement that reads the frozen assertions gave its list of names the alias `n`, which the landed index joins use for identifiers, so PostgreSQL refused it (`DuplicateAlias`). Reading it against the DDL did not show that; the first hosted run did. The list is called `frozen` now.

### 14. Corrections by section

- ADR-343 §2: the cross-reference family has the name of §12.
- ADR-344 §4: the coverage of a generation says nothing of a row lost since; see §3. §8: see §3 and L7.
- ADR-345 §1, §4: an unknown value is not merely no key; see §3 and §4. §6 stands. §7: the two rows for an open search with pairs are replaced by §5.
- ADR-346 §3, §4: see §7 and §8. §5: a limit of the task needs only a new task, not another policy. §7: the lock is of the effect key.
- ADR-347 §3: a replayed command is included. §7: a run that cannot be read is no longer a closed list.
- ADR-348 §2: also how much there was. §3 is true only now.
- ADR-349: "Each guard has a mutant", "Each statement has a PostgreSQL case but one" and "One order of locks; ADR-346 §7" are corrected by §13 and L2.

## Consequences

- Real data will rarely give a complete search: one entity without any key keeps it open. That is honest and not comfortable.
- A policy with one predicate whose values the index does not hold is never complete.
- One damaged index row stops every search over its population until the index is repaired.
- A freeze costs a read of all accepted assertions of the tenant's scopes.

## Alternatives considered

- **Count an unseen value in `no-key` only** (as before): the key partitions then claim 0 left, though it may belong to any of them.
- **Trust the generation's manifest** for the index rows: it is not compared with them when it is read.
- **Record a damaged row as unseen**: final for the task, though a repair heals it.
- **Let a task raise its own limit**: a task is exact and its digest is cited, so another limit is another task.

## Revisit trigger

The operator's answer to D-RES02A-4; an index over accepted assertions by entity (D-RES01C-3); or paged results (D-RES02A-7).
