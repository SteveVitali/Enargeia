# ADR-347: A run is told whole or it never was

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** canonical §8; 10; 09 §5.1; dispatch question 10

## Context

The counts, common keys and unsearched numbers of a run can show that a record exists which a reader may not be told of.

## Decision

1. **What may not be used is in no population.** It is judged when the population is frozen, and what is left out is counted nowhere. Every answer says so in constant words, whether or not something was left out.
2. **A frozen input is asked again** when the task is admitted, before every partition and at every read. If one of them may not be used now, the whole run is withheld: its pairs, counts, history and digest rest on it.
3. **A withheld run is the same 404 as one that never was**, and is missing from the list without a word. A task over such a population is refused as `population_absent`. Where nobody can say, the answer is 503, and a list says `unknown`.
4. **Judged twice at a read:** by the stored rows in the snapshot that finds the run, and by the current witness in a second transaction before the answer. The grant is asked again after that.
5. **An open repair that names the run** withholds it too.
6. **What is left.** Two runs side by side over two populations show that the second has fewer records, and not which were withheld or why. A reader who saw a run and then finds it gone learns that something restricts it. A finished job is told to the reader of jobs under the purpose `operations execution`. This is the reading of D-DATA02E-2, D-DATA03A-3 and D-DATA03B-4, and waits for the same answer of the operator (D-RES02A-4).
7. The list looks at the latest 20 runs of the tenant, because each costs a judgement of its population, and always says so.

## Consequences

- One assertion whose use ends takes every run over its population from the readers.
- Reading the list costs at most 20 judgements of up to 5,000 assertions, once for each population.

## Alternatives considered

- *Tell the run without the withheld pair.* The counts and the digest would still show it, and D202's check would fail on a changed count.

## Revisit trigger

The operator answers the question of D-DATA02E-2.
