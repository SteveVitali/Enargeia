# ADR-171: Native registration runs only at SERIALIZABLE

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DISC03C (130), the first composer of `engine.native_handles.accept_registration`
  (D-DATA02B-10, recorded by the coordinator)
- **Requirement ids:** contributor only; no requirement disposition changes
- **Spec:** D201 §4.4 (one accepted observation is the subject of one native identity); ADR-162 §§3-4
  and ADR-165 (the kernel's SERIALIZABLE `commit_change` and whole-transaction retry); amends the
  wording of ADR-168 §4 by this dated note (ADR-168 is pushed and immutable)

## Context

ADR-168 §4 locks the observation row (`FOR NO KEY UPDATE`) before reading its attachment and subject
rows, "so concurrent registrations of one observation are ordered", and the `observation_holders`
docstring said the later one reads the earlier one's rows. Both are true only at READ COMMITTED. The
kernel runs `commit_change` at SERIALIZABLE, where the later registration waits on the lock and then
fails with a serialization failure (40001); the kernel's retry re-reads and refuses it
(`observation_registered`). `accept_registration` takes a caller-owned transaction and checked only
that one was open: at REPEATABLE READ the later one would wait, then read the holder rows as absent from
its snapshot and register a second identity of the observation.

## Decision

1. `accept_registration` refuses fail-closed, before it reads anything, unless `SHOW
   transaction_isolation` is `serializable`: `CommitRefusal("serializable_required", "invalid")`.
   `register_native_handles` (the kernel's SERIALIZABLE transaction) always passes.
2. Wording of ADR-168 §4, corrected (2026-12-24): the observation lock makes the later registration
   wait for the earlier one's end; at SERIALIZABLE it then fails with a serialization failure and the
   kernel's whole-transaction retry reads the earlier rows and refuses it (`observation_registered`).
   It does not read the earlier rows in its first attempt. The `observation_holders` and
   `accept_registration` docstrings say this.
3. Tests (`tests/engine/native_handles/test_concurrent_registration_pg.py`): a registration at READ
   COMMITTED or REPEATABLE READ is refused and writes nothing; two READ COMMITTED readers of one
   observation's holders are ordered by the lock (the second waits); two registrations of one
   observation in separate SERIALIZABLE transactions end with one identity, the second's attempts
   being exactly a serialization failure then `observation_registered`.
4. Test support: `NativeWorld.seed()` sets its idle connection to SERIALIZABLE when the caller set no
   level (the callers that compose `accept_registration` in an open transaction); `native_proposal`
   takes `stage_scope=` (default `"A"`, unchanged) so a race test can stage a plan in another scope. No
   existing assertion changed.

## Consequences

- A caller composing `accept_registration` in its own transaction must open it SERIALIZABLE (the
  DISC03C handoff test does). A lower level is a typed refusal, never a silent fork of identity.
- Removing the guard fails the isolation test; removing the lock fails the ordering test (both shown on
  an isolated scratch copy).

## Alternatives considered

- **Raise the isolation level inside `accept_registration`.** Not possible: the level is fixed once a
  transaction has run a statement, and the caller owns the transaction.
- **A database constraint of one identity per observation.** Not available: the pinned SQL keys
  `observation_subject` by (observation, handle) (ADR-168 alternatives).

## Revisit trigger

The kernel's transaction level changes, or a durable one-identity-per-observation constraint lands in
the storage schema.
