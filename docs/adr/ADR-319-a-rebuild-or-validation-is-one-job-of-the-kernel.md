# ADR-319: A rebuild or validation is one job of the kernel

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA03A
- **Requirement ids:** none of its own; contributor
- **Spec:** canonical v0.9.1 §11.1; E201 `arch_c10_4`, `arch_c10_5`; D201 storage SQL (`maintenance_operation`); G4 §3; ADR-106, ADR-107, ADR-125, ADR-318

## Decision

### 1. What is recorded

One transaction writes the sealed plan, one job of `engine.execution` and the `maintenance_operation` row (`index_rebuild` or `verify`) that joins them. The plan fixes the vector: a rebuild takes the last cuts of every scope of the tenant, with what those commits stand on elsewhere; a validation takes those of the generation it was given for.

- The job is a child of the job that owns the named budget root, and is charged to it. Its deadline is six hours or the root's own, whichever comes first.
- The kernel has no job kind for index work. `publish` is taken, since components are built for publication. The payload `index-operation:<id>` says whose job it is (`PayloadHandlers`). A reading (D-DATA03A-3).
- The operation's ID is made of the tenant and the command. The same command is answered with what it recorded; with another content it is 409.
- A tenant has one open operation at a time, because one operation writes all index rows.

### 2. What the handler does

It builds or compares in one transaction, asks the kernel again whether the job may still act, and records the outcome there.

| what happens | outcome |
|---|---|
| built, or compared equal | `completed` |
| compared, and a component differs | `failed`, `components_differ`. Nothing is repaired |
| the build is refused | everything is undone, then `failed` with the code of the refusal is recorded |
| somebody else built a generation in between | `failed`, `generation_changed` |
| cancelled, or the lease or the deadline is over | nothing is committed; the attempt had no effect |
| the COMMIT does not answer | an unknown effect, never "no effect" |

### 3. Settling an unknown outcome

`IndexOperationHandler.recorded` takes the tenant's lock, which is free only when the transaction that may have recorded the outcome has ended, and then looks. It never builds again by itself. `IndexOperationReconciler` is the kernel's reconciler over it; a lookup that could not say gives no reservation back.

### 4. What does not exist yet

No runtime makes this handler part of a worker. It was written against `JobHandler`, and its database tests claim and finish the job through the kernel's own functions. It has not run under `JobWorker` (D-DATA03A-4).

## Consequences

- An operation that is queued behind a dead job says `failed: job_<state>`, and the next one may start.
- Two tenants never wait for each other here; two operations of one tenant do.

## Alternatives considered

- **Do the work in the request.** A rebuild may read 64 MiB; the protocol's receipt says recorded, not done.
- **Let a validation repair what it finds.** It would hide the damage it was asked about.

## Revisit trigger

A job kind for maintenance in G4; sealed segments, whose operations take longer than one transaction.
