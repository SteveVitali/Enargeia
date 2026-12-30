# ADR-275: The journey factories share one package for what no member decides

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** DATA00J1 (153), branch `data00j1-work` from the dispatch commit 59bd8d8e (RES01B head 5ae4ade7)
- **Requirement ids:** none owned (requirements-owner.json is empty).
- **Spec:** the DATA00J1 contract and its dispatch note ("Reuse its general parts by moving them to one shared place
  rather than copying them; keep its public names and behaviour").

## Context

Three factories take disjoint members of one committed document, `D203-execution-journey.json`: the native starting
state (DATA00J2, landed), the semantic artifacts (this ticket) and the execution oracle adapter (DATA00J3). The first
one held, inside its own package, both what is specific to its members and what every slice of the journey needs: the
pinned bytes, the two parsed views, the bounds, the schema call, the seal, the exact oracle and the workload files.

## Decision

1. **`engine.synthetic.execution_journey`** holds the general parts once:
   - `source`: the pinned path and hash, the bytes, the two parsed views;
   - `problems`: `JourneyProblem`, `Checker`, `run_checks`, `guarded`, `split_conflicts`, `utc_instant`;
   - `workload_files`: the committed files a workload binding names, by their SHA-256;
   - `slices`: `select_members`, `inventory_problems` with the bounds, `validate_body`, and `JourneySlice` with
     `seal_slice`: the sealed result whose `passed` is derived.
   It selects no member, pins no body and judges no relation.
2. **`native_starting_state` moved onto it.** Its public names stay importable from its own package root, and its
   problems and results are the same; its tests changed only where they reached a moved seam. The
   generic mutations its tests used moved to `tests/engine/synthetic/mutations.py`.
3. **A slice is a subclass.** `JourneySlice` reads the owned selectors, the pinned conflicts and its name from class
   members, so a factory states what it owns and cannot restate how `passed` is derived.
4. **One name for a finding.** `split_conflicts` compares what the checks refused with what a factory pins. A refusal
   that is not pinned is a problem, and so is a pinned one that no longer holds.

## Consequences

- DATA00J3 adds its members and its relations, not a third copy of the seal or the oracle.
- A change to the seal or the bounds now reaches both factories, and both suites test it.

## Alternatives considered

- Import the general parts from `native_starting_state`: rejected. The semantic factory would then depend on the native
  members it does not own, and an import of one factory would name the other.
- Use `engine.synthetic.corpus`: rejected. It wraps another set of documents and has its own identity rules.

## Revisit trigger

DATA00J3 needing a slice whose `passed` depends on something this package cannot state.
