# ADR-354: A repair is told after the witness was asked in a second transaction, and its names are told whole

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0021, REQ-P2-RES-0022
- **Spec:** canonical §13; 09 §7.3; E201 `res_c09_1` to `_3`, `res_c14_1` to `_4`

## Context

The reads of `engine.repair_runs` ask the current witness first. The landed witness locks the scope's row, which a read-only transaction cannot do, so no read of the package could run in a snapshot. The list of the package also had no filter and no count, and nothing read the actions of several repairs.

## Decision

1. **Two transactions.** What a caller asks for is found in one `REPEATABLE READ, READ ONLY` snapshot with `witnessed=False`. `require_current` then asks the witness in a second one, at the policy epoch of the first. Nothing is told when it does not answer, or when the epoch moved (412). The default of each read stays as it was: it asks by itself.
2. **Names first, rows of one page.** `repair_names` and `action_names` give up to 10,000 names in one order, each from one statement. The rows of one page are read by those names. What is left out of a longer list is said.
3. **Records that contradict themselves are left out of a list with a reason, and refused alone** (503). The bytes that differ are never told. Where a repair's own rows disagree, nothing is installed or changed by a read.
4. **The names of records are told whole; what they say is not.** A plan, a step and an obligation name sources, statements and barriers by kind, ID, version and digest. A repair exists so that somebody can act on exactly those, and a name withheld from the one who has to work on it cannot be worked on. Nothing that a record says is in any answer here. The containment record, which lists everything that is withheld, is never served, and every answer says that only names are told. Whoever has the purpose `repairs` of the tenant may see those names, also of records that an open repair holds. If some of them should be withheld from some readers of repairs, that is the operator's to say: D-RES04E-3.
5. **One control scope is mounted.** A repair belongs to the scope of its job. The owner reads the one that it was mounted for, and another has to be mounted beside it.

## Consequences

- A read takes two short transactions instead of one.
- A list of repairs reads each run of its page by its own statements, at most 200.

## Alternatives considered

- *The whole read in one READ COMMITTED transaction.* The run, its actions and its last step could then be of different moments, and the package would refuse its own rows as unequal.
- *Names as digests.* A digest of a name that the reader can guess tells as much, and nobody could act on it.

## Revisit trigger

An operator's answer to D-RES04E-3, or a tenant with more than 10,000 repairs.
