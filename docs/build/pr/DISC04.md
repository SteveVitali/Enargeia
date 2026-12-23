PR-Identity: DISC04

# DISC04 — document extraction and evidence locator resolution (C201-UI12)

Implements docs/tickets/127_DISC04__document-extraction-and-evidence-locator-resolution.md
(chain row 127), including the 2026-11-17 amendment (every parse, render and archive inspection
through SEC01; D-SEC01-2 leg (c)) and the 2026-12-23T19:11:22Z dispatch note. Decision: ADR-158.

Requirements (all legs beyond engineered/fixture stay at their gates):

- **REQ-P2-DISC-0008** — MET-ENGINEERED(D-DISC04-1, D-DISC04-2, D-DISC04-3)
- **REQ-P2-DISC-0009** — MET-ENGINEERED(D-DISC04-3, D-DISC04-5)

Acceptance layers: AC1 fixture-verified; AC2 fixture-verified; AC-UI staging-verified layer as the
mounted fixture run only (direct HTTP and headless Chromium with fixture providers; D-DISC04-2);
AC-AUTH engineered.

## What changes

- `engine/extraction/` (layer `extraction -> acquisition, admission, use_policy, parser_sandbox,
  security, codec`): document observations of retained acquisition evidence read by exact identity
  and re-hashed digest (no fetch, no second evidence store); planned runs that claim no execution;
  executed runs whose extractor report is refused whole when a claim lacks its evidence (R3: no
  invented page, geometry, box or time); page and segment observations; critical fields that
  abstain unless calibrated and validated (EX4: `001O` is never `0010`); locators resolved against
  the exact retained representation (half-open code points after a named normalization, bytes,
  sandboxed JSON pointers, exact affine chains; never stronger than declared); independent
  extraction reviews; the one sandboxed parse of evidence and acquisition's sandboxed page reader.
- `engine/workbench/extraction/`: the seven C201-UI12 operations on the shared protocol (purpose
  `document extraction`; typed 503 in the shipped runtime).
- `engine/parser_sandbox/bootstrap.py`: the child no longer reads or loads the base interpreter's
  `site-packages` and `pwd`/`grp` reach their `ImportError` (SEC01 focused check).
- Frontend: the catalog record view shared by the acquisition and extraction panels; the shared
  `prepare` takes an optional `authority` argument. Shell transfer 152,912 of 153,600 compressed
  bytes.

## Verification

See docs/build/runs/DISC04.md: `make lint`, Linux mypy, targeted pytest (no PostgreSQL test added),
the review checker self-test, frontend unit, Playwright (document-extraction, refresh-acquisition,
layout-accessibility and the other catalog specs), both build-memory validators, 24 worker mutants
(24 killed). CI: pending.

## Deferrals

Opened D-DISC04-1..7; notes on D-SEC01-2 (leg (c) met at fixture), D-SEC01-1, D-DISC03B-8 (page
reader met at fixture), D-FUND05-7, D-ADMIN01A2-2/D-DISC03A-6/-7/D-DISC03B-6, D-DISC02-5,
D-DISC01A-5/-8, D-OPS02-1, D-AMEND01-2.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
