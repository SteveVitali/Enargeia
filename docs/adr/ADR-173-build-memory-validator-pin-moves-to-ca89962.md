# ADR-173 — Build-memory validator pin moves to ca89962 (same-day status flips by full timestamp)

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DISC03C (130) — coordinator tooling change carried on this ticket's PR
- **Requirement ids:** none (CI tooling; amends the pin recorded in ADR-082)
- **Harness:** claude-code/claude-opus-5-5/coordinator

## Context

CI runs the build-memory validator pinned at agent-skills `a135161` (ADR-082). Its history rule
BM-DEFER-01 accepts a DEFERRALS status change only when the new row carries a `YYYY-MM-DD` date that the
old row lacks. A row opened today therefore cannot change status today: DISC03C changes D-DATA02B-3
(OPEN → PARTIAL) and D-DATA02B-10 (OPEN → DONE), both opened 2026-12-24, and each flip carries a full
`date -u +%FT%TZ` timestamp with its evidence. CI run 51551689299 on 40b8b6a0 passed every test
(Python 8137 + 3 skipped, review checker 356, Chromium 165) and failed only that history check (2
violations). The same rule failed CI 51532157507 on fd6c3227.

## Decision

Pin CI to agent-skills `ca89962e470e9f025a81e99161d59fbcf614a48b`, the head of its main line, which
merges ADR-082's fix. Among its build-memory changes since a135161, `ad39ff1` accepts a same-day status
flip dated by a new full timestamp. The others:
- one DEFERRALS row grammar for tree and history mode, with any uppercase id prefix (`eac5424`, `55e0f17`);
- passed-gate matching by whole token and the `unblocked by` cell only (`ca71aed`, `90c94a5`);
- policy globs matched without pathname expansion (`e65e945`);
- a monorepo memory root (`638d89d`).

No skill file and no record is edited for this.

## Consequences

- At ca89962 the tree, this PR's range `dc4a8c43..40b8b6a0` and main's `--first-parent origin/main` all pass
  with 0 violations, checked locally on 2026-12-24.
- A status flip still needs a date or timestamp the old row lacks, plus its evidence. Nothing is relaxed.
- History mode now judges every deferral-row id, not only `D-` rows, so it is stronger.
- PRs below this one in the stack keep the old pin until they merge.

## Alternatives considered

- Leave both rows' statuses unchanged and record DONE/PARTIAL only as notes until a later date. This
  was rejected: the ledger's status column would be wrong for at least a day, only to suit a rule that
  upstream has already corrected.
- Back-date the flips. This was rejected because it falsifies a record date.

## Revisit trigger

Move the pin again when agent-skills changes the BM-DEFER-01 date rule or the DEFERRALS row grammar, or
when a later parser change surfaces a violation that turns out to be a validator defect rather than a
record defect.
