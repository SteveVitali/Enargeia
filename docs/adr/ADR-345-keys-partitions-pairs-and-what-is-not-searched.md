# ADR-345: Keys, partitions, pairs, and the account of what was not searched

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** 09 §5.1; canonical §12.3, §12.7; D202 `Candidate`, `BlockAccounting`, `CandidateRun`, `x_required_semantic_checks/3`; dispatch questions 5, 6, 7 and 11

## Context

A search has to keep each pair once with all that gave it, never cut after the first N, and say what it left out in numbers that are true. `null` and `0` are different answers.

## Decision

1. **Keys.** A pass groups the inputs by exact key, once. A value that is null, unknown, denied or without a declared qualifier is no key and joins nothing. Work is the inputs plus the pairs, which are counted before one is made; there is no product of two populations.
2. **Partitions.** A key belongs to the partition `keys-NN` that its digest names, and entities without a key to `no-key`. A partition is the same whenever it is searched.
3. **A key is searched whole or not at all.** One with more records than the policy allows, or whose pairs do not fit the limit of the pass, of the run or of one document, is left. Its pairs are counted exactly, once for each key, and its partition says `overflow`.
4. **Unknown numbers.** A partition that was not searched has `null`, and so has `no-key` when a value is stated that the index does not hold: nobody can say what that one would have joined, so the row is `partial`.
5. **One pair once.** An identity relation has one population and no direction: the lower ID is left. Another relation has a left and a right side, and both directions are two pairs. No record is paired with itself; where the sides overlap, those are subtracted. `generating_pass_ids` has every pass, `feature_input_refs` every input. `duplicate_pairs` counts the pairs that another key of the same partition had given.
6. **The ID of a pair** is a digest of the relation and its two ends, so two runs that find a pair name it alike.
7. **The words** (one function, `outcome_of`):

| account | pairs | outcome |
|---|---|---|
| every row `complete` with 0 left | some | `candidates`, `algorithm_complete` |
| every row `complete` with 0 left | none | `no_candidates_in_searched_frame`, `algorithm_complete` |
| not complete | none | `incomplete_search`, whatever stopped it (check 3) |
| not complete, the same task can go on | some | `deferred_budget` |
| not complete, otherwise | some | `incomplete_search` |

8. **`true_link_recall_claim` and `recall_audit_ref` are always null.** No pass here takes the best k of anything.
9. **Check 3 is `run_problems`.** The writer asks it before a run is recorded and each reader again. It holds `schema_examples/3` and refuses `/4`.

**The oracles.** R24 (nothing found, a required feature unavailable, index not complete): `incomplete_search`, and the run has no member that says there is no entity. R21 (B is a copy of A, assurance expired): a run shows one pair of the two and keeps both inputs. It makes no claim of independent sources. That the two are one source group is the lineage's and the evaluation owners' to say; `blocked_stale_assurance` is SEM04E's, and catalog visibility the source catalog's. None of those three is shown here.

## Consequences

- With two keys that share a pair, the numbers of pairs not searched can name one pair twice. The number is exact for keys and an upper bound for distinct pairs; ADR and code say so.
- A policy with too few partitions continues in coarser steps, and finds the same.

## Alternatives considered

- *Search the first N records of a common key.* It is what 09 forbids.
- *`deferred_budget` for an empty run that was stopped.* Check 3 wants `incomplete_search`.

## Revisit trigger

A family whose comparison is no equality (a distance, a range, a best k) becomes runnable.
