# ADR-129: CI job limit 60 minutes (amends ADR-118 §8)

- **Status:** Accepted
- **Date:** 2026-12-21
- **Ticket:** OPS03 (121), coordinator change at dispatch (branch stevenvitali/enargeia-v09-ops03)
- **Requirement ids:** none
- **Amends:** ADR-118 §8 ("The CI job limit is 35 minutes"); ADR-004 owns CI. ADR-118 stays as written.

## Context

ADR-118 §8 raised the single CI job's limit (`.github/workflows/ci.yml`, `jobs.check.timeout-minutes`)
from 20 to 35 minutes and named "the CI suite approaches 35 minutes" as a revisit trigger. On
2026-12-21 that trigger fired on OPS02 PR #64: run 50860178066 (01fb56ba) took about 34 minutes
(Python 5193 in 20 min, review checker 356, Chromium 130); run 50866827027 (7a5fe023, the same code
plus records) was cancelled at the 35-minute limit with 126 of 130 Chromium specs done; its rerun
passed in 23 minutes. Runner speed varies by more than the remaining headroom, and every ticket
adds tests.

## Decision

`jobs.check.timeout-minutes` is 60. Nothing else changes: the same steps, services, test
selection, validators and pins; no test is skipped, split out or retried. The limit only stops a
hung job; a passing run takes the time it takes.

## Consequences

- A complete run is no longer cut off by runner variance; a hung run is still stopped (at 60
  minutes instead of 35).
- The coordinator records run durations at each boundary; when a run approaches 60 minutes, the
  suite's cost is reviewed (sharding the job or moving slow suites) rather than raising the limit
  again by default.

## Revisit trigger

A run on a PR head takes more than 50 minutes, or a run is cancelled at the limit.
