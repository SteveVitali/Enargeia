# ADR-255: The shared command protocol reads the stored author of a judged record

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02C (149), branch `eval02c-work`
- **Requirement ids:** none
- **Spec:** E201 `sem_c07_6` (independent actor); G3 per-act authority; ADR-104
- **Extends:** ADR-104 (command protocol), ADR-128 §1 and ADR-216 §R6 (owner declarations)

## Context

`require_operation` refuses `sem_c07_6` unless the stored subject has an actor who is not the caller.
The registration read supplies that subject; command submission passed an empty one, so every lock
was 403 and no owner could change that.

## Decision

`CommandRegistry.with_handler(..., stored_subject=)` lets an owner declare who made the record its
operation judges: a function of realm, tenant and path parameters that returns the recorded author
or raises the owner's own 404. Submission passes it to the existing check, which calls it only after
the caller's exact permission passed. Nothing comes from the request. An operation whose owner
declares none is refused as before. Only `sem_c07_6` declares it: the evaluation's run author. The
full independence rule stays the registry's (ADR-254 §4).

## Consequences

- The shared check now works for commands and still fails closed.
- A bulk member naming `sem_c07_6` stays 403: the bulk owner supplies no stored subject.

## Alternatives considered

- *Exempting `sem_c07_6` from the shared check*: removes a guard the packet requires.
- *Carrying the author on `TargetHead`*: a replay skips the target head, so the check would not run.

## Revisit trigger

A second operation that needs an independent actor, or bulk locking.
