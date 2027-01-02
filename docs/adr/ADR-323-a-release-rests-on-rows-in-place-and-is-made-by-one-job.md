# ADR-323: A release rests on rows in place, and is made by one job

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001, REQ-P2-ELE-0008
- **Spec:** canonical v0.9.1 §11.1, §11.3; 08 §4, §5 steps 5 and 6; ADR-316 to ADR-321; D-DATA03A-2

## Context

Index rows are written in place (ADR-318 §2), and a published release must not change. Three things can rewrite the rows of a generation: a rebuild, a later revision of the registry, and a later projection version. Questions 1 and 2 of the dispatch note.

## Decision

### 1. One package writes releases

`engine.generation_releases` validates a generation, publishes it, and says what may be told of it. `engine.canonical_projections` stays the only builder of generations; `engine.release` is the guard of software releases and is another thing. Six record kinds are reserved to the producer `generation releases` in `engine/canonical_commits/artifacts.py`.

### 2. Validating and publishing are operations

Each is one sealed plan, one job of the kernel (kind `publish`) and one sealed outcome. The job is a child of the job that owns the budget root of the command. A tenant has one open operation at a time, and another is 409. The locks have one order everywhere: the tenant's, the control rows by ascending ID, the release head, and the kernel's in its own order. `admit` does not wait for the tenant's lock: a tenant whose rows are being read or written is busy, and that is 409 as well.

### 3. What keeps the rows of a release

| moment | what is asked |
|---|---|
| validation and TX-P | every row is read again, twice each, under the tenant's lock, and every component digest compared |
| a rebuild that wrote a row (`arch_c10_4`, `arch_c04_6`) | each published head of the tenant is compared again in the same transaction. One that does not hold is `release_rests_on_rows`, and the rebuild is undone |
| a rebuild that is to take the rows anyway | `basis_refs` of `arch_c10_4` names exactly the published head that gives way (`Request.yields`). One that is not a head any more is `release_changed` |
| a rebuild at the served generation's own vector, without that name | its rows are restored exactly (`restore`), registry included |
| a served release whose rows differ all the same | `require_rows` refuses `release_rows_differ`. Nothing is repaired silently |

`require_rows` is for whoever answers a question from the rows, which is the query compiler's ticket (D-DATA03B-2). No read of this ticket compares rows, and every answer about a release says so.

So a change of `PROJECTION_VERSION` cannot take the rows from under a served release unless somebody names that release.

### 4. Building over HTTP

`arch_c04_6` and `arch_c10_4` are two commands on one builder, and both record the same index operation. `arch_c10_4` names an index at the generation it has. `arch_c04_6` names what the caller believes the next generation follows, and ADR-328 §4 says how each member is compared. The vector is never the caller's: a build is always at the last commit of every scope of the tenant, and the builder asks `require_every_scope` itself.

## Consequences

- A tenant whose rows are damaged while a release is served gets them back by a rebuild, or is told that the release is in the way.
- A rebuild that wrote something costs one more comparison for each published head of the tenant. There is one head for a publication scope, so that is one.
- A validation and a publication each read up to 5,000 assertions or 64 MiB twice; above that they are refused (`Bounds`).

## Alternatives considered

- **Copy the rows of each release.** The byte-pinned index tables have one row for an assertion and no generation in their keys. Sealed segments (163) are the design's own way to content that is stored once.
- **Let a rebuild win and mark the release stale.** A served release would then change without an act of anybody.

## Revisit trigger

Sealed segments (163), a second projection version with a served release, or a query path that reads a release.
