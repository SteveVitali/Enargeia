# ADR-082 — Build-memory validator pin moves to a135161 (ticket-id grammar)

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG05B (115i) — coordinator tooling change carried on this ticket's PR
- **Requirement ids:** none (CI tooling; amends the pin recorded in ADR-001)
- **Harness:** claude-code/claude-opus-5-5/coordinator

## Context

ADR-001 pins the build-memory validator that CI runs to agent-skills `e981ec57`. That version's
ticket-id grammar is `[A-Z]+[0-9]*[a-z]?(\.[0-9]+[a-z]?)?`. It does not parse ids with an uppercase
letter run, such as SEM00F, REPAIR01D, CODEORG03A or CODEORG05B. BM-LEDGER-06 counts a PHASE LOG
entry whose head says "done" as a done entry, and requires at least half of them to parse to a ticket
id. Otherwise the done ↔ BUILD_INDEX check would pass vacuously. With CODEORG05B's done entry, only 11
of 23 parse, so CI fails at run 45876671755 (Build-memory validator, tree). Every later lettered id
(CODEORG10A, 11A, 12A, 13A…) widens the gap.

## Decision

Pin CI to agent-skills `a135161ab22ed3b007100b83748e6f3a497fc0a0`, the operator's own build-memory
fix (branch `claude/build-memory-insert-ids`, descendant of e981ec57). Its id grammar adds an
uppercase letter run, `[A-Z]+[0-9]*[A-Z]*[a-z]?(\.[0-9]+[a-z]?)?`. That commit also counts
`## Plan extensions` tables as chain rows, exempts `GATE-ACCEPT.<round>`, and folds `\|` escaped
pipes in DEFERRALS parsing. No skill file is edited. The installed copy under
/Users/stevenvitali/agent-skills has been at a135161 since 2026-11-25.

## Consequences

- With the wider grammar, 19 of the 23 done entries parse. The done ↔ BUILD_INDEX check now applies
  to more entries, so it is stronger, not weaker.
- Four historical ids still don't parse (DATA00J0, DATA00F0, DATA00F1, ADMIN01A1: a digit follows the
  letter run). They are below the vacuity threshold and stay unchecked by this rule, as before.
- Any new violation a135161's other parser changes surface is handled on its own merits, never by
  relaxing a check.
- Revisit when agent-skills merges this fix to its main line (pin the merged commit) or changes the
  grammar again.

## Revisit trigger

Move the pin when agent-skills merges this build-memory fix to its main line (pin the merged commit) or changes the ticket-id grammar again. Also move it if a later lettered id fails to parse, or if a135161's other parser changes surface a violation that turns out to be a validator defect rather than a record defect.
