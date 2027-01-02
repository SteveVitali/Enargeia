# ADR-169: PostgreSQL test server shared memory 1 GB (CI service and local harness)

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DATA02B (129), coordinator change before readiness (branch stevenvitali/enargeia-v09-data02b).
  ADR-169 was reserved for a DATA02B repair round 2; the focused re-review found none needed, so this
  coordinator change takes the number.
- **Requirement ids:** none
- **Amends:** ADR-004 (CI) and ADR-081 (the PostgreSQL test harness) by adding one container option each;
  both stay as written.

## Context

CI run 51509309324 on 676bfba1 (PR #74) failed twice with the same cause, late in the one pytest session:

- attempt 1: 8007 passed, 3 skipped, 4 errors (17:55 of tests);
- attempt 2: 8008 passed, 3 skipped, 3 errors (22:21).

Every error is a database setup in `tests/harness/test_storage_db_guard_pg.py`, near the end of the suite:
`psycopg.errors.DiskFull: could not resize shared memory segment "/PostgreSQL.…" to 33554432 bytes: No space
left on device`. The PostgreSQL service container has Docker's default `/dev/shm` of 64 MB. PostgreSQL's
dynamic shared memory (cumulative statistics and other shared areas) grows with the objects of the many
throwaway databases one session creates, and the 32 MB segment no longer fits. The previous green run on this
PR (51476322252, b35b8f64) ran fewer tests. Nothing in the failing tests or the code under test changed; the
suite crossed a capacity line that grows with every ticket.

## Decision

The PostgreSQL server used by tests gets a 1 GB `/dev/shm`:

- CI: the `postgres` service's `options` add `--shm-size 1g` (`.github/workflows/ci.yml`);
- local harness: `tests/support/postgres.py` starts its throwaway container with `--shm-size 1g`, so local and
  CI servers stay alike (the same image digest rule).

Nothing else changes: the same image, steps, test selection, validators and pins; no test is skipped, split or
retried, and no PostgreSQL setting is changed.

## Consequences

- The full suite no longer fails on shared-memory exhaustion at the current size; the runner (16 GB) and local
  hosts have the memory to spare, and `/dev/shm` is used only on demand.
- If shared memory still runs out, the cause is investigated (a test holding sessions or segments open) before
  raising the size again.

## Revisit trigger

Any `could not resize shared memory segment` or `DiskFull` on `/dev/shm` in a test run.
