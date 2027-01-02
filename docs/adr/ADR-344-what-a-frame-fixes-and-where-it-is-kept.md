# ADR-344: What a frame fixes, and where it is kept

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** 09 §5.1; canonical §12.3; D202 `ResolutionTask`; 08 §7; dispatch questions 2, 9 and 11

## Context

The task names a population, a frame is named by the run, and no landed artifact holds either. D201 registers no kind for them, and none of the 14 digest profiles of D201 is for them.

## Decision

1. **Seven kinds of own sealed artifacts**, reserved in `engine.canonical_commits` for the producer "resolution candidates": `BlockingPolicy`, `EligiblePopulation`, `ResolutionTask`, `ResolutionFrame`, `CandidateRunPlan`, `CandidateBlock`, `CandidateRun`. Each has the codec's closure seal, a deterministic ID and version 1, and is read only if its digest holds and its tenant is the reader's.
2. **The population is frozen by name.** `freeze_population` records the ID and version of each accepted assertion, at the tenant's latest vector, about an entity of one type and identity scope, that may be used at that moment. An entity is in the population if at least one is. Two different sides are two such questions; a side asked twice is one.
3. **The frame is recorded with the task's first run** and names the exact task, population, policy and index generation, whether the relation has a direction, and each pass and partition in order. `CandidateRun.frame_ref` is its reference. The task has the relation, feature program, policies, limits and root; the population has both sides and the vector; permissions are not frozen, they are asked again (ADR-347). Sources and mappings are fixed through the named assertions, whose bodies state them.
4. **The generation at exactly that vector has to be there** (`index_generation_absent`), because its coverage says that no accepted assertion lacks an index row.
5. **When something changes while a run works:** an input that may not be used any more, a policy that is not active any more, or a generation that was rebuilt ends the run there; what is left is `blocked`. If nobody can say, the attempt fails and may be tried again. An accepted assertion that came later is not in the frame.
6. **`valid_scope` has to be the whole time.** Nothing that has landed compares two extents, so a narrower one is refused `valid_scope_unsupported` and not ignored (D-RES02A-3).
7. **Only accepted records of the tenant are read.** A reference that a customer holds in private is no accepted assertion, and nothing here takes one. The private path of F4 stays F4's (D-RES02A-6).
8. **Cost.** Eligible assertions: the index `assertion_population` by scope and type, so the assertions of that type and not the tenant; refused whole above 5,000 assertions or 64 MiB of bodies. Uses and features: by primary key, at most those 5,000. Runs of a tenant: its jobs by tenant, then by primary key. Whether an effect key is taken: the tenant's tasks in one scope, by kind, with no index on the key (D-DATA03B-9).

## Consequences

- A population above the bound cannot be searched at all. It is never a first part.
- The same population serves many tasks.

## Alternatives considered

- *Freeze a query instead of names.* What it gives changes with uses and closures, so two reads would not be about the same records.
- *Pin the population in the task's own body.* The D202 shape is closed.

## Revisit trigger

A registered kind for a population or frame, or a population that has to be larger than the bound.
