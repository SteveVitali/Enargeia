# ADR-004: CI push trigger limited to main (amends ADR-001's trigger clause)

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND01.2
- **Requirement ids:** none
- **Spec:** ADR-001 Decision "CI ... on every push and pull request" and Consequence "a PR head is checked twice"

## Context
ADR-001 made `.github/workflows/ci.yml` run on every `push` and every `pull_request`, so each
stacked PR head ran the same job twice (finding F-002, recorded by the coordinator from FUND01.1).
The coordinator directed FUND01.2 to limit `push` to `main` (a coordinator-directed change, not a
ticket deliverable). ADR-001 itself is immutable.

## Decision
`on: pull_request:` (all branches, unchanged) plus `push: branches: [main]`. Nothing else in the
workflow changes: same job, steps, PG18 service digest, validator tree mode and history mode
(`--range base..head` for pull requests, `--first-parent` for pushes to main).
`tests/test_harness_config.py::test_each_pr_head_is_checked_once` pins the trigger block.

## Consequences
- Each PR head is checked once, by the `pull_request` run. A pushed branch without a PR gets no CI
  run; every chain ticket opens a PR, so this loses nothing for the build.
- `main` still gets a post-merge run in first-parent history mode.

## Alternatives considered
- Keep both triggers and rely on `concurrency` (groups differ by event, so both still run).
- Drop `push` entirely: `main` would lose its post-merge check.

## Revisit trigger
Work starts landing on branches without PRs, or the repository adopts merge queues
(`merge_group` trigger).
