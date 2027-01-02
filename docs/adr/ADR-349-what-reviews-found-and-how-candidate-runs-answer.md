# ADR-349: What reviews of recent tickets found, and how candidate runs answer

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** dispatch note of RES02A

## Context

The dispatch note asks that an ADR names the answer to each.

## Decision

| finding | answer here |
|---|---|
| The design may have a field or profile for it | D201's 14 digest profiles, D202 and the DDL were searched: none is for a population, frame, policy or block (ADR-344 §1). `CandidateRun`, `BlockAccounting` and `Candidate` are D202's own |
| A landed rule is reused | Uses and repairs by `UsesNow`, index rows by `index_row_state`, digests and seals by the codec and `store_artifact`, generations by `current_generation`, jobs by the kernel, pages and cursors by the jobs owner's |
| The schema validator refuses one container in two places; E201 refers to D202 by URN | Each candidate and reference is made anew. The tests' oracle follows such references by name |
| A recorded thing is judged by its own cut | The vector, inputs and generation are the frame's. Only whether they may be used is asked now |
| An owner that raises, or answers something else | `PolicyStanding`: only `True`. The use gate by the landed judge |
| What may not be told never was | ADR-347, for list, inspection, history, cursor and the refusal of a command |
| Hostile sizes | The task is decoded whole or refused. Passes, partitions, records of a key, pairs, inputs and octets are bounded, and pairs are counted before they are made |
| One order of locks; the clock after a wait | ADR-346 §7 |
| Doubles hide the database | Each statement has a PostgreSQL case but one: the endpoints of a relation are refused over scripted rows only. No case has run yet |
| A root of its own | Each database copy has one (`fresh_root`) |
| What a route really answers | The withheld and the absent answer are compared without `request_id`; a tenantless grant is asked of the owner directly |
| The browser sends what the schema wants | The spec sends one whole task and was read against the panel |
| Whole-tree scans | dependency table, module map, Django-free list, seal writers, two name lists of the disabled kernel |
| Each guard has a mutant | `docs/build/reports/RES02A-proof/mutants.py`; what has run is in the run ledger |
| Records say no more than the code | What is not connected, not run and not decided is named in each record |

## Consequences

- None beyond the ADRs before.

## Revisit trigger

A review finds one of these again.
