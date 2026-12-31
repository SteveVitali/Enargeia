# ADR-278: The operator's list quotes the design on both sides

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** DATA00J1 (153), repair round 2, records only, branch `data00j1-fix2` from bda85bae
- **Amends:** ADR-277 §1, §4 and Consequences. Where they differ, this one is right.
- **Requirement ids:** none owned.
- **Spec:** the focused re-review of bda85bae (1 major, 6 minor, 6 nits). 05, 07 and 15 are
  `05_ontology_workload_charter.md`, `07_semantic_agent_engine.md` and `15_nyc_workload_places.md` in
  `docs/design/engine-phase2/`.

## Context

The re-review found the code, tests and pins of round 1 right. The list on which the operator decides (D-DATA00J1-3) said
of two groups that the design is silent. It is not. ADR-277 is pushed, so the corrections are here.

## Decision

No code, test or pin changes. The list is restated in one DEFERRALS note, which is the only one to read. Each group has the
fact, the design on both sides with its place, the choices, and what today's checks and owners say to each. This is what
ADR-277 and its note said wrongly, too widely or not at all:

1. **"The design says only 'ontology'" (group 9).** 07:397 asks that every ontology dependency resolve under the permitted
   registry snapshot, and 07:71-72 and 15:31 name ontology versions. 15:31 also lets templates use declared synthetic
   references. The rule and an exception for invented examples both have support.
2. **"I found no design text" for the reviews (group 10).** 15:121 says of this journey "Four reviewed synthetic profiles";
   it holds one such review. 15:17 has "profile review" in the activation guards. I missed
   the sentence; 15 is not in this ticket's packet. A claim that a text is absent needs a search of the whole design folder.
3. **Half of 07:291 (§1).** The row goes on: "supported mapped predicate coverage" and other things "are separately
   queryable". Q14 is the coverage question (05:206). So whether the replay should name Q14 is open and is asked in group 2,
   with the three profiles that the replay does not name.
4. **"Nothing else then objects" (Consequences).** This holds for the corrections that `REPAIRS` tests. It does not hold
   for 2(b), 5(b), 5(c), 6(b), 9(a) and 10(a) of the list: a check, an owner or the count of 59 rows refuses each until it
   is updated.
5. **`claims/statement` (§4)** is counted among the 18 members that only the file's hash holds. The sweep changed the last
   claim only. The profile's `namespace` statement is held by an owner, as `ORACLE_ONLY` says. So for 17 members nothing
   but the hash speaks, and for this one it depends on the claim.
6. **`horizon_ids`** belongs to "looked at and not pinned" (§1): the workload binding has H3 and H4, as in C202, and the
   scope also has H2. I found no rule that ties them.
7. **The key namespaces are not free of conflict.** The footprint's cell `/fields/BIN` is in `D203:BIN` in one join and in
   `D203:BUSINESS` in another. The executor's port `key_authority` takes a record and a field and no join, so one answer
   refuses one of the two joins. Neither 07 nor 15 settles it. It is group 12, a question. It is not pinned as a
   contradiction, because both values are already pinned as names that nobody states.

## Consequences

- The operator decides from the note of this round alone.
- DATA00J3 needs groups 5 and 12 decided before it can expect the committed batch of eight relations with `success`.
- The module text of `findings.py` still says that nothing states the key authorities. That is true; group 12 adds that two
  of them disagree about one cell.

## Alternatives considered

- Pin group 12: rejected for this round. It would change code and tests, and whether it is a contradiction is the question.

## Revisit trigger

The operator's decision on D-DATA00J1-3.
