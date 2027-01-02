# ADR-322: CI runs three parallel parts and one check (amends ADR-001 and ADR-129)

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03A (161), coordinator change on operator decision B78
- **Requirement ids:** none
- **Amends:** ADR-001 (CI is one job); ADR-129 (the limit of that job, raised to 90 minutes by B75). Both stay as written.

## Context

One job ran lint, the Python suite with PostgreSQL, the self-test of the review checker, the frontend
unit tests, the Chromium specs and the build-memory validator, one after the other. Three runs in which
nothing had failed were stopped by its limit of 90 minutes within ten hours: 53150956987 (attempt 1),
and the first two attempts of 53201840580. The Python suite takes 45 to 71 minutes, depending on the
runner, and every ticket adds tests. A failure in Chromium showed only after all Python tests had
passed: for DATA03A in its fourth run.

## Decision

1. `.github/workflows/ci.yml` runs one matrix job `part` with three parts, each on its own runner with
   its own setup and PostgreSQL service:

   | Part | Make targets | Limit |
   |---|---|---|
   | `python` | `test-python` | 90 minutes, as before |
   | `browser` | `test-browser` | 45 minutes |
   | `records` | `lint test-unit test-review`, then the validator in both modes | 30 minutes |

2. `fail-fast` is off: a failure in one part never stops the others.
3. The job `check` keeps the name that the merge gate reads. It always runs, and passes only if the
   result of `part` is `success`. So a failure, a time limit, a cancellation or a skip fails it.
4. `make test` runs the same commands in the same order as before, as four targets. No test is left
   out, split or retried. `tests/harness/test_harness_config.py` fails if the parts together are not
   exactly `make lint` and `make test`, if `check` does not depend on all of them, or if the validator
   steps have a condition on another part.

## Consequences

- A run takes as long as its slowest part, today `python`. It has about 20 minutes of room on a slow
  runner instead of none.
- What Chromium or the validator finds shows within about 20 minutes.
- Setup runs three times, so a run uses a few more runner minutes in all.
- A reader of the checks looks for `check`. It appears when the parts have ended; until then the
  parts alone are no pass.
- Heads before this change have the one job.

## Alternatives considered

- A limit of 120 minutes: one line, but a slow run takes more than 90 minutes, Chromium still comes
  last, and the limit is reached again as tickets add tests. Offered to the operator, not chosen.
- Running the Python suite in several shards: not asked for, and not needed yet.

## Revisit trigger

The `python` part takes more than 80 minutes on a pull request head, or any part is stopped by its limit.
