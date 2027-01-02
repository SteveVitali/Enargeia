# ADR-348: The owner of RES-C02, and its view

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** 09 §9; 10; E201 `res_c02_1`, `_2`, `_3`, `_5`

## Context

Four operations and a view in the knowledge module, over landed helpers.

## Decision

1. **`engine.workbench.resolution_candidates`** owns the three reads and the command, under the purpose "resolution candidates". The command takes the D202 task; its receipt says that a run was recorded, with its job, and never that something was found.
2. **The document is the exact `CandidateRun`.** What a reader needs beside it is in the state's omissions: each pass that cannot be run with its reason, common keys, partitions that are left, waiting or blocked, and no population. Three sentences are in every answer: a candidate is no match; a pair that is not here may still be one entity; records that may not be used are in no count.
3. **A run whose job did not end** is told with what it has, as `incomplete_search`, with the job's state as its lifecycle and no version.
4. **The view** is a configuration of the landed record panel, in the asset that is loaded on demand. Each row of the account is a member of its own, and an unknown number reads `unknown`. To continue, the same task is sent again; no route gives a task back, so its caller has to have kept it (D-RES02A-8).
5. A grant without a tenant is 403 `platform_scope_required`. **Nothing is connected in the shipped runtime**: each route is a typed 503.

## Consequences

- The command form starts from a blank task, since nothing can be proposed for it.
- No new component, client or state was needed.

## Alternatives considered

- *A table of passes of its own.* The panel has to fit the on-demand budget and serves every record type alike.

## Revisit trigger

The first view that has to compare two runs, or a route that reads a task.
